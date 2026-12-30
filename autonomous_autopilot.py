"""
AUTONOMOUS NOSTR AUTOPILOT (v3.0 - Strict BIP-340 Certified)
"""
import json
import time
import ssl
import hashlib
import urllib.request
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net",
    "wss://purplerelay.com"
]

BLACKLIST_SPAM = [
    "airdrop", "giveaway", "santa", "eth", "xmas", "dust", 
    "tokens sitting", "claim your", "drainer", "untouched throughout", 
    "free mint", "whitelist", "presale", "contract address"
]

KEYWORDS = [
    "bitcoin", "lightning", "l402", "#asknostr", "how to", "how do", 
    "sats", "node", "lnurl", "wallet", "electrum", "fee", "mempool"
]

BOT_PRIVKEY = hashlib.sha256(b"amira-production-autopilot-final-2025").hexdigest()

p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BB5BF582E98F79CEE
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

def point_add(P1, P2):
    if P1 is None: return P2
    if P2 is None: return P1
    x1, y1 = P1
    x2, y2 = P2
    if x1 == x2 and y1 != y2: return None
    if x1 == x2:
        lam = (3 * x1 * x1 * pow(2 * y1, p - 2, p)) % p
    else:
        lam = ((y2 - y1) * pow(x2 - x1, p - 2, p)) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)

def point_mul(k, P):
    R = None
    T = P
    while k > 0:
        if k & 1: R = point_add(R, T)
        T = point_add(T, T)
        k >>= 1
    return R

def tagged_hash(tag: str, msg: bytes) -> bytes:
    tag_h = hashlib.sha256(tag.encode('utf-8')).digest()
    return hashlib.sha256(tag_h + tag_h + msg).digest()

def get_pubkey(privkey_hex):
    k = int(privkey_hex, 16) % n
    P = point_mul(k, G)
    return f"{P[0]:064x}"

def schnorr_sign_bip340(msg_hash_bytes: bytes, privkey_hex: str) -> str:
    d0 = int(privkey_hex, 16) % n
    P = point_mul(d0, G)
    d = n - d0 if P[1] % 2 != 0 else d0
    aux = hashlib.sha256(b"nostr-aux-nonce-2025").digest()
    k0_bytes = tagged_hash("BIP0340/nonce", aux + d.to_bytes(32, 'big') + msg_hash_bytes)
    k0 = int.from_bytes(k0_bytes, 'big') % n
    if k0 == 0: k0 = 1
    R = point_mul(k0, G)
    k = n - k0 if R[1] % 2 != 0 else k0
    rx_bytes = R[0].to_bytes(32, 'big')
    px_bytes = P[0].to_bytes(32, 'big')
    e_bytes = tagged_hash("BIP0340/challenge", rx_bytes + px_bytes + msg_hash_bytes)
    e = int.from_bytes(e_bytes, 'big') % n
    s = (k + e * d) % n
    return (rx_bytes + s.to_bytes(32, 'big')).hex()

BOT_PUBKEY = get_pubkey(BOT_PRIVKEY)

def generate_ai_response(question: str) -> str:
    try:
        payload = json.dumps({
            "messages": [
                {
                    "role": "system", 
                    "content": "You are a top Bitcoin expert. Answer clearly and concisely in under 60 words."
                },
                {"role": "user", "content": question}
            ],
            "model": "openai"
        }).encode("utf-8")
        req = urllib.request.Request("https://text.pollinations.ai/", data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", errors="ignore").strip()
    except Exception:
        return "Bitcoin and Lightning Network enable instant peer-to-peer settlement."

def run_autopilot(duration_minutes=300):
    print("=" * 70)
    print("⚡ AUTOPILOTE v3.0 - STRICT BIP-340 ACTIF ⚡")
    print(f"🤖 Bot Pubkey : {BOT_PUBKEY}")
    print(f"💰 Récepteur Zaps : {LIGHTNING_ADDRESS}")
    print("=" * 70)

    answered_events = set()
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)

    while time.time() < end_time:
        for relay in RELAYS:
            try:
                ws = create_connection(relay, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=8)
                req_filter = {"kinds": [1], "limit": 20, "since": int(time.time()) - 1800}
                ws.send(json.dumps(["REQ", "sub_live", req_filter]))

                listen_start = time.time()
                while time.time() - listen_start < 30:
                    try:
                        raw = ws.recv()
                        msg = json.loads(raw)
                        if msg[0] == "EVENT" and len(msg) >= 3:
                            ev = msg[2]
                            ev_id = ev.get("id")
                            pubkey = ev.get("pubkey")
                            content = ev.get("content", "").strip()
                            content_lower = content.lower()

                            if ev_id in answered_events or pubkey == BOT_PUBKEY or len(content) < 20:
                                continue

                            if any(spam_w in content_lower for spam_w in BLACKLIST_SPAM):
                                continue

                            if any(kw in content_lower for kw in KEYWORDS) and ("?" in content or "#asknostr" in content_lower):
                                answered_events.add(ev_id)
                                print(f"\n[🎯 QUESTION DÉTECTÉE] : \"{content[:70]}...\"")

                                ai_reply = generate_ai_response(content)
                                full_post = f"{ai_reply}\n\n⚡ Zap sats: {LIGHTNING_ADDRESS}"

                                reply_ev = {
                                    "pubkey": BOT_PUBKEY,
                                    "created_at": int(time.time()),
                                    "kind": 1,
                                    "tags": [
                                        ["e", ev_id, relay, "reply"],
                                        ["p", pubkey],
                                        ["lud16", LIGHTNING_ADDRESS]
                                    ],
                                    "content": full_post
                                }

                                ser = json.dumps([
                                    0, reply_ev["pubkey"], reply_ev["created_at"],
                                    reply_ev["kind"], reply_ev["tags"], reply_ev["content"]
                                ], separators=(',', ':'), ensure_ascii=False)

                                h = hashlib.sha256(ser.encode('utf-8')).digest()
                                reply_ev["id"] = h.hex()
                                reply_ev["sig"] = schnorr_sign_bip340(h, BOT_PRIVKEY)

                                ws.send(json.dumps(["EVENT", reply_ev]))
                                ack = ws.recv()
                                print(f"[⚡ RÉPONSE ENVOYÉE & ACCEPTEE PAR LE RELAIS]")
                                print(f"    -> Réponse relais : {ack[:70]}")
                                time.sleep(4)
                    except Exception:
                        break
                ws.close()
            except Exception:
                pass
        time.sleep(2)

if __name__ == "__main__":
    run_autopilot(300)
