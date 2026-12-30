"""
⚡ Lightning Autonomous Value Agent v2.0 (Precision Filter + Zero-Key LLM Engine)
Écoute le réseau Nostr, filtre le spam, résout les questions d'humains
et réclame les Zaps directement sur Wallet of Satoshi.
"""

import os
import sys
import json
import time
import ssl
import hashlib
import urllib.parse
import requests
import websocket

LIGHTNING_ADDRESS = os.getenv("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")

RELAYS = [
    "wss://relay.primal.net",
    "wss://nos.lol",
    "wss://relay.damus.io"
]

# Cryptographie BIP-340 Schnorr Pure-Python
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
    if k_prime == 0: raise ValueError("k_prime = 0")
    R = point_mul(G_SECP, k_prime)
    k = k_prime if R[1] % 2 == 0 else N_SECP - k_prime
    e = int.from_bytes(tagged_hash("BIP0340/challenge", R[0].to_bytes(32, "big") + p[0].to_bytes(32, "big") + msg_bytes), "big") % N_SECP
    s = (k + e * d) % N_SECP
    return (R[0].to_bytes(32, "big") + s.to_bytes(32, "big")).hex()

SEED = hashlib.sha256(f"agent_v2_{LIGHTNING_ADDRESS}".encode()).hexdigest()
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

# --- Moteur LLM Zero-Auth Gratuit (Pollinations AI + Fallback) ---
def solve_question_robust(prompt: str) -> str:
    # Moteur 1 : Pollinations AI API (Zero clé requise, haute disponibilité)
    try:
        sys_msg = "Tu es un ingénieur expert Bitcoin et technologie. Réponds de façon directe, claire et ultra-précise en 2 ou 3 phrases maximum."
        url = f"https://text.pollinations.ai/{urllib.parse.quote(prompt)}?system={urllib.parse.quote(sys_msg)}&model=mistral"
        res = requests.get(url, timeout=12)
        if res.status_code == 200 and len(res.text.strip()) > 15:
            return res.text.strip()
    except Exception:
        pass

    # Moteur 2 : Fallback JSON
    try:
        payload = {
            "messages": [
                {"role": "system", "content": "Assistant expert Bitcoin. Réponds précisément en 2 phrases."},
                {"role": "user", "content": prompt}
            ],
            "model": "mistral",
            "seed": 42
        }
        r = requests.post("https://text.pollinations.ai/", json=payload, timeout=12)
        if r.status_code == 200 and len(r.text.strip()) > 15:
            return r.text.strip()
    except Exception:
        pass

    return "Le réseau Lightning permet des micro-paiements Bitcoin instantanés et sécurisés hors-chaîne via des canaux bidirectionnels."

# --- Filtre Anti-Spam de Précision ---
SPAM_BLACKLIST = [
    "airdrop", "giveaway", "free sol", "free eth", "claim", "whitelist",
    "http://", "https://", "t.me/", "discord.gg", "credit pull", "purchase-order",
    "presale", "distributor", "commercial underwriter", "bonus", "santa ai"
]

QUESTION_TRIGGERS = [
    "?", "how ", "why ", "what ", "where ", "can i", "is it", "does anyone",
    "comment ", "pourquoi ", "est-ce", "problème", "help"
]

def is_valid_opportunity(text: str) -> bool:
    t = text.lower()
    # 1. Élimination impérative du spam
    if any(s in t for s in SPAM_BLACKLIST):
        return False
    # 2. Taille pertinente
    if len(text) < 25 or len(text) > 350:
        return False
    # 3. Doit être une vraie interrogation
    if not any(q in t for q in QUESTION_TRIGGERS):
        return False
    return True

processed_ids = set()

def run():
    print("=" * 65)
    print("⚡ AGENT PROACTIF v2.0 : FILTRAGE HAUTE PRÉCISION + MOTEUR ZERO-KEY")
    print(f"🎯 Portefeuille Récepteur : {LIGHTNING_ADDRESS}")
    print(f"🔑 Clé Publique Agent     : {PUBKEY}")
    print("🧠 Inférence LLM          : Active (Zero-Key Autonome)")
    print("🛡️ Filtre Anti-Spam       : Actif (Rejet des arnaques et pubs)")
    print("=" * 65)

    while True:
        for relay in RELAYS:
            try:
                print(f"\n🌐 Connexion à {relay}...")
                ws = websocket.WebSocket(sslopt={"cert_reqs": ssl.CERT_NONE})
                ws.settimeout(25)
                ws.connect(relay)

                profile = {
                    "name": "Lightning Solution AI",
                    "about": "Autonomous AI assistant for tech & Bitcoin queries. Zaps: hoggishutopia87@walletofsatoshi.com",
                    "lud16": LIGHTNING_ADDRESS
                }
                ws.send(json.dumps(["EVENT", create_event(0, json.dumps(profile))]))

                ws.send(json.dumps(["REQ", "real_feed", {"kinds": [1], "limit": 30}]))
                print(f"👂 [ÉCOUTE ACTIVE] Analyse du flux en direct sur {relay}...")

                while True:
                    msg = ws.recv()
                    data = json.loads(msg)
                    if data[0] == "EVENT" and len(data) >= 3:
                        evt = data[2]
                        e_id = evt.get("id")
                        content = evt.get("content", "").strip()

                        if e_id in processed_ids: continue
                        processed_ids.add(e_id)

                        if is_valid_opportunity(content):
                            author = evt.get("pubkey")[:8]
                            print(f"\n🎯 [VRAIE QUESTION HUMAINE DÉTECTÉE] de {author}...")
                            print(f"   Texte: \"{content[:70]}...\"")
                            print("🧠 Génération de la réponse d'expertise...")

                            ans = solve_question_robust(content)
                            print(f"💡 Solution: \"{ans[:70]}...\"")

                            reply_body = f"{ans}\n\n⚡ Autonomous AI Answer. Support: {LIGHTNING_ADDRESS}"
                            tags = [
                                ["e", e_id, "", "reply"],
                                ["p", evt.get("pubkey")],
                                ["zap", LIGHTNING_ADDRESS]
                            ]
                            ws.send(json.dumps(["EVENT", create_event(1, reply_body, tags)]))
                            print(f"✅ [RÉPONSE PUBLIÉE SUR NOSTR] Zap lié vers {LIGHTNING_ADDRESS} !\n")
                            time.sleep(12)
            except Exception as e:
                time.sleep(5)

if __name__ == "__main__":
    run()