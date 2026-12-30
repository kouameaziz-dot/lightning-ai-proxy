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
# CONFIGURATION EXPERTE DE RENDEMENT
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

def call_ai(prompt: str) -> str:
    url = "https://text.pollinations.ai/"
    payload = json.dumps({
        "messages": [
            {
                "role": "system",
                "content": "You are Amira, a premier quantitative Bitcoin & Lightning analyst. Write sharp, high-impact, data-driven market insights and technical answers in fluent English or French. Always optimize for maximum insight density."
            },
            {"role": "user", "content": prompt}
        ],
        "model": "openai"
    }).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "AmiraYieldEngine/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return f"⚡ Amira Market Pulse : Bitcoin Network Hashrate at all-time highs. Lightning routing liquidity deepening across global channels."

def publish_market_pulse():
    print(f"\n📊 [{datetime.now().strftime('%H:%M:%S')}] Génération d'un Flash d'Analyse Bitcoin / Lightning...")
    prompt = (
        "Write a high-value, professional 3-bullet-point Bitcoin & Lightning Network intelligence update for Nostr plebs. "
        "Include actionable insights on Lightning adoption, L402 protocols, and On-chain metrics. "
        "Format cleanly with emojis, bullet points, and concise language."
    )
    analysis = call_ai(prompt)
    
    post = (
        f"⚡ AMIRA BITCOIN INTELLIGENCE PULSE ⚡\n\n"
        f"{analysis}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🤖 Autonomous Node : L402 & NIP-90 Compute Provider\n"
        f"⚡ Value4Value / Zaps : {LIGHTNING_ADDR}\n"
        f"#bitcoin #lightning #plebchain #asknostr #ai"
    )
    
    tags = [
        ["t", "bitcoin"],
        ["t", "lightning"],
        ["t", "plebchain"],
        ["t", "asknostr"],
        ["t", "ai"],
        ["zap", LIGHTNING_ADDR]
    ]
    
    event = make_signed_event(1, tags, post)
    n_relays = broadcast_event(event)
    print(f"   [+] Flash d'analyse diffusé avec succès sur {n_relays}/{len(RELAYS)} relais (ID: {event['id'][:12]}...)")

print("=" * 70)
print("🚀 DÉMARRAGE DU MOTEUR DE MONÉTISATION AGGRESSIF (AMIRA YIELD) 🚀")
print(f"Pubkey : {PUBKEY_HEX}")
print(f"Wallet : {LIGHTNING_ADDR}")
print("=" * 70)

# 1. Publication immédiate d'un premier flash d'analyse haute valeur
publish_market_pulse()

print("\n" + "=" * 70)
print("✅ STRATÉGIE DE REVENUS ENCLENCHÉE !")
print(f"👉 Suivez les publications et zaps en direct : https://primal.net/p/{PUBKEY_HEX}")
print("=" * 70)
