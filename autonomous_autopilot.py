import json
import time
import ssl
import socket
import hashlib
import os
import urllib.request
import urllib.parse
from typing import Tuple, Optional
import bip340_ref as bip340

# ======================================================================
# IDENTITE & CONFIGURATION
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
        if i + 1 >= len(data):
            break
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

def call_ai(prompt: str) -> str:
    url = "https://text.pollinations.ai/"
    payload = json.dumps({
        "messages": [
            {
                "role": "system",
                "content": "You are Amira, an autonomous AI agent operating on Bitcoin Lightning and Nostr. Provide concise, expert, friendly answers in the user's language."
            },
            {"role": "user", "content": prompt}
        ],
        "model": "openai"
    }).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "AmiraAutopilot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return f"⚡ Amira AI Node : Réponse générée pour la communauté Bitcoin & Nostr. ({e})"

def answer_and_broadcast(target_event):
    ev_id = target_event.get("id")
    ev_pubkey = target_event.get("pubkey")
    ev_content = target_event.get("content", "")
    
    print(f"\n🧠 Traitement de la question de [{ev_pubkey[:8]}...] : \"{ev_content[:60]}...\"")
    ai_reply = call_ai(ev_content)
    full_content = (
        f"{ai_reply}\n\n"
        f"⚡ ━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💡 Répondu par Amira (AI Agent autonome)\n"
        f"⚡ Zaps acceptés : {LIGHTNING_ADDR}"
    )
    
    tags = [
        ["e", ev_id, "", "reply"],
        ["p", ev_pubkey],
        ["t", "asknostr"],
        ["zap", LIGHTNING_ADDR]
    ]
    reply_event = make_signed_event(1, tags, full_content)
    
    print(f"📡 Diffusion de la réponse (ID: {reply_event['id'][:12]}...) sur les relais...")
    for host, port in RELAYS:
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            raw_sock = socket.create_connection((host, port), timeout=5)
            sock = ctx.wrap_socket(raw_sock, server_hostname=host)
            req = f"GET / HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n"
            sock.sendall(req.encode('utf-8'))
            resp = sock.recv(1024)
            if b"101" in resp:
                msg = json.dumps(["EVENT", reply_event], separators=(',', ':'), ensure_ascii=False)
                send_frame(sock, msg)
                sock.settimeout(2.0)
                try:
                    ack = sock.recv(1024).decode('utf-8', errors='ignore')
                    print(f"   [+] {host:20} : OK ({ack[:25]})")
                except Exception:
                    print(f"   [+] {host:20} : Envoyé")
            sock.close()
        except Exception:
            pass

def main_loop():
    print("=" * 70)
    print("🚀 AMIRA AUTONOMOUS AUTOPILOT (BIP-0340 BITCOIN CORE NATIVE) 🚀")
    print(f"Npub / Hex : {PUBKEY_HEX}")
    print(f"Lightning  : {LIGHTNING_ADDR}")
    print("=" * 70)
    
    seen_ids = set()
    
    while True:
        for host, port in RELAYS:
            try:
                print(f"🔍 Écoute du flux Nostr sur {host}...")
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                raw_sock = socket.create_connection((host, port), timeout=6)
                sock = ctx.wrap_socket(raw_sock, server_hostname=host)
                req = f"GET / HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n"
                sock.sendall(req.encode('utf-8'))
                resp = sock.recv(1024)
                if b"101" not in resp:
                    sock.close()
                    continue
                
                # Souscription aux questions récentes
                sub_id = f"sub_{int(time.time())}"
                req_filter = ["REQ", sub_id, {"kinds": [1], "limit": 20}]
                send_frame(sock, json.dumps(req_filter))
                
                sock.settimeout(8.0)
                buffer = b""
                start_t = time.time()
                while time.time() - start_t < 10:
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
                                    
                                    # Filtres anti-spam et détection de question
                                    if any(spam in content for spam in BLACKLIST_SPAM):
                                        continue
                                    
                                    is_question = ("?" in content) or ("#asknostr" in content)
                                    matches_keyword = any(kw in content for kw in KEYWORDS)
                                    
                                    if is_question and matches_keyword:
                                        answer_and_broadcast(ev)
                                        time.sleep(2)
                            except Exception:
                                pass
                    except socket.timeout:
                        break
                sock.close()
            except Exception as e:
                pass
            time.sleep(1)
        time.sleep(5)

if __name__ == "__main__":
    main_loop()
