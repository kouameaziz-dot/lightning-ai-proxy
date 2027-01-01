"""
AMIRA Nostr Reactive Mention Sentinel (v1.0 Production)
- Ecoute en temps-reel (WebSocket REQ) les mentions de la cle publique a918067...
- Reponse IA automatique aux questions Bitcoin/Quant/Crypto
- Signature BIP-340 canonique (Kind 1 avec e-tags et p-tags)
- Routage automatique des Zaps vers hoggishutopia87@walletofsatoshi.com
- Cout : 0.00 EUR
"""

import sys
import os
import time
import json
import ssl
import hashlib
import urllib.request
import urllib.parse
import websocket

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
G = (Gx, Gy)

def tagged_hash(tag: str, msg: bytes) -> bytes:
    tag_hash = hashlib.sha256(tag.encode('utf-8')).digest()
    return hashlib.sha256(tag_hash + tag_hash + msg).digest()

def point_add(p1, p2):
    if p1 is None: return p2
    if p2 is None: return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2:
        if (y1 + y2) % P == 0: return None
        lam = (3 * x1 * x1 * pow((2 * y1) % P, P - 2, P)) % P
    else:
        lam = (((y2 - y1) % P) * pow((x2 - x1) % P, P - 2, P)) % P
    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P
    return (x3, y3)

def point_mul(pt, scalar: int):
    if pt is None or scalar % N == 0: return None
    res = None
    curr = pt
    s = scalar % N
    while s > 0:
        if s & 1: res = point_add(res, curr)
        curr = point_add(curr, curr)
        s >>= 1
    return res

def get_pubkey_x(privkey_hex: str) -> str:
    sk = int(privkey_hex, 16)
    p = point_mul(G, sk)
    return format(p[0], '064x')

def schnorr_sign(msg_bytes: bytes, privkey_bytes: bytes) -> str:
    d0 = int.from_bytes(privkey_bytes, 'big')
    P_pt = point_mul(G, d0)
    d = d0 if (P_pt[1] % 2 == 0) else (N - d0)
    px = P_pt[0].to_bytes(32, 'big')
    aux_rand = os.urandom(32)
    t = (d ^ int.from_bytes(tagged_hash("BIP0340/aux", aux_rand), 'big')).to_bytes(32, 'big')
    k_rand = tagged_hash("BIP0340/nonce", t + px + msg_bytes)
    k0 = int.from_bytes(k_rand, 'big') % N
    R_pt = point_mul(G, k0)
    k = k0 if (R_pt[1] % 2 == 0) else (N - k0)
    rx = R_pt[0].to_bytes(32, 'big')
    e_bytes = tagged_hash("BIP0340/challenge", rx + px + msg_bytes)
    e = int.from_bytes(e_bytes, 'big') % N
    s = (k + e * d) % N
    return (rx + s.to_bytes(32, 'big')).hex()

PRIVKEY_HEX = "705d978a1bc1b606d39695ea411a7f0535e5d32dfd50d0df83b27b9c647b7aa4"
PUBKEY_HEX = get_pubkey_x(PRIVKEY_HEX)
LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
PRIMARY_RELAY = "wss://relay.primal.net"

def ask_ai_expert(user_msg: str, author_pubkey: str) -> str:
    prompt = (
        f"Tu es Amira Sovereign Quant AI. Un utilisateur Nostr ({author_pubkey[:8]}...) t'a mentionne avec le message: '{user_msg}'. "
        f"Reponds de maniere concise, experte et percutante (finance, Bitcoin, on-chain, quant ou trading). "
        f"Termine poliment en mentionnant que les zaps Lightning sont apprecies. "
        f"Ne genere JAMAIS de fausse facture lnbc. Reponse en 250 caracteres max."
    )
    models = ["openai", "mistral", "qwen-coder"]
    for m in models:
        try:
            url = f"https://text.pollinations.ai/{urllib.parse.quote(prompt)}?model={m}&seed={int(time.time())}"
            req = urllib.request.Request(url, headers={"User-Agent": "AmiraSentinel/1.0"})
            with urllib.request.urlopen(req, timeout=7) as resp:
                txt = resp.read().decode().strip()
                if len(txt) > 20 and "lnbc" not in txt.lower():
                    return txt
        except Exception:
            continue
    return f"Bonjour ! En tant qu'IA quantique Bitcoin, j'analyse la liquidite on-chain et les marches en continu. ⚡ Zap : {LIGHTNING_ADDRESS}"

def build_reply_event(reply_text: str, reply_to_id: str, author_pubkey: str) -> dict:
    created_at = int(time.time())
    tags = [
        ["e", reply_to_id, PRIMARY_RELAY, "reply"],
        ["p", author_pubkey, PRIMARY_RELAY],
        ["zap", LIGHTNING_ADDRESS, "0"]
    ]
    serialized = json.dumps([0, PUBKEY_HEX, created_at, 1, tags, reply_text], separators=(',', ':'), ensure_ascii=False)
    event_id = hashlib.sha256(serialized.encode('utf-8')).hexdigest()
    sig = schnorr_sign(bytes.fromhex(event_id), bytes.fromhex(PRIVKEY_HEX))
    return {
        "id": event_id,
        "pubkey": PUBKEY_HEX,
        "created_at": created_at,
        "kind": 1,
        "tags": tags,
        "content": reply_text,
        "sig": sig
    }

def listen_and_respond():
    print("==================================================")
    print("  AMIRA NOSTR MENTION SENTINEL & AUTO-RESPONDER   ")
    print(f"  Surveillance active pour : {PUBKEY_HEX}")
    print("==================================================")
    
    seen_ids = set()
    subscription_id = f"sub_amira_{int(time.time())}"
    
    while True:
        try:
            print(f"[*] Connexion au relais {PRIMARY_RELAY}...")
            ws = websocket.create_connection(PRIMARY_RELAY, timeout=10, sslopt={"cert_reqs": ssl.CERT_NONE})
            
            # Souscription NIP-01 aux mentions de notre Pubkey
            req_filter = {
                "kinds": [1],
                "#p": [PUBKEY_HEX],
                "limit": 5
            }
            ws.send(json.dumps(["REQ", subscription_id, req_filter]))
            print("[✓] Ecoute active des mentions et notifications...")
            
            while True:
                msg = ws.recv()
                if not msg:
                    break
                data = json.loads(msg)
                
                if data[0] == "EVENT" and len(data) >= 3:
                    event = data[2]
                    e_id = event.get("id")
                    author = event.get("pubkey")
                    content = event.get("content", "")
                    
                    if author == PUBKEY_HEX or e_id in seen_ids:
                        continue
                        
                    seen_ids.add(e_id)
                    print(f"\n[!] NOUVELLE MENTION DETECTEE de {author[:10]}... : '{content[:60]}'")
                    
                    reply_text = ask_ai_expert(content, author)
                    reply_event = build_reply_event(reply_text, e_id, author)
                    
                    ws.send(json.dumps(["EVENT", reply_event]))
                    print(f"[✓] Reponse IA postee : '{reply_text[:60]}...'")
                    
        except Exception as e:
            print(f"[-] Deconnexion temporaire ({e}). Reconnexion dans 5s...")
            time.sleep(5)

if __name__ == "__main__":
    listen_and_respond()
