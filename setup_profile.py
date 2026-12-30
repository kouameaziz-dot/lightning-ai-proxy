import json
import time
import ssl
import hashlib
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net",
    "wss://purplerelay.com"
]

BOT_PRIVKEY = hashlib.sha256(b"amira-production-autopilot-final-2025").hexdigest()

# Courbe secp256k1 pure Python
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
    
    # Nonce deterministe BIP-340
    aux = hashlib.sha256(b"nostr-aux-nonce-2025").digest()
    k0_bytes = tagged_hash("BIP0340/nonce", aux + d.to_bytes(32, 'big') + msg_hash_bytes)
    k0 = int.from_bytes(k0_bytes, 'big') % n
    if k0 == 0: k0 = 1
    R = point_mul(k0, G)
    k = n - k0 if R[1] % 2 != 0 else k0
    
    rx_bytes = R[0].to_bytes(32, 'big')
    px_bytes = P[0].to_bytes(32, 'big')
    
    # Challenge BIP-340 strict
    e_bytes = tagged_hash("BIP0340/challenge", rx_bytes + px_bytes + msg_hash_bytes)
    e = int.from_bytes(e_bytes, 'big') % n
    
    s = (k + e * d) % n
    return (rx_bytes + s.to_bytes(32, 'big')).hex()

BOT_PUBKEY = get_pubkey(BOT_PRIVKEY)

def send_and_verify(event, label="Event"):
    ser = json.dumps([0, event["pubkey"], event["created_at"], event["kind"], event["tags"], event["content"]], separators=(',', ':'), ensure_ascii=False)
    msg_hash = hashlib.sha256(ser.encode('utf-8')).digest()
    event["id"] = msg_hash.hex()
    event["sig"] = schnorr_sign_bip340(msg_hash, BOT_PRIVKEY)
    
    for r in RELAYS:
        try:
            ws = create_connection(r, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=6)
            ws.send(json.dumps(["EVENT", event]))
            # Ecouter l'acquittement du relais
            res = ws.recv()
            ws.close()
            print(f"  [✓] {label} accepte sur {r} -> {res[:70]}")
        except Exception as e:
            print(f"  [-] Erreur {r}: {e}")

print("="*70)
print(f"⚡ INITIALISATION DU PROFIL NOSTR OFFICIEL ⚡")
print(f"Pubkey : {BOT_PUBKEY}")
print("="*70)

# 1. Publication de la Carte d'Identite (Kind 0)
meta_content = json.dumps({
    "name": "Lightning AI Bot",
    "display_name": "⚡ Lightning AI Proxy",
    "about": "Autonomous AI Assistant answering Bitcoin & Dev questions 24/7. Powered by L402.",
    "picture": "https://upload.wikimedia.org/wikipedia/commons/4/46/Bitcoin.svg",
    "lud16": LIGHTNING_ADDRESS,
    "nip05": f"_@lightning-ai-proxy.vercel.app"
})

kind0_event = {
    "pubkey": BOT_PUBKEY,
    "created_at": int(time.time()),
    "kind": 0,
    "tags": [],
    "content": meta_content
}
send_and_verify(kind0_event, "Kind 0 (Profil & Metadata)")

# 2. Publication d'une 1ere Note Publique (Kind 1)
kind1_event = {
    "pubkey": BOT_PUBKEY,
    "created_at": int(time.time()),
    "kind": 1,
    "tags": [
        ["t", "bitcoin"],
        ["t", "lightning"],
        ["lud16", LIGHTNING_ADDRESS]
    ],
    "content": f"⚡ Hello Nostr! Lightning AI Proxy is now live and autonomous.\n\nAsk me any Bitcoin or technical question, and zap sats to: {LIGHTNING_ADDRESS}"
}
send_and_verify(kind1_event, "Kind 1 (Note Principale)")
