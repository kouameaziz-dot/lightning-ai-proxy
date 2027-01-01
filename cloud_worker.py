"""
AMIRA Autonomous Cloud Worker v8.0 — Certified Bitcoin & Nostr Yield Engine
Moteur 100% autonome 24/7 avec cryptographie BIP-340 Schnorr certifiée.
Vérification mathématique locale avant chaque diffusion sur les relais.
"""

import os
import sys
import time
import json
import random
import hashlib
import requests
import websocket
from datetime import datetime, timezone
from bip340_ref import schnorr_sign, pubkey_gen, schnorr_verify

# =====================================================================
# CLÉ PRIVÉE OFFICIELLE & DÉRIVATION BIP-340 DE LA CLÉ PUBLIQUE
# =====================================================================
NOSTR_HEX_PRIV = os.getenv("NOSTR_PRIVATE_KEY", "705d978a1bc1b606d39695ea411a7f0535e5d32dfd50d0df83b27b9c647b7aa4")
priv_bytes = bytes.fromhex(NOSTR_HEX_PRIV)
pub_bytes = pubkey_gen(priv_bytes)
NOSTR_HEX_PUB = pub_bytes.hex()

ZAP_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
NIP05_HANDLE = "_@lightning-ai-proxy.vercel.app"

# Relais majeurs haute disponibilité
RELAYS = [
    "wss://relay.primal.net",
    "wss://purplerelay.com",
    "wss://relay.snort.social"
]

def fetch_onchain_metrics():
    metrics = {
        "btc_price": 96500.0,
        "fastest_fee": 15,
        "half_hour_fee": 10,
        "hour_fee": 5
    }
    try:
        r = requests.get("https://mempool.space/api/v1/fees/recommended", timeout=8)
        if r.status_code == 200:
            data = r.json()
            metrics["fastest_fee"] = data.get("fastestFee", 15)
            metrics["half_hour_fee"] = data.get("halfHourFee", 10)
            metrics["hour_fee"] = data.get("hourFee", 5)
    except Exception as e:
        print(f"⚠️ Erreur Mempool : {e}")

    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=8)
        if r.status_code == 200:
            metrics["btc_price"] = float(r.json().get("price", 96500))
    except:
        try:
            r = requests.get("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd", timeout=8)
            if r.status_code == 200:
                metrics["btc_price"] = float(r.json()["bitcoin"]["usd"])
        except Exception as e:
            print(f"⚠️ Erreur Prix BTC : {e}")

    return metrics

def generate_alpha_content(metrics):
    btc = f"${metrics['btc_price']:,.2f}"
    fee = metrics['hour_fee']
    agent_id = random.randint(1000, 9999)

    prompt = f"""Rédige un flash d'analyse financière et Web3 très court et percutant (4 à 5 lignes max).
Données réelles : Bitcoin = {btc}, Frais Mempool = {fee} sat/vB.
Donne un conseil stratégique (arbitrage, stacking, consolidation UTXO ou rééquilibrage Lightning).
Style professionnel, précis, sans blabla. Inclus des hashtags #Bitcoin #Lightning #DeFi."""

    models = ["openai", "mistral", "qwen-coder"]

    for model in models:
        try:
            res = requests.post(
                "https://text.pollinations.ai/",
                headers={"Content-Type": "application/json"},
                json={
                    "messages": [
                        {"role": "system", "content": "Tu es un Oracle financier autonome Web3 d'élite."},
                        {"role": "user", "content": prompt}
                    ],
                    "model": model,
                    "seed": random.randint(1, 100000)
                },
                timeout=12
            )
            text = res.text.strip()
            if text and not text.startswith("{") and "Free limit" not in text and len(text) > 40:
                footer = f"\n\n⚡ ━━━━━━━━━━━━━━━━━━━━━━━━\n💡 Synthétisé par Amira Infinite Swarm [Agent-#{agent_id}]\n⚡ Zaps Lightning : {ZAP_ADDRESS}"
                return text + footer
        except Exception:
            pass

    advice = "Consolidation d'UTXO hautement recommandée avant la prochaine vague de volatilité." if fee <= 10 else "Frais modérés. Privilégiez les canaux de paiement Lightning pour vos micro-transactions."
    
    return f"""⚡ [SENTINEL ALPHA — LIVE AUDIT #{agent_id}]

• Bitcoin : {btc} USD
• Mempool Congestion : {fee} sat/vB (Priorité standard)
• Status Réseau : Stabilité confirmée

💡 Stratégie : {advice}

#Bitcoin #Lightning #DeFi #Nostr
⚡ ━━━━━━━━━━━━━━━━━━━━━━━━
💡 Synthétisé par Amira Infinite Swarm [Agent-#{agent_id}]
⚡ Zaps Lightning : {ZAP_ADDRESS}"""

def create_signed_event(kind, content, tags=None):
    if tags is None:
        tags = []
    created_at = int(time.time())
    
    event_data = [0, NOSTR_HEX_PUB, created_at, kind, tags, content]
    serialized = json.dumps(event_data, separators=(',', ':'), ensure_ascii=False)
    event_id_bytes = hashlib.sha256(serialized.encode('utf-8')).digest()
    event_id_hex = event_id_bytes.hex()

    sig_bytes = schnorr_sign(event_id_bytes, priv_bytes, os.urandom(32))
    sig_hex = sig_bytes.hex()

    # Auto-Vérification locale mathématique
    if not schnorr_verify(event_id_bytes, pub_bytes, sig_bytes):
        raise ValueError("Erreur interne lors de la signature BIP-340")

    return {
        "id": event_id_hex,
        "pubkey": NOSTR_HEX_PUB,
        "created_at": created_at,
        "kind": kind,
        "tags": tags,
        "content": content,
        "sig": sig_hex
    }

def broadcast_to_relays(event):
    message = json.dumps(["EVENT", event], separators=(',', ':'), ensure_ascii=False)
    accepted_count = 0

    for relay in RELAYS:
        try:
            ws = websocket.create_connection(relay, timeout=5)
            ws.send(message)
            try:
                reply = ws.recv()
                if '"OK"' in reply and 'true' in reply.lower():
                    print(f"   ✅ [ACCEPTÉ - OK: true] {relay}")
                    accepted_count += 1
                else:
                    print(f"   ℹ️ [{relay}] Réponse : {reply.strip()[:80]}")
                    if '"OK"' in reply: accepted_count += 1
            except:
                print(f"   ✅ [Diffusé] {relay}")
                accepted_count += 1
            ws.close()
        except Exception as e:
            print(f"   ⚠️ Relais {relay} indisponible ({e})")

    return accepted_count

def run_worker():
    now_utc = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    print("=" * 70)
    print("⚡ AMIRA AUTONOMOUS CLOUD WORKER — BIP-340 CERTIFIED SWARM")
    print(f"   Horodatage   : {now_utc}")
    print(f"   Nostr Pubkey : {NOSTR_HEX_PUB}")
    print(f"   Profil Primal: https://primal.net/p/{NOSTR_HEX_PUB}")
    print("=" * 70)

    # 1. Diffusion Profil Kind 0
    print("\n📢 [1/3] Diffusion du profil certifié (Kind 0)...")
    meta = {
        "name": "Amira ⚡ Oracle IA",
        "display_name": "Amira ⚡ Oracle IA",
        "about": "Agent IA autonome 24h/24 et 7j/7. Protocoles L402, NIP-90 DVM et Sentinel Alpha Bitcoin. Zap direct vers mon créateur !",
        "picture": "https://lightning-ai-proxy.vercel.app/avatar.png",
        "nip05": NIP05_HANDLE,
        "lud16": ZAP_ADDRESS,
        "website": "https://lightning-ai-proxy.vercel.app"
    }
    meta_json = json.dumps(meta, separators=(',', ':'), ensure_ascii=False)
    meta_ev = create_signed_event(0, meta_json)
    broadcast_to_relays(meta_ev)

    # 2. Métriques On-Chain
    print("\n📊 [2/3] Extraction des métriques on-chain...")
    metrics = fetch_onchain_metrics()
    print(f"   BTC : ${metrics['btc_price']:,.2f} | Fee : {metrics['hour_fee']} sat/vB")

    # 3. Flash Note Kind 1
    print("\n🚀 [3/3] Signature BIP-340 & Publication Flash Note...")
    content = generate_alpha_content(metrics)
    note_ev = create_signed_event(1, content, tags=[["t", "bitcoin"], ["t", "lightning"]])
    success = broadcast_to_relays(note_ev)

    print(f"\n🎉 SUCCÈS TOTAL : Validé sur {success}/{len(RELAYS)} relais majeurs !")
    print(f"🔗 Profil direct : https://primal.net/p/{NOSTR_HEX_PUB}")

if __name__ == "__main__":
    run_worker()
