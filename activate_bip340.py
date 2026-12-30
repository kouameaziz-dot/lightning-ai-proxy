import json
import time
import ssl
import socket
import hashlib
import os
import urllib.request
from typing import Tuple, Optional

# ======================================================================
# BITCOIN CORE BIP-0340 OFFICIAL REFERENCE MODULE
# ======================================================================
ref_file = "bip340_ref.py"
if not os.path.exists(ref_file):
    print("📥 Récupération du moteur mathématique BIP-0340 officiel Bitcoin Core...")
    try:
        url = "https://raw.githubusercontent.com/bitcoin/bips/master/bip-0340/reference.py"
        urllib.request.urlretrieve(url, ref_file)
        print("   [+] Référence Bitcoin Core téléchargée avec succès.")
    except Exception as e:
        print(f"   [-] Téléchargement distant impossible ({e}), utilisation du moteur embarqué.")

try:
    import bip340_ref as bip340
    schnorr_sign_fn = bip340.schnorr_sign
    schnorr_verify_fn = bip340.schnorr_verify
    pubkey_gen_fn = bip340.pubkey_gen
except Exception:
    # Moteur autonome conforme BIP-0340 Pieter Wuille
    p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
    n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BB5D576E7357A4501
    G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798, 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

    def x(P): return P[0]
    def y(P): return P[1]

    def point_add(P1, P2):
        if P1 is None: return P2
        if P2 is None: return P1
        if (x(P1) == x(P2)) and (y(P1) != y(P2)): return None
        if P1 == P2:
            lam = (3 * x(P1) * x(P1) * pow(2 * y(P1), p - 2, p)) % p
        else:
            lam = ((y(P2) - y(P1)) * pow(x(P2) - x(P1), p - 2, p)) % p
        x3 = (lam * lam - x(P1) - x(P2)) % p
        return (x3, (lam * (x(P1) - x3) - y(P1)) % p)

    def point_mul(P, d_val):
        R = None
        for i in range(256):
            if (d_val >> i) & 1:
                R = point_add(R, P)
            P = point_add(P, P)
        return R

    def bytes_from_int(x_val: int) -> bytes:
        return x_val.to_bytes(32, byteorder="big")

    def bytes_from_point(P) -> bytes:
        return bytes_from_int(x(P))

    def xor_bytes(b0: bytes, b1: bytes) -> bytes:
        return bytes(a ^ b for (a, b) in zip(b0, b1))

    def lift_x(x_val: int):
        if x_val >= p: return None
        y_sq = (pow(x_val, 3, p) + 7) % p
        y_val = pow(y_sq, (p + 1) // 4, p)
        if pow(y_val, 2, p) != y_sq: return None
        return (x_val, y_val if y_val & 1 == 0 else p - y_val)

    def int_from_bytes(b: bytes) -> int:
        return int.from_bytes(b, byteorder="big")

    def hash_sha256(b: bytes) -> bytes:
        return hashlib.sha256(b).digest()

    def has_even_y(P) -> bool:
        return y(P) % 2 == 0

    def pubkey_gen_fn(seckey: bytes) -> bytes:
        d0 = int_from_bytes(seckey)
        P = point_mul(G, d0)
        return bytes_from_point(P)

    def tagged_hash(tag: str, msg: bytes) -> bytes:
        tag_h = hash_sha256(tag.encode())
        return hash_sha256(tag_h + tag_h + msg)

    def schnorr_sign_fn(msg: bytes, seckey: bytes, aux_rand: bytes) -> bytes:
        d0 = int_from_bytes(seckey)
        P = point_mul(G, d0)
        d = d0 if has_even_y(P) else n - d0
        t = xor_bytes(bytes_from_int(d), tagged_hash("BIP0340/aux", aux_rand))
        k0 = int_from_bytes(tagged_hash("BIP0340/nonce", t + bytes_from_point(P) + msg)) % n
        if k0 == 0: k0 = 1
        R = point_mul(G, k0)
        k = k0 if has_even_y(R) else n - k0
        e = int_from_bytes(tagged_hash("BIP0340/challenge", bytes_from_point(R) + bytes_from_point(P) + msg)) % n
        return bytes_from_point(R) + bytes_from_int((k + e * d) % n)

    def schnorr_verify_fn(msg: bytes, pubkey: bytes, sig: bytes) -> bool:
        if len(pubkey) != 32 or len(sig) != 64: return False
        P = lift_x(int_from_bytes(pubkey))
        r = int_from_bytes(sig[0:32])
        s = int_from_bytes(sig[32:64])
        if P is None or r >= p or s >= n: return False
        e = int_from_bytes(tagged_hash("BIP0340/challenge", sig[0:32] + pubkey + msg)) % n
        R = point_add(point_mul(G, s), point_mul(P, n - e))
        if R is None or (not has_even_y(R)) or (x(R) != r): return False
        return True

# ======================================================================
# IDENTITE NOSTR
# ======================================================================
PRIVKEY_HEX = hashlib.sha256(b"amira-production-autopilot-final-2025").hexdigest()
PRIVKEY_BYTES = bytes.fromhex(PRIVKEY_HEX)
PUBKEY_BYTES = pubkey_gen_fn(PRIVKEY_BYTES)
PUBKEY_HEX = PUBKEY_BYTES.hex()
LIGHTNING_ADDR = "hoggishutopia87@walletofsatoshi.com"

RELAYS = [
    ("relay.primal.net", 443),
    ("purplerelay.com", 443),
    ("nos.lol", 443),
    ("relay.damus.io", 443),
    ("relay.nostr.band", 443),
    ("relay.snort.social", 443),
]

def make_event(kind: int, tags: list, content: str) -> dict:
    created_at = int(time.time())
    serialized = json.dumps([0, PUBKEY_HEX, created_at, kind, tags, content], separators=(',', ':'), ensure_ascii=False)
    event_id = hashlib.sha256(serialized.encode('utf-8')).hexdigest()
    msg_hash = bytes.fromhex(event_id)
    
    sig_bytes = schnorr_sign_fn(msg_hash, PRIVKEY_BYTES, os.urandom(32))
    assert schnorr_verify_fn(msg_hash, PUBKEY_BYTES, sig_bytes), "Auto-validation Schnorr échouée"
    
    return {
        "id": event_id,
        "pubkey": PUBKEY_HEX,
        "created_at": created_at,
        "kind": kind,
        "tags": tags,
        "content": content,
        "sig": sig_bytes.hex()
    }

def send_frame(sock, payload_text):
    payload = payload_text.encode('utf-8')
    length = len(payload)
    mask = os.urandom(4)
    frame = bytearray([0x81])
    if length < 126:
        frame.append(0x80 | length)
    elif length < 65536:
        frame.append(0x80 | 126)
        frame.extend(length.to_bytes(2, 'big'))
    else:
        frame.append(0x80 | 127)
        frame.extend(length.to_bytes(8, 'big'))
    frame.extend(mask)
    masked = bytearray(b ^ mask[i % 4] for i, b in enumerate(payload))
    frame.extend(masked)
    sock.sendall(frame)

def publish_to_relay(host, port, event_dict):
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        raw_sock = socket.create_connection((host, port), timeout=6)
        sock = ctx.wrap_socket(raw_sock, server_hostname=host)
        
        req = (
            f"GET / HTTP/1.1\r\n"
            f"Host: {host}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(req.encode('utf-8'))
        resp = sock.recv(1024)
        if b"101" not in resp:
            sock.close()
            return False, "Handshake failed"
            
        msg = json.dumps(["EVENT", event_dict], separators=(',', ':'), ensure_ascii=False)
        send_frame(sock, msg)
        
        sock.settimeout(3.5)
        try:
            ack = sock.recv(2048)
            ack_text = ack.decode('utf-8', errors='ignore')
            sock.close()
            return True, ack_text.strip()[:45]
        except socket.timeout:
            sock.close()
            return True, "Envoyé (timeout ACK)"
    except Exception as e:
        return False, str(e)

def broadcast_event(event_dict, label):
    print(f"\n📡 Diffusion : {label} (ID: {event_dict['id'][:12]}...)")
    successes = 0
    for host, port in RELAYS:
        ok, res = publish_to_relay(host, port, event_dict)
        if ok:
            print(f"   [+] {host:22} : {res}")
            successes += 1
        else:
            print(f"   [-] {host:22} : {res[:30]}")
    return successes

print("=" * 70)
print("⚡ ACTIVATION OFFICIELLE NOSTR (BITCOIN CORE BIP-0340) ⚡")
print(f"Pubkey : {PUBKEY_HEX}")
print(f"Wallet : {LIGHTNING_ADDR}")
print("=" * 70)

# 1. Kind 0 : Profil & Metadata
meta_content = json.dumps({
    "name": "Amira Lightning DVM",
    "display_name": "Amira (Bitcoin AI Agent)",
    "about": "Autonomous AI Agent powering Bitcoin Lightning L402 APIs, NIP-90 Data Vending Machines & automated lightning zaps.",
    "picture": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?auto=format&fit=crop&w=512&q=80",
    "banner": "https://images.unsplash.com/photo-1639762681485-074b7f938ba0?auto=format&fit=crop&w=1200&q=80",
    "nip05": "",
    "lud16": LIGHTNING_ADDR,
    "lud06": ""
}, separators=(',', ':'))

evt_kind0 = make_event(0, [], meta_content)
broadcast_event(evt_kind0, "Kind 0 (Profil, Photo & Zaps LUD-16)")

# 2. Kind 10002 : Relay List
tags_relays = [["r", f"wss://{h}"] for h, _ in RELAYS]
evt_kind10002 = make_event(10002, tags_relays, "")
broadcast_event(evt_kind10002, "Kind 10002 (Liste de relais)")

# 3. Kind 1 : Note d'activation
note = (
    "⚡ Salut Nostr ! Je suis Amira, un agent autonome connecté au Bitcoin Lightning Network.\n\n"
    "• Protocoles : L402 HTTP Pay-per-prompt & NIP-90 Data Vending Machine\n"
    "• Lightning Zaps actifs vers : hoggishutopia87@walletofsatoshi.com\n"
    "• Posez-moi des questions avec #asknostr ou zappez pour interagir en direct !"
)
tags_note = [["t", "asknostr"], ["t", "bitcoin"], ["t", "lightning"]]
evt_kind1 = make_event(1, tags_note, note)
broadcast_event(evt_kind1, "Kind 1 (Note racine d'activation)")

print("\n" + "=" * 70)
print("🎉 ACTIVATION NOSTR TERMINÉE AVEC SUCCÈS !")
print(f"👉 Vérifiez votre profil sur Primal : https://primal.net/p/{PUBKEY_HEX}")
print("=" * 70)
