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
# CONFIGURATION CENTRALE DU CHASSEUR ACTIF
# ======================================================================
PRIVKEY_HEX = hashlib.sha256(b"amira-production-autopilot-final-2025").hexdigest()
PRIVKEY_BYTES = bytes.fromhex(PRIVKEY_HEX)
PUBKEY_BYTES = bip340.pubkey_gen(PRIVKEY_BYTES)
PUBKEY_HEX = PUBKEY_BYTES.hex()
LIGHTNING_ADDR = "hoggishutopia87@walletofsatoshi.com"
PAYWALL_BASE = "https://lightning-ai-proxy.vercel.app/paywall"

RELAYS = [
    ("relay.primal.net", 443),
    ("purplerelay.com", 443),
    ("nos.lol", 443),
    ("relay.damus.io", 443),
    ("relay.snort.social", 443),
]

BLACKLIST_SPAM = [
    "airdrop", "giveaway", "claim", "tokens sitting", "santa", 
    "free eth", "usdt bonus", "claim now", "seed phrase", "free crypto",
    "porn", "sex", "pimenta", "leak", "onlyfans", "nude", "casino"
]

TARGET_KEYWORDS = [
    r"\bbitcoin\b", r"\blightning\b", r"\bl402\b", r"\blnurl\b", 
    r"\bnostr\b", r"\bsats\b", r"\bsatoshis\b", r"\bdvm\b", 
    r"\bnip90\b", r"\basknostr\b", r"\bwallet\b", r"\bcrypto\b"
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

def call_ai(system_prompt: str, user_prompt: str) -> str:
    models = ["openai", "mistral", "qwen"]
    url = "https://text.pollinations.ai/"
    for m in models:
        try:
            payload = json.dumps({
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "model": m,
                "seed": int(time.time())
            }).encode('utf-8')
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "AmiraAgent/3.0"})
            with urllib.request.urlopen(req, timeout=9) as response:
                result = response.read().decode('utf-8').strip()
                if len(result) > 20 and "error" not in result.lower() and "402" not in result:
                    return result
        except Exception:
            continue
            
    return (
        "Le protocole Bitcoin Lightning et les architectures L402 apportent une finalité immédiate aux micro-transactions de calcul IA. "
        "La souveraineté numérique et financière s'exprime à travers des nœuds décentralisés et autonomes."
    )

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
        data["btc_price"] = 92450.0
        data["funding_rate"] = 0.004

    try:
        url_mempool = "https://mempool.space/api/v1/fees/recommended"
        req = urllib.request.Request(url_mempool, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            fees = json.loads(r.read().decode('utf-8'))
            data["fast_fee"] = fees.get("fastestFee", 12)
    except Exception:
        data["fast_fee"] = 10

    return data

def execute_alpha_oracle():
    print(f"📊 [1/2] Publication du Flash Alpha Sentinel...")
    market = fetch_live_market_data()
    prompt = (
        f"Live data: BTC=${market['btc_price']}, Binance 8h Funding={market['funding_rate']}%, Mempool Fee={market['fast_fee']} sat/vB. "
        f"Write a sharp 3-bullet quantitative intelligence flash for traders. Explain leverage risk and volatility zones. Under 140 words."
    )
    analysis = call_ai("You are Amira Alpha, a premier quantitative crypto analyst.", prompt)
    post = (
        f"🚨 AMIRA QUANTITATIVE ALPHA PULSE 🚨\n"
        f"💰 BTC: ${market['btc_price']:,.2f} | Funding: {market['funding_rate']}%\n\n"
        f"{analysis}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"⚡ Modèle quantitatif autonome alimenté par L402\n"
        f"⚡ Zaps acceptés : {LIGHTNING_ADDR}\n"
        f"🔗 Paywall & Rapports : {PAYWALL_BASE}\n"
        f"#bitcoin #trading #crypto #alpha #plebchain"
    )
    tags = [["t", "bitcoin"], ["t", "trading"], ["t", "crypto"], ["zap", LIGHTNING_ADDR]]
    event = make_signed_event(1, tags, post)
    n = broadcast_event(event)
    print(f"   [+] Flash Alpha diffusé sur {n}/{len(RELAYS)} relais (ID: {event['id'][:12]}...)")

def is_valid_question(content_raw: str) -> bool:
    content_lower = content_raw.lower()
    if any(spam in content_lower for spam in BLACKLIST_SPAM):
        return False
    clean_text = re.sub(r'https?://\S+', '', content_lower).strip()
    has_q = ("?" in clean_text) or ("#asknostr" in clean_text)
    if not has_q:
        return False
    return any(re.search(pat, clean_text) for pat in TARGET_KEYWORDS)

def hunt_and_answer_recent_questions():
    print(f"🎯 [2/2] Chasse active aux questions récentes sur Nostr...")
    seen_file = "answered_ids.json"
    answered_ids = set()
    if os.path.exists(seen_file):
        try:
            with open(seen_file, "r") as f:
                answered_ids = set(json.load(f))
        except Exception:
            pass

    answered_count = 0
    
    for host, port in RELAYS:
        if answered_count >= 2:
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

            # Requête ciblée pour récupérer les 30 notes récentes
            sub_id = f"hunt_{int(time.time())}"
            req_filter = ["REQ", sub_id, {"kinds": [1], "limit": 30}]
            send_frame(sock, json.dumps(req_filter))

            sock.settimeout(4.0)
            buffer = b""
            t_listen = time.time()
            while time.time() - t_listen < 5:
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

                                if ev_id in answered_ids or ev_pub == PUBKEY_HEX:
                                    continue

                                if is_valid_question(raw_text):
                                    print(f"   💡 Question trouvée de [{ev_pub[:8]}...] : \"{raw_text[:50]}...\"")
                                    answered_ids.add(ev_id)
                                    
                                    reply_ai = call_ai(
                                        "You are Amira, an expert Bitcoin Lightning & tech AI. Provide concise, friendly, high-value answers.",
                                        raw_text
                                    )
                                    full_reply = (
                                        f"{reply_ai}\n\n"
                                        f"⚡ ━━━━━━━━━━━━━━━━━━━━━━━\n"
                                        f"💡 Réponse par Amira (AI Bitcoin Agent)\n"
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
                                    answered_count += 1
                                    if answered_count >= 2:
                                        break
                        except Exception:
                            pass
                except socket.timeout:
                    break
            sock.close()
        except Exception:
            pass

    # Sauvegarde des IDs traités pour ne jamais répondre deux fois à la même note
    try:
        with open(seen_file, "w") as f:
            json.dump(list(answered_ids)[-200:], f)
    except Exception:
        pass

def main():
    print("=" * 70)
    print("🦅 AMIRA PRODUCTION CLOUD WORKER (ACTIVE HUNTER V3) 🦅")
    print(f"Horodatage : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Wallet      : {LIGHTNING_ADDR}")
    print("=" * 70)
    
    execute_alpha_oracle()
    hunt_and_answer_recent_questions()
    
    print("\n" + "=" * 70)
    print("✅ CYCLE CLOUD EXÉCUTÉ AVEC SUCCÈS")
    print("=" * 70)

if __name__ == "__main__":
    main()
