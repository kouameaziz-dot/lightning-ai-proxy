"""
⚡ Lightning AI - Nostr Data Vending Machine (NIP-90 + NIP-89)
Version Cloud optimisée pour GitHub Actions 24/7.
"""

import os
import sys
import json
import time
import ssl
import hashlib
import requests
import threading
from typing import Optional
import websocket

LIGHTNING_ADDRESS = os.getenv("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")
PRICE_SATS = int(os.getenv("PRICE_SATS", "21"))
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Relais Nostr fiables
RELAYS = [
    "wss://nos.lol",
    "wss://relay.primal.net",
    "wss://purplerelay.com"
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

# Clé DVM déterministe basée sur l'adresse Lightning pour cohérence
DVM_SEED = hashlib.sha256(f"dvm_{LIGHTNING_ADDRESS}".encode()).hexdigest()
DVM_PRIVKEY_INT = int(DVM_SEED, 16) % N_SECP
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

processed_jobs = set()

def handle_dvm_request(ws, event: dict):
    event_id = event.get("id")
    if event_id in processed_jobs: return
    processed_jobs.add(event_id)

    sender = event.get("pubkey")
    prompt = event.get("content", "").strip()
    kind = event.get("kind")
    
    print(f"\n⚡ [JOB REÇU SUR NOSTR] Kind {kind} de {sender[:8]}... : '{prompt[:50]}...'")

    invoice = get_lightning_invoice(PRICE_SATS)
    feedback_tags = [
        ["e", event_id],
        ["p", sender],
        ["status", "processing"]
    ]
    if invoice:
        feedback_tags.append(["amount", str(PRICE_SATS * 1000), invoice])
        feedback_tags.append(["bolt11", invoice])

    ws.send(json.dumps(["EVENT", create_signed_event(7000, f"Traitement en cours ({PRICE_SATS} sats)", feedback_tags)]))

    ai_response = query_ai(prompt if prompt else "Bonjour")
    print(f"🤖 [RÉPONSE IA PRÊTE] : '{ai_response[:60]}...'")

    result_kind = kind + 1000 if 5000 <= kind < 6000 else 6000
    result_tags = [
        ["e", event_id],
        ["p", sender],
        ["request", json.dumps(event)]
    ]
    if invoice:
        result_tags.append(["bolt11", invoice])

    ws.send(json.dumps(["EVENT", create_signed_event(result_kind, ai_response, result_tags)]))
    print(f"✅ [RÉSULTAT DÉLIVRÉ] Facture {PRICE_SATS} sats envoyée au client !")

def announce_dvm(ws):
    meta = {
        "name": "Lightning AI DVM",
        "about": f"Autonomous Cloud AI Worker. 21 sats/job.",
        "lud16": LIGHTNING_ADDRESS
    }
    ws.send(json.dumps(["EVENT", create_signed_event(0, json.dumps(meta))]))

    dvm_announcement = {
        "name": "Lightning AI Proxy DVM",
        "about": "Autonomous NIP-90 LLM inference provider.",
        "nip90": {"k": [5000, 5050]}
    }
    tags = [
        ["d", "lightning-ai-dvm"],
        ["k", "5000"],
        ["k", "5050"],
        ["p", DVM_PUBKEY_HEX]
    ]
    ws.send(json.dumps(["EVENT", create_signed_event(31990, json.dumps(dvm_announcement), tags)]))

def run_worker(relay_url: str, stop_time: float):
    while time.time() < stop_time:
        ws = None
        try:
            ws = websocket.WebSocket(sslopt={"cert_reqs": ssl.CERT_NONE})
            ws.settimeout(60)
            ws.connect(relay_url)
            
            announce_dvm(ws)
            print(f"📢 [DVM CONNECTÉE] Relais {relay_url} actif.")

            sub_req = ["REQ", "dvm_listen", {
                "kinds": [5000, 5050],
                "since": int(time.time()) - 30
            }]
            ws.send(json.dumps(sub_req))

            while time.time() < stop_time:
                try:
                    msg = ws.recv()
                    if not msg: continue
                    data = json.loads(msg)
                    if data[0] == "EVENT" and len(data) >= 3:
                        threading.Thread(target=handle_dvm_request, args=(ws, data[2]), daemon=True).start()
                except websocket.WebSocketTimeoutException:
                    ws.ping()
        except Exception as e:
            time.sleep(10)

if __name__ == "__main__":
    # Tourne pendant 4h50 puis passe le relais au job suivant sur GitHub Actions
    RUN_DURATION = 4 * 3600 + 50 * 60
    stop_at = time.time() + RUN_DURATION

    print("=" * 65)
    print("⚡ NOSTR DVM CLOUD RUNNER DÉMARRÉ (24/7 AUTONOME)")
    print(f"🎯 Portefeuille : {LIGHTNING_ADDRESS}")
    print(f"🔑 Clé Publique  : {DVM_PUBKEY_HEX}")
    print(f"⏳ Session Cloud : 4h50 (Relais automatique)")
    print("=" * 65)

    threads = []
    for r in RELAYS:
        t = threading.Thread(target=run_worker, args=(r, stop_at), daemon=True)
        t.start()
        threads.append(t)

    while time.time() < stop_at:
        time.sleep(5)

    print("\n🔄 Rotation de session Cloud terminée. Le prochain runner prend le relais.")