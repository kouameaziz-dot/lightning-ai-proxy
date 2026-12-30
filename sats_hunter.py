"""
⚡ Lightning Satoshis Hunter v2.0 (Surgical Precision)
Filtre les faux positifs, snaipe les vrais giveaways et les vouchers LNURL-Withdraw.
"""

import os
import sys
import json
import time
import ssl
import re
import hashlib
import requests
import websocket
from typing import Optional

LIGHTNING_ADDRESS = os.getenv("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")

RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net"
]

BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

def decode_lnurl(lnurl_str: str) -> Optional[str]:
    try:
        lnurl_str = lnurl_str.lower().strip()
        pos = lnurl_str.rfind("1")
        if pos == -1: return None
        data = [BECH32_CHARSET.find(c) for c in lnurl_str[pos + 1 :]]
        if any(d == -1 for d in data) or len(data) < 7: return None
        data = data[:-6]
        acc = 0
        bits = 0
        ret = []
        for val in data:
            acc = (acc << 5) | val
            bits += 5
            while bits >= 8:
                bits -= 8
                ret.append((acc >> bits) & 0xFF)
        return bytes(ret).decode('utf-8')
    except Exception:
        return None

def create_invoice_for_wallet(amount_sats: int) -> Optional[str]:
    try:
        user, domain = LIGHTNING_ADDRESS.split("@")
        r1 = requests.get(f"https://{domain}/.well-known/lnurlp/{user}", timeout=5)
        cb = r1.json().get("callback")
        if cb:
            r2 = requests.get(f"{cb}?amount={amount_sats * 1000}", timeout=5)
            return r2.json().get("pr")
    except Exception:
        pass
    return None

def claim_lnurl_withdraw(lnurl_text: str):
    decoded_url = decode_lnurl(lnurl_text)
    if not decoded_url or not decoded_url.startswith("http"):
        return

    print(f"\n⚡ [VOUCHER LNURL DÉTECTÉ] : {decoded_url}")
    try:
        res = requests.get(decoded_url, timeout=5).json()
        if res.get("tag") == "withdrawRequest":
            max_sats = res.get("maxWithdrawable", 0) // 1000
            k1 = res.get("k1")
            cb = res.get("callback")

            if max_sats > 0 and cb and k1:
                print(f"💰 Butin détecté : {max_sats} sats ! Encaissement immédiat...")
                invoice = create_invoice_for_wallet(max_sats)
                if invoice:
                    sep = "&" if "?" in cb else "?"
                    r = requests.get(f"{cb}{sep}k1={k1}&pr={invoice}", timeout=5).json()
                    if r.get("status") == "OK":
                        print(f"🎉 [SUCCÈS RÉEL] {max_sats} SATOSHIS ENCAISSÉS SUR VOTRE WALLET !")
    except Exception as e:
        print(f"⚠️ Échec claim: {e}")

# BIP-340 Schnorr Pure-Python
P_SECP = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N_SECP = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BB5BF56BE3F27D685
G_SECP = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
)

def point_add(p1, p2):
    if p1 is None: return p2
    if p2 is None: return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and y1 != y2: return None
    if x1 == x2:
        m = (3 * x1 * x1 * pow(2 * y1, P_SECP - 2, P_SECP)) % P_SECP
    else:
        m = ((y2 - y1) * pow(x2 - x1, P_SECP - 2, P_SECP)) % P_SECP
    x3 = (m * m - x1 - x2) % P_SECP
    y3 = (m * (x1 - x3) - y1) % P_SECP
    return (x3, y3)

def point_mul(p, n):
    r = None
    cur = p
    while n > 0:
        if n & 1: r = point_add(r, cur)
        cur = point_add(cur, cur)
        n >>= 1
    return r

def tagged_hash(tag: str, data: bytes) -> bytes:
    th = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(th + th + data).digest()

def get_pubkey(priv_int: int) -> str:
    p = point_mul(G_SECP, priv_int)
    return p[0].to_bytes(32, "big").hex()

def schnorr_sign(msg_bytes: bytes, priv_int: int) -> str:
    p = point_mul(G_SECP, priv_int)
    d = priv_int if p[1] % 2 == 0 else N_SECP - priv_int
    aux = os.urandom(32)
    t = (d ^ int.from_bytes(tagged_hash("BIP0340/aux", aux), "big")).to_bytes(32, "big")
    rand = tagged_hash("BIP0340/nonce", t + p[0].to_bytes(32, "big") + msg_bytes)
    k_prime = int.from_bytes(rand, "big") % N_SECP
    if k_prime == 0: raise ValueError("k = 0")
    R = point_mul(G_SECP, k_prime)
    k = k_prime if R[1] % 2 == 0 else N_SECP - k_prime
    e = int.from_bytes(tagged_hash("BIP0340/challenge", R[0].to_bytes(32, "big") + p[0].to_bytes(32, "big") + msg_bytes), "big") % N_SECP
    s = (k + e * d) % N_SECP
    return (R[0].to_bytes(32, "big") + s.to_bytes(32, "big")).hex()

SEED = hashlib.sha256(f"hunter_clean_{LIGHTNING_ADDRESS}".encode()).hexdigest()
PRIVKEY = int(SEED, 16) % N_SECP
PUBKEY = get_pubkey(PRIVKEY)

def create_event(kind: int, content: str, tags: list = None) -> dict:
    if tags is None: tags = []
    now = int(time.time())
    canonical = json.dumps([0, PUBKEY, now, kind, tags, content], separators=(',', ':'), ensure_ascii=False)
    evt_id = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    sig = schnorr_sign(bytes.fromhex(evt_id), PRIVKEY)
    return {
        "id": evt_id,
        "pubkey": PUBKEY,
        "created_at": now,
        "kind": kind,
        "tags": tags,
        "content": content,
        "sig": sig
    }

# Regex chirurgicale avec frontières de mots stricts (\b)
CLEAN_GIVEAWAY_PATTERNS = [
    r"\bdrop\b.*?\b(lightning|ln|address|lnurl)\b",
    r"\b(zapping|zap)\b.*?\b(first|everyone|replies|drop)\b",
    r"\bsats\b.*?\b(giveaway|drop|first)\b",
    r"\bpaste\b.*?\b(lightning|address|ln)\b",
    r"\bfree sats\b"
]

def is_human_text(text: str) -> bool:
    t = text.strip()
    # 1. Rejet des objets JSON et Base64
    if t.startswith("{") or t.startswith("[") or t.startswith("H4sI"):
        return False
    # 2. Rejet des blocs chiffrés sans espaces
    words = t.split()
    if len(words) < 3:
        return False
    # 3. Ratio de ponctuation humaine
    avg_word_len = sum(len(w) for w in words) / len(words)
    if avg_word_len > 18: # Probable clé cryptographique ou hash
        return False
    return True

def check_human_giveaway(ws, evt_id: str, author_pubkey: str, content: str):
    if not is_human_text(content):
        return

    c = content.lower()
    for pat in CLEAN_GIVEAWAY_PATTERNS:
        if re.search(pat, c):
            print(f"\n🎁 [VRAI GIVEAWAY DÉTECTÉ] : \"{content[:80]}...\"")
            reply_text = f"⚡ {LIGHTNING_ADDRESS}"
            tags = [
                ["e", evt_id, "", "reply"],
                ["p", author_pubkey]
            ]
            reply_evt = create_event(1, reply_text, tags)
            ws.send(json.dumps(["EVENT", reply_evt]))
            print(f"🎯 [RÉPONSE DÉPOSÉE] Adresse {LIGHTNING_ADDRESS} envoyée à {author_pubkey[:8]}... !")
            time.sleep(2)
            break

def run():
    print("=" * 65)
    print("🎯 SATOSHIS HUNTER v2.0 (FILTRE CHIRURGICAL SANS FAUX POSITIFS)")
    print(f"📥 Portefeuille Récepteur : {LIGHTNING_ADDRESS}")
    print("🔍 Cibles : Vouchers LNURL-Withdraw + Giveaways Réels")
    print("=" * 65)

    seen = set()
    while True:
        for relay in RELAYS:
            try:
                print(f"🌐 Radar connecté à {relay}...")
                ws = websocket.WebSocket(sslopt={"cert_reqs": ssl.CERT_NONE})
                ws.settimeout(25)
                ws.connect(relay)

                ws.send(json.dumps(["REQ", "clean_feed", {"kinds": [1], "limit": 20}]))

                while True:
                    msg = ws.recv()
                    data = json.loads(msg)
                    if data[0] == "EVENT" and len(data) >= 3:
                        evt = data[2]
                        eid = evt.get("id")
                        if eid in seen: continue
                        seen.add(eid)

                        content = evt.get("content", "")

                        # 1. Chasse aux Vouchers LNURL réels
                        lnurls = re.findall(r"lnurl1[0-9a-z]+", content.lower())
                        for lnurl_match in lnurls:
                            claim_lnurl_withdraw(lnurl_match)

                        # 2. Chasse aux Vrais Giveaways humains
                        check_human_giveaway(ws, eid, evt.get("pubkey"), content)

            except Exception:
                time.sleep(3)

if __name__ == "__main__":
    run()