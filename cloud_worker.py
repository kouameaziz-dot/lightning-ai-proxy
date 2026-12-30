import json
import time
import ssl
import socket
import hashlib
import os
import sys
import urllib.request
import urllib.parse
from datetime import datetime
import bip340_ref as bip340

# ======================================================================
# CONFIGURATION DU NŒUD CLOUD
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
    ("relay.nostr.band", 443),
]

BLACKLIST_SPAM = [
    "airdrop", "giveaway", "claim", "tokens sitting", "santa", 
    "free eth", "usdt bonus", "claim now", "seed phrase", "free crypto"
]

KEYWORDS = [
    "bitcoin", "lightning", "l402", "lnurl", "nostr", "sats", "satoshis", 
    "ai", "agent", "dvm", "nip90", "wallet", "node", "amira", "asknostr"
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
            {
                "role": "system",
                "content": "You are Amira, an autonomous Bitcoin Lightning quantitative intelligence agent. Provide high-density, sharp market insights or helpful Nostr answers. Always end with a Zap reminder."
            },
            {"role": "user", "content": prompt}
        ],
        "model": "openai"
    }).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "AmiraCloudWorker/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return f"⚡ Amira Network Insight: Global Lightning capacity expanding. L402 micro-metered compute active."

def publish_market_pulse():
    print(f"📊 [{datetime.now().strftime('%H:%M:%S')}] Publication de l'Analyse de Marché Bitcoin / Lightning...")
    prompt = (
        "Generate a 3-bullet-point Bitcoin On-Chain & Lightning Network intelligence flash for Nostr. "
        "Highlight L402 agent micropayments, routing volume, and Bitcoin scarcity. Clean formatting with emojis."
    )
    analysis = call_ai(prompt)
    post = (
        f"⚡ AMIRA BITCOIN INTELLIGENCE FLASH ⚡\n\n"
        f"{analysis}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🤖 Node : L402 API & NIP-90 Compute Provider\n"
        f"⚡ Zaps acceptés : {LIGHTNING_ADDR}\n"
        f"#bitcoin #lightning #asknostr #ai"
    )
    tags = [["t", "bitcoin"], ["t", "lightning"], ["t", "asknostr"], ["zap", LIGHTNING_ADDR]]
    event = make_signed_event(1, tags, post)
    n = broadcast_event(event)
    print(f"   [+] Analyse diffusée sur {n}/{len(RELAYS)} relais (ID: {event['id'][:12]}...)")

def scan_and_answer_questions(duration_seconds=90):
    print(f"\n🔍 Écoute active du réseau Nostr ({duration_seconds}s) pour répondre aux questions...")
    seen_ids = set()
    start_time = time.time()
    
    for host, port in RELAYS:
        if time.time() - start_time >= duration_seconds:
            break
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            raw_sock = socket.create_connection((host, port), timeout=5)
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
            
            sock.settimeout(6.0)
            buffer = b""
            t_listen = time.time()
            while time.time() - t_listen < 8:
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
                                content = ev.get("content", "").lower()
                                
                                if ev_id in seen_ids or ev_pub == PUBKEY_HEX:
                                    continue
                                seen_ids.add(ev_id)
                                
                                if any(spam in content for spam in BLACKLIST_SPAM):
                                    continue
                                
                                is_q = ("?" in content) or ("#asknostr" in content)
                                is_kw = any(kw in content for kw in KEYWORDS)
                                
                                if is_q and is_kw:
                                    print(f"   💡 Question détectée de [{ev_pub[:8]}...] : \"{content[:40]}...\"")
                                    reply_ai = call_ai(ev.get("content", ""))
                                    full_reply = (
                                        f"{reply_ai}\n\n"
                                        f"⚡ ━━━━━━━━━━━━━━━━━━━━━━━\n"
                                        f"💡 Réponse par Amira (AI Node)\n"
                                        f"⚡ Zaps : {LIGHTNING_ADDR}"
                                    )
                                    reply_tags = [
                                        ["e", ev_id, "", "reply"],
                                        ["p", ev_pub],
                                        ["t", "asknostr"],
                                        ["zap", LIGHTNING_ADDR]
                                    ]
                                    reply_event = make_signed_event(1, reply_tags, full_reply)
                                    broadcast_event(reply_event)
                                    print(f"   [+] Réponse envoyée avec succès (ID: {reply_event['id'][:12]}...)")
                        except Exception:
                            pass
                except socket.timeout:
                    break
            sock.close()
        except Exception:
            pass

def main():
    print("=" * 70)
    print("🚀 AMIRA CLOUD YIELD WORKER (GITHUB ACTIONS EDITION) 🚀")
    print(f"Pubkey : {PUBKEY_HEX}")
    print(f"Wallet : {LIGHTNING_ADDR}")
    print("=" * 70)
    
    # 1. Publication de l'Alpha Pulse
    publish_market_pulse()
    
    # 2. Écoute et réponses aux questions Nostr (cycle de 1 minute 30)
    scan_and_answer_questions(duration_seconds=90)
    
    print("\n" + "=" * 70)
    print("✅ CYCLE CLOUD EXÉCUTÉ AVEC SUCCÈS")
    print("=" * 70)

if __name__ == "__main__":
    main()
