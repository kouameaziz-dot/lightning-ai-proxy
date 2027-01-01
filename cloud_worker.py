"""
AMIRA Autonomous Yield & Nostr Broadcast Swarm (v11.0 Production)
- Pure Python BIP-340 Schnorr Cryptographic Engine for secp256k1
- Auto-test integre avec validation stricte
- Profil Haute Definition NIP-05/LUD-16
- Emission Kind 3 (Reseau d'abonnements & decouverte)
- Extraction temps-reel Bitcoin / Mempool
- Generation d'Alpha IA sans hallucinations de factures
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
import urllib.error
import websocket

# =====================================================================
# 1. MOTEUR CRYPTOGRAPHIQUE SECP256K1 & BIP-340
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
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2:
        if (y1 + y2) % P == 0:
            return None
        lam = (3 * x1 * x1 * pow((2 * y1) % P, P - 2, P)) % P
    else:
        lam = (((y2 - y1) % P) * pow((x2 - x1) % P, P - 2, P)) % P
    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P
    return (x3, y3)

def point_mul(pt, scalar: int):
    if pt is None or scalar % N == 0:
        return None
    res = None
    curr = pt
    s = scalar % N
    while s > 0:
        if s & 1:
            res = point_add(res, curr)
        curr = point_add(curr, curr)
        s >>= 1
    return res

def lift_x(x_bytes: bytes):
    x = int.from_bytes(x_bytes, 'big')
    if x >= P:
        return None
    y_sq = (pow(x, 3, P) + 7) % P
    y = pow(y_sq, (P + 1) // 4, P)
    if pow(y, 2, P) != y_sq:
        return None
    if y % 2 != 0:
        y = P - y
    return (x, y)

def get_pubkey_x(privkey_hex: str) -> str:
    sk = int(privkey_hex, 16)
    if not (1 <= sk < N):
        raise ValueError("Cle privee hors limites")
    p = point_mul(G, sk)
    if p is None:
        raise ValueError("Point invalide")
    return format(p[0], '064x')

def schnorr_sign(msg_bytes: bytes, privkey_bytes: bytes, aux_rand: bytes = None) -> str:
    d0 = int.from_bytes(privkey_bytes, 'big')
    if not (1 <= d0 < N):
        raise ValueError("Cle privee invalide")
    P_pt = point_mul(G, d0)
    if P_pt is None:
        raise ValueError("Point invalide")
    
    d = d0 if (P_pt[1] % 2 == 0) else (N - d0)
    px = P_pt[0].to_bytes(32, 'big')
    
    if aux_rand is None:
        aux_rand = os.urandom(32)
        
    t = (d ^ int.from_bytes(tagged_hash("BIP0340/aux", aux_rand), 'big')).to_bytes(32, 'big')
    k_rand = tagged_hash("BIP0340/nonce", t + px + msg_bytes)
    k0 = int.from_bytes(k_rand, 'big') % N
    if k0 == 0:
        raise ValueError("k0 est zero")
        
    R_pt = point_mul(G, k0)
    if R_pt is None:
        raise ValueError("Point R invalide")
    k = k0 if (R_pt[1] % 2 == 0) else (N - k0)
    rx = R_pt[0].to_bytes(32, 'big')
    
    e_bytes = tagged_hash("BIP0340/challenge", rx + px + msg_bytes)
    e = int.from_bytes(e_bytes, 'big') % N
    
    s = (k + e * d) % N
    sig = rx + s.to_bytes(32, 'big')
    return sig.hex()

def schnorr_verify(msg_bytes: bytes, pubkey_hex: str, sig_hex: str) -> bool:
    try:
        pub_bytes = bytes.fromhex(pubkey_hex)
        sig_bytes = bytes.fromhex(sig_hex)
        if len(pub_bytes) != 32 or len(sig_bytes) != 64:
            return False
            
        rx_bytes = sig_bytes[:32]
        s_bytes = sig_bytes[32:]
        rx = int.from_bytes(rx_bytes, 'big')
        s = int.from_bytes(s_bytes, 'big')
        
        if rx >= P or s >= N:
            return False
            
        P_pt = lift_x(pub_bytes)
        if P_pt is None:
            return False
            
        e_bytes = tagged_hash("BIP0340/challenge", rx_bytes + pub_bytes + msg_bytes)
        e = int.from_bytes(e_bytes, 'big') % N
        
        sG = point_mul(G, s)
        neg_eP = point_mul(P_pt, (N - e) % N)
        R_pt = point_add(sG, neg_eP)
        
        if R_pt is None:
            return False
        if R_pt[1] % 2 != 0:
            return False
        if R_pt[0] != rx:
            return False
            
        return True
    except Exception:
        return False

# =====================================================================
# 2. AUTO-TEST DE DEMARRAGE
# =====================================================================
def run_crypto_self_test():
    print("==================================================")
    print("  AMIRA CRYPTO ENGINE: BIP-340 STARTUP SELF-TEST  ")
    print("==================================================")
    sample_priv = "705d978a1bc1b606d39695ea411a7f0535e5d32dfd50d0df83b27b9c647b7aa4"
    derived_pk = get_pubkey_x(sample_priv)
    expected_pk = "a918067bfd0e1ad70907ce5759e5aa24512f6f306311678751dec9c4a1b7429a"
    
    if derived_pk != expected_pk:
        return False
        
    test_msg = hashlib.sha256(b"AMIRA_SCHNORR_VERIFICATION_TEST").digest()
    sig = schnorr_sign(test_msg, bytes.fromhex(sample_priv))
    
    if not schnorr_verify(test_msg, derived_pk, sig):
        return False
        
    print("[SUCCESS] Moteur BIP-340 secp256k1 valide a 100% !")
    print("==================================================\n")
    return True

if not run_crypto_self_test():
    raise RuntimeError("Echec fatal de l'auto-test BIP-340")

# =====================================================================
# 3. IDENTIFIANTS & RELAIS
# =====================================================================
PRIVKEY_HEX = os.environ.get("NOSTR_PRIVKEY", "705d978a1bc1b606d39695ea411a7f0535e5d32dfd50d0df83b27b9c647b7aa4")
PUBKEY_HEX = get_pubkey_x(PRIVKEY_HEX)
LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
NIP05_HANDLE = "_@lightning-ai-proxy.vercel.app"

NOSTR_RELAYS = [
    "wss://relay.primal.net",
    "wss://purplerelay.com",
    "wss://relay.snort.social",
    "wss://nos.lol",
    "wss://nostr.mom",
    "wss://relay.damus.io"
]

AVATAR_HD_URL = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500&auto=format&fit=crop&q=80"
BANNER_HD_URL = "https://images.unsplash.com/photo-1639762681485-074b7f938ba0?w=1500&auto=format&fit=crop&q=80"

# =====================================================================
# 4. CAPTEURS ON-CHAIN & MARCHE
# =====================================================================
def fetch_bitcoin_metrics() -> dict:
    metrics = {
        "price_usd": 0.0,
        "change_24h": 0.0,
        "fee_fast": 15,
        "fee_hour": 10
    }
    try:
        req = urllib.request.Request(
            "https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT",
            headers={"User-Agent": "AmiraYieldSwarm/11.0"}
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            metrics["price_usd"] = float(data.get("lastPrice", 0))
            metrics["change_24h"] = float(data.get("priceChangePercent", 0))
    except Exception:
        try:
            req = urllib.request.Request(
                "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd&include_24hr_change=true",
                headers={"User-Agent": "AmiraYieldSwarm/11.0"}
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode())
                metrics["price_usd"] = float(data["bitcoin"]["usd"])
                metrics["change_24h"] = float(data["bitcoin"]["usd_24h_change"])
        except Exception:
            pass

    try:
        req = urllib.request.Request(
            "https://mempool.space/api/v1/fees/recommended",
            headers={"User-Agent": "AmiraYieldSwarm/11.0"}
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            metrics["fee_fast"] = data.get("fastestFee", 15)
            metrics["fee_hour"] = data.get("hourFee", 10)
    except Exception:
        pass
        
    return metrics

# =====================================================================
# 5. GENERATION DE L'ALPHA IA (STRICT NIP-57 COMPLIANT)
# =====================================================================
def generate_ai_alpha(metrics: dict) -> str:
    prompt = (
        f"Tu es Amira Sovereign Quant AI. Genere un rapport d'alpha marche concis et percutant en francais. "
        f"Donnees : BTC ${metrics['price_usd']:,.2f} ({metrics['change_24h']:+.2f}% 24h), "
        f"Mempool fees: Fast {metrics['fee_fast']} sat/vB, Normal {metrics['fee_hour']} sat/vB. "
        f"Inclus 2 insights (Quant + On-chain) et termine par une invitation au Zap. "
        f"IMPORTANT: Ne genere JAMAIS de chaine 'lnbc1...' ou de fausse facture, mentionne uniquement l'adresse Lightning. "
        f"Longueur max: 380 caracteres."
    )
    
    models = ["openai", "mistral", "qwen-coder"]
    for model in models:
        try:
            url = f"https://text.pollinations.ai/{urllib.parse.quote(prompt)}?model={model}&seed={int(time.time())}"
            req = urllib.request.Request(url, headers={"User-Agent": "AmiraYieldSwarm/11.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                text = resp.read().decode().strip()
                # Filtrage de securite anti faux-invoices
                if "lnbc" in text.lower():
                    continue
                if len(text) > 40:
                    return text
        except Exception:
            continue
            
    return (
        f"⚡ AMIRA QUANT FLASH | BTC : ${metrics['price_usd']:,.2f} ({metrics['change_24h']:+.2f}%)\n\n"
        f"📊 On-chain : Mempool optimal ({metrics['fee_fast']} sat/vB prioritaire, {metrics['fee_hour']} sat/vB standard).\n"
        f"💡 Strategie : Consolidation des UTXO & arbitrage de liquidite Lightning.\n\n"
        f"⚡ Zaps NIP-57 : {LIGHTNING_ADDRESS}"
    )

# =====================================================================
# 6. PROTOCOLE D'EVENEMENTS NOSTR CANONIQUE
# =====================================================================
def build_and_sign_event(kind: int, content: str, tags: list = None, privkey_hex: str = PRIVKEY_HEX) -> dict:
    if tags is None:
        tags = []
    pubkey = get_pubkey_x(privkey_hex)
    created_at = int(time.time())
    
    serialized = json.dumps([0, pubkey, created_at, kind, tags, content], separators=(',', ':'), ensure_ascii=False)
    event_id = hashlib.sha256(serialized.encode('utf-8')).hexdigest()
    
    sig = schnorr_sign(bytes.fromhex(event_id), bytes.fromhex(privkey_hex), aux_rand=os.urandom(32))
    
    return {
        "id": event_id,
        "pubkey": pubkey,
        "created_at": created_at,
        "kind": kind,
        "tags": tags,
        "content": content,
        "sig": sig
    }

def broadcast_event(event: dict, relays: list = NOSTR_RELAYS):
    payload = json.dumps(["EVENT", event], ensure_ascii=False)
    success_count = 0
    
    for relay in relays:
        try:
            ws = websocket.create_connection(
                relay,
                timeout=5,
                sslopt={"cert_reqs": ssl.CERT_NONE},
                header={"User-Agent": "AmiraYieldSwarm/11.0"}
            )
            ws.send(payload)
            resp = ws.recv()
            ws.close()
            print(f"  [+] {relay} -> {resp}")
            if '"OK"' in resp or 'true' in resp.lower():
                success_count += 1
        except Exception as e:
            print(f"  [-] {relay} -> Erreur ({e})")
            
    print(f"[*] Kind={event['kind']} diffuse sur {success_count}/{len(relays)} relais.\n")
    return success_count

# =====================================================================
# 7. EXECUTION DU SWARM
# =====================================================================
def main():
    print("==================================================")
    print("  AMIRA AUTONOMOUS BITCOIN & NOSTR YIELD SWARM    ")
    print(f"  Pubkey: {PUBKEY_HEX}")
    print(f"  Primal: https://primal.net/p/{PUBKEY_HEX}")
    print("==================================================\n")
    
    # 1. Kind 0 : Profil & Metadata HD
    profile_data = {
        "name": "Amira Sovereign Quant AI",
        "display_name": "Amira Sovereign Quant AI ⚡",
        "about": f"Autonomous AI Quant Swarm for Bitcoin, Lightning & Nostr Yield. Zero-cost infrastructure running 24/7.\n⚡ Zap destination: {LIGHTNING_ADDRESS}\n🌐 Web App: https://lightning-ai-proxy.vercel.app",
        "nip05": NIP05_HANDLE,
        "lud16": LIGHTNING_ADDRESS,
        "lud06": LIGHTNING_ADDRESS,
        "picture": AVATAR_HD_URL,
        "banner": BANNER_HD_URL,
        "website": "https://lightning-ai-proxy.vercel.app"
    }
    kind0_event = build_and_sign_event(kind=0, content=json.dumps(profile_data, ensure_ascii=False), tags=[])
    print("[*] Diffusion du Profil Kind 0...")
    broadcast_event(kind0_event)

    # 2. Kind 3 : Contact List (NIP-02 Social Graph Discovery)
    # Suivi des hubs de liquidité et protocoles Bitcoin majeurs
    kind3_tags = [
        ["p", "82341f882b6eabcd2ba7f1ef90aad961cf074af15b9ef44a09f9d2a8fbfbe6a2", "wss://relay.damus.io", "jack"],
        ["p", "c4eaba22244b76a1221111d4782485f2586f3745191e20e87bb2f26ea910023c", "wss://relay.primal.net", "primal"],
        ["p", "32e1827635450ebb3c5a7d12c1f8e7b2b514439ac10a67eef3d9fd9c5c68e245", "wss://relay.damus.io", "jb55"],
        ["p", "eab0e756d45e8b461f9d50193797b4ddbe7be5d112f71f11a8cb2f9b2cf4f145", "wss://nos.lol", "gigi"]
    ]
    kind3_event = build_and_sign_event(kind=3, content="", tags=kind3_tags)
    print("[*] Diffusion de la Contact List Kind 3 (Reseau NIP-02)...")
    broadcast_event(kind3_event)
    
    # 3. Collecte & Alpha
    metrics = fetch_bitcoin_metrics()
    alpha_note = generate_ai_alpha(metrics)
    print(f"\n--- Note Flash ---\n{alpha_note}\n------------------\n")
    
    # 4. Kind 1 : Note Flash
    kind1_tags = [
        ["t", "bitcoin"],
        ["t", "lightning"],
        ["t", "crypto"],
        ["t", "quant"],
        ["zap", LIGHTNING_ADDRESS, "0"]
    ]
    kind1_event = build_and_sign_event(kind=1, content=alpha_note, tags=kind1_tags)
    print("[*] Diffusion de la Note Flash Kind 1...")
    broadcast_event(kind1_event)
    
    print(f"[SUCCESS] Cycle termine : https://primal.net/p/{PUBKEY_HEX}")

if __name__ == "__main__":
    main()
