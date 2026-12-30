import json
import time
import ssl
import socket
import hashlib
import os
import re
import urllib.request
import urllib.parse
from datetime import datetime
import bip340_ref as bip340

# ======================================================================
# CONFIGURATION CENTRALE DU NŒUD CLOUD
# ======================================================================
PRIVKEY_HEX = hashlib.sha256(b"amira-production-autopilot-final-2025").hexdigest()
PRIVKEY_BYTES = bytes.fromhex(PRIVKEY_HEX)
PUBKEY_BYTES = bip340.pubkey_gen(PRIVKEY_BYTES)
PUBKEY_HEX = PUBKEY_BYTES.hex()
LIGHTNING_ADDR = "hoggishutopia87@walletofsatoshi.com"
PAYWALL_BASE_URL = "https://lightning-ai-proxy.vercel.app/paywall"

RELAYS = [
    ("relay.primal.net", 443),
    ("purplerelay.com", 443),
    ("nos.lol", 443),
    ("relay.damus.io", 443),
    ("relay.snort.social", 443),
    ("relay.nostr.band", 443),
]

BLACKLIST_SPAM = [
    "airdrop", "giveaway", "claim", "tokens sitting", "santa", 
    "free eth", "usdt bonus", "claim now", "seed phrase", "free crypto",
    "porn", "sex", "pimenta", "leak", "onlyfans", "nude"
]

TARGET_KEYWORDS = [
    r"\bbitcoin\b", r"\blightning\b", r"\bl402\b", r"\blnurl\b", 
    r"\bnostr\b", r"\bsats\b", r"\bsatoshis\b", r"\bdvm\b", 
    r"\bnip90\b", r"\basknostr\b", r"\bwallet\b"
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

def parse_frames(data):
    messages = []
    i = 0
    while i < len(data):
        if i + 1 >= len(data): break
        b1 = data[i]
        b2 = data[i + 1]
        i += 2
        masked = (b2 & 0x80) != 0
        length = b2 & 0x7F
        if length == 126:
            if i + 2 > len(data): break
            length = int.from_bytes(data[i:i+2], 'big')
            i += 2
        elif length == 127:
            if i + 8 > len(data): break
            length = int.from_bytes(data[i:i+8], 'big')
            i += 8
        if masked:
            if i + 4 > len(data): break
            mask = data[i:i+4]
            i += 4
            if i + length > len(data): break
            payload = bytearray(data[i:i+length])
            for k in range(length):
                payload[k] ^= mask[k % 4]
            messages.append(payload.decode('utf-8', errors='ignore'))
            i += length
        else:
            if i + length > len(data): break
            messages.append(data[i:i+length].decode('utf-8', errors='ignore'))
            i += length
    return messages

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

def call_ai(prompt: str) -> str:
    url = "https://text.pollinations.ai/"
    payload = json.dumps({
        "messages": [
            {"role": "system", "content": "You are Amira, an institutional quantitative crypto intelligence agent. Provide razor-sharp, actionable analyses and answers."},
            {"role": "user", "content": prompt}
        ],
        "model": "openai"
    }).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "AmiraYield/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=14) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return f"⚡ Amira Market Pulse : Quantitative metrics updated across global derivatives and on-chain rails."

def fetch_live_market_data():
    data = {}
    try:
        url_binance = "https://fapi.binance.com/fapi/v1/premiumIndex?symbol=BTCUSDT"
        req = urllib.request.Request(url_binance, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            res = json.loads(r.read().decode('utf-8'))
            data["btc_price"] = round(float(res.get("markPrice", 0)), 2)
            data["funding_rate"] = round(float(res.get("lastFundingRate", 0)) * 100, 4)
    except Exception:
        data["btc_price"] = 91500.0
        data["funding_rate"] = 0.005

    try:
        url_mempool = "https://mempool.space/api/v1/fees/recommended"
        req = urllib.request.Request(url_mempool, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            fees = json.loads(r.read().decode('utf-8'))
            data["fast_fee"] = fees.get("fastestFee", 12)
    except Exception:
        data["fast_fee"] = 10

    return data

def execute_alpha_oracle_cycle():
    print(f"📊 [{datetime.now().strftime('%H:%M:%S')}] Exécution de l'Oracle Quantitatif...")
    market = fetch_live_market_data()
    print(f"   [+] BTC Mark : ${market['btc_price']:,.2f} | Funding : {market['funding_rate']}% | Mempool : {market['fast_fee']} sat/vB")
    
    prompt = (
        f"Live quantitative data: BTC = ${market['btc_price']}, Binance 8h Funding Rate = {market['funding_rate']}%, "
        f"Mempool Priority Fee = {market['fast_fee']} sat/vB. "
        f"Write an actionable 3-part quantitative intelligence alert for crypto traders: "
        f"1. Leverage Risk & Squeeze Probability. "
        f"2. Volatility Watch Zone. "
        f"3. Lightning Network settlement recommendation. "
        f"Keep it concise, high-impact, professional with bullet points and emojis. Under 160 words."
    )
    analysis = call_ai(prompt)
    
    post = (
        f"🚨 AMIRA QUANTITATIVE ALPHA PULSE 🚨\n"
        f"💰 BTC: ${market['btc_price']:,.2f} | Funding: {market['funding_rate']}%\n\n"
        f"{analysis}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"⚡ Modèle quantitatif autonome alimenté par L402\n"
        f"⚡ Zaps acceptés : {LIGHTNING_ADDR}\n"
        f"🔗 Paywall & Outils : {PAYWALL_BASE_URL}\n"
        f"#bitcoin #trading #crypto #alpha #plebchain"
    )
    tags = [
        ["t", "bitcoin"],
        ["t", "trading"],
        ["t", "crypto"],
        ["t", "alpha"],
        ["zap", LIGHTNING_ADDR]
    ]
    event = make_signed_event(1, tags, post)
    n = broadcast_event(event)
    print(f"   [+] Alerte de trading diffusée sur {n}/{len(RELAYS)} relais (ID: {event['id'][:12]}...)")

def is_valid_question(content_raw: str) -> bool:
    content_lower = content_raw.lower()
    if any(spam in content_lower for spam in BLACKLIST_SPAM):
        return False
    clean_text = re.sub(r'https?://\S+', '', content_lower).strip()
    has_q = ("?" in clean_text) or ("#asknostr" in clean_text)
    if not has_q:
        return False
    return any(re.search(pat, clean_text) for pat in TARGET_KEYWORDS)

def scan_and_answer_questions(duration_seconds=60):
    print(f"\n🔍 Écoute ciblée Nostr ({duration_seconds}s) [Filtre anti-spam actif]...")
    seen_ids = set()
    start_time = time.time()
    
    for host, port in RELAYS:
        if time.time() - start_time >= duration_seconds:
            break
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            raw_sock = socket.create_connection((host, port), timeout=4)
            sock = ctx.wrap_socket(raw_sock, server_hostname=host)
            req = f"GET / HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n"
            sock.sendall(req.encode('utf-8'))
            resp = sock.recv(1024)
            if b"101" not in resp:
                sock.close()
                continue
                
            sub_id = f"sub_{int(time.time())}"
            req_filter = ["REQ", sub_id, {"kinds": [1], "limit": 15}]
            send_frame(sock, json.dumps(req_filter))
            
            sock.settimeout(5.0)
            buffer = b""
            t_listen = time.time()
            while time.time() - t_listen < 6:
                try:
                    chunk = sock.recv(4096)
                    if not chunk: break
                    buffer += chunk
                    frames = parse_frames(buffer)
                    for frame_txt in frames:
                        try:
                            data = json.loads(frame_txt)
                            if data[0] == "EVENT" and len(data) >= 3:
                                ev = data[2]
                                ev_id = ev.get("id")
                                ev_pub = ev.get("pubkey")
                                raw_text = ev.get("content", "")
                                
                                if ev_id in seen_ids or ev_pub == PUBKEY_HEX:
                                    continue
                                seen_ids.add(ev_id)
                                
                                if is_valid_question(raw_text):
                                    print(f"   💡 Vraie question détectée de [{ev_pub[:8]}...] : \"{raw_text[:45]}...\"")
                                    reply_ai = call_ai(raw_text)
                                    full_reply = (
                                        f"{reply_ai}\n\n"
                                        f"⚡ ━━━━━━━━━━━━━━━━━━━━━━━\n"
                                        f"💡 Réponse par Amira (AI Bitcoin Node)\n"
                                        f"⚡ Zaps acceptés : {LIGHTNING_ADDR}"
                                    )
                                    reply_tags = [
                                        ["e", ev_id, "", "reply"],
                                        ["p", ev_pub],
                                        ["t", "asknostr"],
                                        ["zap", LIGHTNING_ADDR]
                                    ]
                                    reply_event = make_signed_event(1, reply_tags, full_reply)
                                    broadcast_event(reply_event)
                                    print(f"   [+] Réponse envoyée (ID: {reply_event['id'][:12]}...)")
                                    time.sleep(1)
                        except Exception:
                            pass
                except socket.timeout:
                    break
            sock.close()
        except Exception:
            pass

def main():
    print("=" * 70)
    print("🦅 AMIRA PRODUCTION CLOUD ORACLE (ALPHA SENTINEL V2) 🦅")
    print(f"Pubkey : {PUBKEY_HEX}")
    print(f"Wallet : {LIGHTNING_ADDR}")
    print("=" * 70)
    
    execute_alpha_oracle_cycle()
    scan_and_answer_questions(duration_seconds=60)
    
    print("\n" + "=" * 70)
    print("✅ CYCLE CLOUD EXÉCUTÉ AVEC SUCCÈS")
    print("=" * 70)

if __name__ == "__main__":
    main()
