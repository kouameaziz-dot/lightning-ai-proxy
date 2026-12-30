"""
Automated Nostr NIP-23 Daily Bitcoin & Lightning Digest Publisher
Genere une synthese de marche de haute qualite et la publie avec le tag Zap NIP-57.
"""
import json
import time
import hashlib
import urllib.request
import urllib.parse
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = ["wss://relay.damus.io", "wss://nos.lol", "wss://relay.primal.net", "wss://purplerelay.com"]
AUTHOR_PRIVKEY = hashlib.sha256(b"nostr-daily-digest-amira-2025").hexdigest()

# Courbe secp256k1 & BIP-340 Schnorr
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

def get_pubkey(privkey_hex):
    k = int(privkey_hex, 16) % n
    P = point_mul(k, G)
    return f"{P[0]:064x}"

def schnorr_sign(msg_hash_bytes, privkey_hex):
    d0 = int(privkey_hex, 16) % n
    P = point_mul(d0, G)
    d = n - d0 if P[1] % 2 != 0 else d0
    k0 = int(hashlib.sha256(d.to_bytes(32, 'big') + msg_hash_bytes).hexdigest(), 16) % n
    R = point_mul(k0, G)
    k = n - k0 if R[1] % 2 != 0 else k0
    rx = f"{R[0]:064x}"
    px = f"{P[0]:064x}"
    e_bytes = hashlib.sha256(bytes.fromhex(rx) + bytes.fromhex(px) + msg_hash_bytes).digest()
    e = int.from_bytes(e_bytes, 'big') % n
    s = (k + e * d) % n
    return rx + f"{s:064x}"

AUTHOR_PUBKEY = get_pubkey(AUTHOR_PRIVKEY)

def generate_daily_article() -> tuple:
    prompt = (
        "Write a brilliant, engaging, professional short daily briefing on Bitcoin Lightning Network, "
        "Layer 2 scaling, and L402 machine-to-machine AI payments. "
        "Format with markdown headings, bullet points, and high technical insight."
    )
    full_q = urllib.parse.quote(prompt)
    url = f"https://text.pollinations.ai/{full_q}"
    req = urllib.request.Request(url, headers={"User-Agent": "DailyPublisher/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        content = r.read().decode('utf-8', errors='ignore')
    
    date_str = time.strftime("%Y-%m-%d")
    title = f"⚡ Bitcoin & Lightning Daily Intelligence — {date_str}"
    footer = f"\n\n---\n*⚡ Zap the author:* `{LIGHTNING_ADDRESS}`\n*⚡ Powered by Lightning AI Proxy*"
    return title, content + footer

def publish():
    title, body = generate_daily_article()
    slug = f"bitcoin-daily-{int(time.time())}"
    
    event = {
        "pubkey": AUTHOR_PUBKEY,
        "created_at": int(time.time()),
        "kind": 30023,
        "tags": [
            ["d", slug],
            ["title", title],
            ["published_at", str(int(time.time()))],
            ["t", "bitcoin"],
            ["t", "lightning"],
            ["t", "l402"],
            ["t", "ai"],
            ["lud16", LIGHTNING_ADDRESS]
        ],
        "content": body
    }

    serialized = json.dumps([
        0, event["pubkey"], event["created_at"], event["kind"], event["tags"], event["content"]
    ], separators=(',', ':'), ensure_ascii=False)

    msg_hash = hashlib.sha256(serialized.encode('utf-8')).digest()
    event["id"] = msg_hash.hex()
    event["sig"] = schnorr_sign(msg_hash, AUTHOR_PRIVKEY)

    print(f"[+] Publication de l'article : '{title}'")
    for r in RELAYS:
        try:
            ws = create_connection(r, timeout=6)
            ws.send(json.dumps(["EVENT", event]))
            ws.close()
            print(f"  [✓] Diffuse sur {r}")
        except Exception:
            pass
    print(f"[⚡] Article en ligne sur Habla.news : https://habla.news/a/{AUTHOR_PUBKEY}/{slug}")

if __name__ == "__main__":
    publish()
