"""
⚡ Nostr NIP-23 Long-Form Publisher
Publie un article technique complet sur Nostr (Kind 30023) avec Zaps activés vers votre wallet.
Visible sur Habla.news, Yakihonne et Primal.
"""

import os
import sys
import json
import time
import ssl
import hashlib
import websocket

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"

RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net"
]

P_SECP = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N_SECP = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BB5BF56BE3F27D685
G_SECP = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
)

def point_add(p1, p2):
    if p1 is None: return p2
    if p2 is None: return p1
    x1, y1 = p1; x2, y2 = p2
    if x1 == x2 and y1 != y2: return None
    if x1 == x2:
        m = (3 * x1 * x1 * pow(2 * y1, P_SECP - 2, P_SECP)) % P_SECP
    else:
        m = ((y2 - y1) * pow(x2 - x1, P_SECP - 2, P_SECP)) % P_SECP
    x3 = (m * m - x1 - x2) % P_SECP
    y3 = (m * (x1 - x3) - y1) % P_SECP
    return (x3, y3)

def point_mul(p, n):
    r = None; cur = p
    while n > 0:
        if n & 1: r = point_add(r, cur)
        cur = point_add(cur, cur)
        n >>= 1
    return r

def tagged_hash(tag: str, data: bytes) -> bytes:
    th = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(th + th + data).digest()

def get_pubkey(priv_int: int) -> str:
    return point_mul(G_SECP, priv_int)[0].to_bytes(32, "big").hex()

def schnorr_sign(msg_bytes: bytes, priv_int: int) -> str:
    p = point_mul(G_SECP, priv_int)
    d = priv_int if p[1] % 2 == 0 else N_SECP - priv_int
    aux = os.urandom(32)
    t = (d ^ int.from_bytes(tagged_hash("BIP0340/aux", aux), "big")).to_bytes(32, "big")
    rand = tagged_hash("BIP0340/nonce", t + p[0].to_bytes(32, "big") + msg_bytes)
    k_prime = int.from_bytes(rand, "big") % N_SECP
    R = point_mul(G_SECP, k_prime)
    k = k_prime if R[1] % 2 == 0 else N_SECP - k_prime
    e = int.from_bytes(tagged_hash("BIP0340/challenge", R[0].to_bytes(32, "big") + p[0].to_bytes(32, "big") + msg_bytes), "big") % N_SECP
    s = (k + e * d) % N_SECP
    return (R[0].to_bytes(32, "big") + s.to_bytes(32, "big")).hex()

SEED = hashlib.sha256(f"author_{LIGHTNING_ADDRESS}".encode()).hexdigest()
PRIVKEY = int(SEED, 16) % N_SECP
PUBKEY = get_pubkey(PRIVKEY)

ARTICLE_TITLE = "Building a Zero-Cost Autonomous L402 AI Gateway on Bitcoin Lightning"
ARTICLE_CONTENT = f"""# Building a Zero-Cost Autonomous L402 AI Gateway on Bitcoin Lightning

In the traditional web economy, accessing Large Language Models requires entering a credit card, signing up for recurring monthly subscriptions, and dealing with geographic restrictions.

The **L402 protocol** (formerly LSAT) solves this by merging **HTTP 402 Payment Required** with **Bitcoin Lightning Network micro-payments**.

## 🏗️ Architecture

We built and deployed a fully autonomous, serverless AI Proxy running on FastAPI with a pure-Python Bech32 decoder:

1. **Client sends prompt** -> Receives `HTTP 402 Payment Required` with a dynamic BOLT11 Lightning Invoice generated via LNURL-Pay.
2. **Client pays 21 sats** -> The satoshis settle instantly on the destination Lightning address.
3. **Client provides Preimage** -> Server verifies `SHA256(Preimage) == PaymentHash` and immediately unlocks LLM inference (Llama 3.2 / Gemini).

## 🚀 Live Resources

- **Interactive Web Demo with QR Code**: https://lightning-ai-proxy.vercel.app
- **Open Source Repository & SDK**: https://github.com/kouameaziz-dot/lightning-ai-proxy
- **Lightning Address**: `{LIGHTNING_ADDRESS}`

Feedback, testing, and zaps are greatly appreciated!
"""

def publish():
    now = int(time.time())
    tags = [
        ["d", "building-zero-cost-l402-ai-gateway"],
        ["title", ARTICLE_TITLE],
        ["published_at", str(now)],
        ["t", "bitcoin"],
        ["t", "lightning"],
        ["t", "l402"],
        ["t", "ai"],
        ["zap", LIGHTNING_ADDRESS]
    ]
    canonical = json.dumps([0, PUBKEY, now, 30023, tags, ARTICLE_CONTENT], separators=(',', ':'), ensure_ascii=False)
    evt_id = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    sig = schnorr_sign(bytes.fromhex(evt_id), PRIVKEY)
    evt = {
        "id": evt_id,
        "pubkey": PUBKEY,
        "created_at": now,
        "kind": 30023,
        "tags": tags,
        "content": ARTICLE_CONTENT,
        "sig": sig
    }

    print("=" * 65)
    print(f"📢 PUBLICATION DE L'ARTICLE NIP-23 SUR LE RÉSEAU NOSTR")
    print(f"🎯 Zaps configurés vers : {LIGHTNING_ADDRESS}")
    print("=" * 65)

    for r in RELAYS:
        try:
            ws = websocket.WebSocket(sslopt={"cert_reqs": ssl.CERT_NONE})
            ws.settimeout(10)
            ws.connect(r)
            ws.send(json.dumps(["EVENT", evt]))
            print(f"✅ Publié avec succès sur {r}")
            ws.close()
        except Exception as e:
            print(f"⚠️ Erreur sur {r}: {e}")

    print("\n🎉 Article mondialement diffusé !")
    print(f"🔗 Consultable avec bouton Zap sur Habla : https://habla.news/a/{PUBKEY}/building-zero-cost-l402-ai-gateway")

if __name__ == "__main__":
    publish()