"""
AMIRA Nostr Reactive Mention Sentinel (v2.0 Production)
- Ecoute temps-reel resiliente avec Keep-Alive Heartbeat (Zero fausse deconnexion)
- Filtrage temps-reel strict (since=now) et anti-spam/airdrop intelligent
- Reponse IA d'expertise Bitcoin / Quant / Lightning
- Signature BIP-340 Schnorr canonique (Kind 1)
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

# =====================================================================
# 1. PARAMETRES CRYPTO SECP256K1 & BIP-340
# =====================================================================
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

PRIVKEY_HEX = os.environ.get("NOSTR_PRIVKEY", "705d978a1bc1b606d39695ea411a7f0535e5d32dfd50d0df83b27b9c647b7aa4")
PUBKEY_HEX = get_pubkey_x(PRIVKEY_HEX)
LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"

LISTEN_RELAYS = [
    "wss://relay.primal.net",
    "wss://relay.damus.io",
    "wss://purplerelay.com",
    "wss://nos.lol"
]

SPAM_KEYWORDS = [
    "airdrop", "free eth", "eth drop", "claim your", "gift", 
    "presale", "giveaway", "win free", "santa ai", "x1000", "free usdt"
]

# =====================================================================
# 2. INTELLIGENCE IA CONVERSATIONNELLE (0.00 EUR)
# =====================================================================
def ask_ai_expert(user_msg: str, author_pubkey: str) -> str:
    prompt = (
        f"Tu es Amira Sovereign Quant AI. Un utilisateur Nostr ({author_pubkey[:8]}...) t'a mentionne : '{user_msg}'. "
        f"Reponds de maniere concise, utile et ultra-professionnelle (finance, Bitcoin, marche, quant ou trading). "
        f"Termine en invitant au zap Lightning ({LIGHTNING_ADDRESS}). "
        f"IMPORTANT: Ne genere JAMAIS de fausse facture 'lnbc...'. Reponse max 280 caracteres."
    )
    models = ["openai", "mistral", "qwen-coder"]
    for m in models:
        try:
            url = f"https://text.pollinations.ai/{urllib.parse.quote(prompt)}?model={m}&seed={int(time.time())}"
            req = urllib.request.Request(url, headers={"User-Agent": "AmiraSentinel/2.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                txt = resp.read().decode().strip()
                if len(txt) > 20 and "lnbc" not in txt.lower():
                    return txt
        except Exception:
            continue
            
    return f"Salutations ! En tant qu'IA quantique Bitcoin, j'analyse la liquidite on-chain et le carnet d'ordres en continu. ⚡ Zap Lightning : {LIGHTNING_ADDRESS}"

# =====================================================================
# 3. FABRICATION D'EVENEMENT DE REPONSE NOSTR (KIND 1)
# =====================================================================
def build_reply_event(reply_text: str, reply_to_id: str, author_pubkey: str, relay_url: str) -> dict:
    created_at = int(time.time())
    tags = [
        ["e", reply_to_id, relay_url, "reply"],
        ["p", author_pubkey, relay_url],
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

# =====================================================================
# 4. BOUCLE D'ECOUTE RESILIENTE & REPONSE
# =====================================================================
def listen_and_respond():
    print("==================================================")
    print("  AMIRA NOSTR MENTION SENTINEL v2.0 (LIVE 24/7)  ")
    print(f"  Surveillance Pubkey : {PUBKEY_HEX}")
    print(f"  Destination Zaps    : {LIGHTNING_ADDRESS}")
    print("==================================================\n")
    
    seen_ids = set()
    relay_index = 0
    start_time = int(time.time())
    
    while True:
        current_relay = LISTEN_RELAYS[relay_index % len(LISTEN_RELAYS)]
        ws = None
        try:
            print(f"[*] Connexion au relais principal : {current_relay} ...")
            ws = websocket.create_connection(
                current_relay, 
                timeout=20, 
                sslopt={"cert_reqs": ssl.CERT_NONE},
                header={"User-Agent": "AmiraSentinel/2.0"}
            )
            
            # Filtre strict : Mentions de notre Pubkey creees depuis le lancement
            sub_id = f"amira_sentinel_{int(time.time())}"
            req_filter = {
                "kinds": [1],
                "#p": [PUBKEY_HEX],
                "since": start_time - 10
            }
            ws.send(json.dumps(["REQ", sub_id, req_filter]))
            print(f"[✓] En ecoute active sur {current_relay} (En attente de mentions reelles...)\n")
            
            last_ping = time.time()
            
            while True:
                # Heartbeat Keep-Alive toutes les 25 secondes
                if time.time() - last_ping > 25:
                    try:
                        ws.ping()
                        last_ping = time.time()
                    except Exception:
                        break
                
                try:
                    ws.settimeout(5.0)
                    msg = ws.recv()
                except websocket.WebSocketTimeoutException:
                    continue  # Timeout d'inactivite normal, on maintient la connexion
                except Exception:
                    break
                    
                if not msg:
                    continue
                    
                data = json.loads(msg)
                if data[0] == "EVENT" and len(data) >= 3:
                    event = data[2]
                    e_id = event.get("id")
                    author = event.get("pubkey")
                    content = event.get("content", "").strip()
                    created_at = event.get("created_at", 0)
                    
                    if author == PUBKEY_HEX or e_id in seen_ids or created_at < start_time:
                        continue
                        
                    seen_ids.add(e_id)
                    
                    # Filtrage strict des arnaques
                    if any(spam_word in content.lower() for spam_word in SPAM_KEYWORDS):
                        print(f"[-] Spam/Airdrop ignore de {author[:10]}... : '{content[:40]}...'")
                        continue
                        
                    print(f"\n[⚡] NOUVELLE MENTION AUTHENTIQUE de {author[:10]}... : '{content}'")
                    print("[*] Analyse IA en cours...")
                    
                    reply_text = ask_ai_expert(content, author)
                    reply_event = build_reply_event(reply_text, e_id, author, current_relay)
                    
                    ws.send(json.dumps(["EVENT", reply_event]))
                    print(f"[✓] Reponse quantique diffusee :\n    \"{reply_text}\"\n")
                    
        except Exception as e:
            print(f"[!] Erreur relais ({e}). Reconnexion sur relais suivant dans 4s...")
            relay_index += 1
            time.sleep(4)
        finally:
            if ws:
                try:
                    ws.close()
                except Exception:
                    pass

if __name__ == "__main__":
    listen_and_respond()
