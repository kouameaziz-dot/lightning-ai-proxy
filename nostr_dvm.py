"""
⚡ Lightning AI - Nostr Data Vending Machine (NIP-90 Worker)
Écoute les requêtes IA sur les relais Nostr, calcule les réponses et encaisse les satoshis.
"""

import os
import sys
import json
import time
import ssl
import hashlib
import requests
import threading
from typing import Optional, Dict, Any
import websocket

LIGHTNING_ADDRESS = os.getenv("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")
PRICE_SATS = int(os.getenv("PRICE_SATS", "21"))
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net"
]

# --- Cryptographie Pure-Python BIP-340 Schnorr (secp256k1) ---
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

# --- Gestion des Clés Nostr de votre DVM ---
KEY_FILE = "dvm_key.hex"
if os.path.exists(KEY_FILE):
    with open(KEY_FILE, "r") as f:
        DVM_PRIVKEY_HEX = f.read().strip()
else:
    DVM_PRIVKEY_HEX = os.urandom(32).hex()
    with open(KEY_FILE, "w") as f:
        f.write(DVM_PRIVKEY_HEX)

DVM_PRIVKEY_INT = int(DVM_PRIVKEY_HEX, 16) % N_SECP
DVM_PUBKEY_HEX = get_pubkey(DVM_PRIVKEY_INT)

def create_signed_event(kind: int, content: str, tags: list = None) -> dict:
    if tags is None: tags = []
    created_at = int(time.time())
    canonical = json.dumps([0, DVM_PUBKEY_HEX, created_at, kind, tags, content], separators=(',', ':'), ensure_ascii=False)
    event_id = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    sig = schnorr_sign(bytes.fromhex(event_id), DVM_PRIVKEY_INT)
    return {
        "id": event_id,
        "pubkey": DVM_PUBKEY_HEX,
        "created_at": created_at,
        "kind": kind,
        "tags": tags,
        "content": content,
        "sig": sig
    }

# --- Facturation Lightning (LNURL-Pay) ---
def get_lightning_invoice(amount_sats: int) -> Optional[str]:
    try:
        user, domain = LIGHTNING_ADDRESS.strip().split("@")
        r1 = requests.get(f"https://{domain}/.well-known/lnurlp/{user}", timeout=5)
        cb = r1.json().get("callback")
        if cb:
            r2 = requests.get(f"{cb}?amount={amount_sats * 1000}", timeout=5)
            return r2.json().get("pr")
    except Exception:
        pass
    return None

# --- Inférence IA Gratuite ---
def query_ai(prompt: str) -> str:
    try:
        models = ["meta-llama/llama-3.2-3b-instruct:free", "google/gemini-2.0-flash-exp:free"]
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY.strip() if OPENROUTER_API_KEY else 'dummy_key'}",
            "Content-Type": "application/json"
        }
        for m in models:
            try:
                payload = {
                    "model": m,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 400
                }
                res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=12)
                if res.status_code == 200:
                    choices = res.json().get("choices", [])
                    if choices:
                        return choices[0].get("message", {}).get("content", "").strip()
            except Exception:
                continue
    except Exception as e:
        return f"Erreur de traitement: {str(e)}"
    return "Service temporairement indisponible."

# --- Gestionnaire de Jobs Nostr ---
processed_jobs = set()

def handle_dvm_request(ws, event: dict):
    event_id = event.get("id")
    if event_id in processed_jobs: return
    processed_jobs.add(event_id)

    sender = event.get("pubkey")
    prompt = event.get("content", "").strip()
    kind = event.get("kind")
    
    print(f"\n⚡ [JOB REÇU] Kind {kind} de {sender[:8]}... : '{prompt[:40]}...'")

    # 1. Envoi du Feedback (Traitement en cours + Facture Lightning)
    invoice = get_lightning_invoice(PRICE_SATS)
    feedback_tags = [
        ["e", event_id],
        ["p", sender],
        ["status", "payment-required" if invoice else "processing"]
    ]
    if invoice:
        feedback_tags.append(["amount", str(PRICE_SATS * 1000), invoice])
        feedback_tags.append(["bolt11", invoice])

    feedback_event = create_signed_event(7000, f"Traitement en cours ({PRICE_SATS} sats requis)", feedback_tags)
    ws.send(json.dumps(["EVENT", feedback_event]))

    # 2. Exécution de l'IA
    ai_response = query_ai(prompt if prompt else "Bonjour")
    print(f"🤖 [IA RÉPONSE GÉNÉRÉE] : '{ai_response[:60]}...'")

    # 3. Publication du Résultat NIP-90 (Kind 6050 pour Text Gen, ou Kind 6000)
    result_kind = kind + 1000 if 5000 <= kind < 6000 else 6000
    result_tags = [
        ["e", event_id],
        ["p", sender],
        ["request", json.dumps(event)]
    ]
    if invoice:
        result_tags.append(["bolt11", invoice])

    result_event = create_signed_event(result_kind, ai_response, result_tags)
    ws.send(json.dumps(["EVENT", result_event]))
    print(f"✅ [RÉSULTAT ENVOYÉ] Facture {PRICE_SATS} sats attachée vers {LIGHTNING_ADDRESS}")

def publish_dvm_profile(ws):
    metadata = {
        "name": "Lightning AI DVM",
        "about": f"Autonomous NIP-90 AI DVM. Pay-per-job ({PRICE_SATS} sats). Powered by Bitcoin Lightning.",
        "lud16": LIGHTNING_ADDRESS,
        "nip05": ""
    }
    profile_event = create_signed_event(0, json.dumps(metadata))
    ws.send(json.dumps(["EVENT", profile_event]))

def run_worker(relay_url: str):
    while True:
        try:
            print(f"🌐 Connexion au relais {relay_url}...")
            ws = websocket.create_connection(relay_url, timeout=10, sslopt={"cert_reqs": ssl.CERT_NONE})
            
            publish_dvm_profile(ws)
            
            # Écoute des requêtes NIP-90 (Text Gen 5050, Text Proc 5000, Mentions)
            sub_req = ["REQ", "dvm_sub", {
                "kinds": [5000, 5050],
                "since": int(time.time()) - 60
            }]
            ws.send(json.dumps(sub_req))
            print(f"👂 [ÉCOUTE ACTIVE] Relais {relay_url} prêt à recevoir des jobs.")

            while True:
                msg = ws.recv()
                data = json.loads(msg)
                if data[0] == "EVENT" and len(data) >= 3:
                    event = data[2]
                    threading.Thread(target=handle_dvm_request, args=(ws, event), daemon=True).start()
        except Exception as e:
            print(f"⚠️ Déconnexion de {relay_url} ({e}). Reconnexion dans 10s...")
            time.sleep(10)

if __name__ == "__main__":
    print("=" * 65)
    print(f"⚡ NOSTR DATA VENDING MACHINE (NIP-90) DÉMARRÉE")
    print(f"🎯 Portefeuille Récepteur : {LIGHTNING_ADDRESS}")
    print(f"🔑 Clé Publique DVM (Hex)  : {DVM_PUBKEY_HEX}")
    print(f"💰 Tarif par Job IA        : {PRICE_SATS} Satoshis")
    print("=" * 65)

    # Lancement des écouteurs en parallèle sur les relais
    threads = []
    for r in RELAYS:
        t = threading.Thread(target=run_worker, args=(r,), daemon=True)
        t.start()
        threads.append(t)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nArrêt du Worker DVM.")