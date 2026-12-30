"""
NIP-89 Service Announcer & Directory Broadcaster
Publie les annonces de service DVM (Kind 31990) sur 15 relais majeurs.
Permet aux clients Nostr (nostr.band, coracle, snort, dvm.fyi) de decouvrir l'agent.
"""
import json
import time
import ssl
import hashlib
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
BOT_PRIVKEY = hashlib.sha256(b"nostr-nip89-dvm-amira-production-2025").hexdigest()

RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net",
    "wss://purplerelay.com",
    "wss://relay.nostr.band",
    "wss://nostr.wine",
    "wss://relay.snort.social",
    "wss://relay.current.fyi",
    "wss://nostr.bitcoiner.social",
    "wss://relay.nostr.bg",
    "wss://nostr.mom",
    "wss://relay.orangepill.dev",
    "wss://offchain.pub",
    "wss://nostr.fmt.wiz.biz",
    "wss://relay.plebstr.com"
]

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

BOT_PUBKEY = get_pubkey(BOT_PRIVKEY)

def broadcast_announcement():
    print(f"[+] Diffusion de l'annonce NIP-89 DVM (Pubkey: {BOT_PUBKEY[:16]}...)")
    
    app_meta = {
        "name": "Lightning AI Proxy DVM",
        "about": "Autonomous L402 pay-per-prompt AI Gateway for text, code and crypto analysis. Settles instantly via Lightning.",
        "picture": "https://lightning-ai-proxy.vercel.app/favicon.ico",
        "lud16": LIGHTNING_ADDRESS,
        "nip90": {"kinds": [5050, 5100, 5200]},
        "pricing": "21 sats"
    }

    event = {
        "pubkey": BOT_PUBKEY,
        "created_at": int(time.time()),
        "kind": 31990,
        "tags": [
            ["d", "lightning-ai-proxy-v1"],
            ["k", "5050"],
            ["k", "5100"],
            ["k", "5200"],
            ["amount", "21000"],
            ["lud16", LIGHTNING_ADDRESS],
            ["t", "ai"],
            ["t", "dvm"],
            ["t", "l402"]
        ],
        "content": json.dumps(app_meta)
    }

    serialized = json.dumps([
        0, event["pubkey"], event["created_at"], event["kind"], event["tags"], event["content"]
    ], separators=(',', ':'), ensure_ascii=False)

    msg_hash = hashlib.sha256(serialized.encode('utf-8')).digest()
    event["id"] = msg_hash.hex()
    event["sig"] = schnorr_sign(msg_hash, BOT_PRIVKEY)

    success = 0
    for r in RELAYS:
        try:
            ws = create_connection(r, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=5)
            ws.send(json.dumps(["EVENT", event]))
            ws.close()
            print(f"  [✓] Diffuse avec succes sur {r}")
            success += 1
        except Exception:
            pass
    print(f"[+] Annonce NIP-89 enregistree sur {success}/{len(RELAYS)} relais !")

if __name__ == "__main__":
    broadcast_announcement()
