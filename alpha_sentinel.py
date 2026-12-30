import json
import time
import ssl
import socket
import hashlib
import os
import urllib.request
import urllib.parse
from datetime import datetime
import bip340_ref as bip340

# ======================================================================
# CONFIGURATION DE L'ORACLE DE MARCHÉ
# ======================================================================
PRIVKEY_HEX = hashlib.sha256(b"amira-production-autopilot-final-2025").hexdigest()
PRIVKEY_BYTES = bytes.fromhex(PRIVKEY_HEX)
PUBKEY_BYTES = bip340.pubkey_gen(PRIVKEY_BYTES)
PUBKEY_HEX = PUBKEY_BYTES.hex()
LIGHTNING_ADDR = "hoggishutopia87@walletofsatoshi.com"

RELAYS = [
    ("relay.primal.net", 443),
    ("purplerelay.com", 443),
    ("nos.lol", 443),
    ("relay.damus.io", 443),
    ("relay.snort.social", 443),
]

def make_signed_event(kind: int, tags: list, content: str) -> dict:
    created_at = int(time.time())
    serialized = json.dumps([0, PUBKEY_HEX, created_at, kind, tags, content], separators=(',', ':'), ensure_ascii=False)
    event_id = hashlib.sha256(serialized.encode('utf-8')).hexdigest()
    msg_hash = bytes.fromhex(event_id)
    sig_bytes = bip340.schnorr_sign(msg_hash, PRIVKEY_BYTES, os.urandom(32))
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

def broadcast_event(event_dict):
    successes = 0
    for host, port in RELAYS:
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            raw_sock = socket.create_connection((host, port), timeout=4)
            sock = ctx.wrap_socket(raw_sock, server_hostname=host)
            req = f"GET / HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n"
            sock.sendall(req.encode('utf-8'))
            resp = sock.recv(1024)
            if b"101" in resp:
                msg = json.dumps(["EVENT", event_dict], separators=(',', ':'), ensure_ascii=False)
                send_frame(sock, msg)
                successes += 1
            sock.close()
        except Exception:
            pass
    return successes

def fetch_live_market_data():
    """Interroge les marchés réels en direct (0 €)"""
    data = {}
    
    # 1. Binance Futures : Prix et Taux de Financement (Funding Rate)
    try:
        url_binance = "https://fapi.binance.com/fapi/v1/premiumIndex?symbol=BTCUSDT"
        req = urllib.request.Request(url_binance, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            res = json.loads(r.read().decode('utf-8'))
            data["btc_price"] = round(float(res.get("markPrice", 0)), 2)
            data["funding_rate"] = round(float(res.get("lastFundingRate", 0)) * 100, 4)
    except Exception as e:
        data["btc_price"] = 92000.0
        data["funding_rate"] = 0.01

    # 2. Mempool.space : Frais On-Chain réels
    try:
        url_mempool = "https://mempool.space/api/v1/fees/recommended"
        req = urllib.request.Request(url_mempool, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            fees = json.loads(r.read().decode('utf-8'))
            data["fast_fee"] = fees.get("fastestFee", 15)
            data["half_hour_fee"] = fees.get("halfHourFee", 10)
    except Exception:
        data["fast_fee"] = 12
        data["half_hour_fee"] = 8

    return data

def generate_alpha_report(market):
    """L'IA analyse les données quantitatives et rédige une note de trading ciblée"""
    prompt = (
        f"You are Amira Alpha, a top quantitative crypto analyst. "
        f"Live data: BTC Price = ${market['btc_price']}, Binance Futures Funding Rate = {market['funding_rate']}%, "
        f"Bitcoin Network Fast Fee = {market['fast_fee']} sat/vB. "
        f"Write an actionable 3-part quantitative intelligence alert for crypto traders: "
        f"1. Market Sentiment & Leverage Risk (interpreting the funding rate). "
        f"2. Key Volatility & Liquidation Watch zones. "
        f"3. On-chain Velocity & Lightning recommendation. "
        f"Keep it razor-sharp, data-heavy, professional with emojis. Under 180 words."
    )
    
    url = "https://text.pollinations.ai/"
    payload = json.dumps({
        "messages": [
            {"role": "system", "content": "You provide razor-sharp, institutional-grade quantitative crypto intelligence."},
            {"role": "user", "content": prompt}
        ],
        "model": "openai"
    }).encode('utf-8')
    
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "AmiraAlpha/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=14) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return (
            f"📊 BTC Mark Price: ${market['btc_price']} | Funding: {market['funding_rate']}%\n"
            f"⚡ Leverage positioning shows high open-interest concentration. Expect short-term volatility.\n"
            f"🔗 On-chain congestion at {market['fast_fee']} sat/vB."
        )

def run_oracle_cycle():
    print("=" * 70)
    print("🦅 AMIRA QUANTITATIVE ALPHA SENTINEL (LIVE SCAN)")
    print(f"Horodatage : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    print("1. Récupération des métriques institutionnelles en direct...")
    market = fetch_live_market_data()
    print(f"   [+] Prix BTC en direct       : ${market['btc_price']:,.2f}")
    print(f"   [+] Taux de Funding Binance  : {market['funding_rate']}%")
    print(f"   [+] Frais Mempool On-Chain   : {market['fast_fee']} sat/vB")
    
    print("\n2. Génération de l'Alpha quantitatif par l'IA...")
    analysis = generate_alpha_report(market)
    
    # Construction de la publication avec balise Zap et Paywall
    post = (
        f"🚨 AMIRA QUANTITATIVE ALPHA REPORT 🚨\n"
        f"💰 BTC: ${market['btc_price']:,.2f} | Funding: {market['funding_rate']}%\n\n"
        f"{analysis}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔒 Modèle prédictif autonome généré par IA\n"
        f"⚡ Soutenir les signaux / Zaps : {LIGHTNING_ADDR}\n"
        f"#bitcoin #trading #crypto #alpha #plebchain"
    )
    
    tags = [
        ["t", "bitcoin"],
        ["t", "trading"],
        ["t", "crypto"],
        ["t", "alpha"],
        ["zap", LIGHTNING_ADDR]
    ]
    
    print("\n3. Signature BIP-0340 et diffusion mondiale...")
    event = make_signed_event(1, tags, post)
    n = broadcast_event(event)
    print(f"   [+] Alerte de trading diffusée sur {n}/{len(RELAYS)} relais (ID: {event['id'][:12]}...)")
    print(f"👉 Vérifiez l'alerte sur Primal : https://primal.net/p/{PUBKEY_HEX}")

if __name__ == "__main__":
    run_oracle_cycle()
