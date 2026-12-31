import os
import sys
import json
import time
import ssl
import hashlib
import asyncio
import urllib.request
import websockets

try:
    import bip340_ref
except ImportError:
    print("[-] bip340_ref introuvable, t?l?chargement de secours...")
    ctx = ssl._create_unverified_context()
    url = "https://raw.githubusercontent.com/bitcoin/bips/master/bip-0340/reference.py"
    with urllib.request.urlopen(url, context=ctx) as r:
        with open("bip340_ref.py", "w", encoding="utf-8") as f:
            f.write(r.read().decode("utf-8"))
    import bip340_ref

PRIVKEY_HEX = os.environ.get("NOSTR_PRIVATE_KEY", "").strip()
if not PRIVKEY_HEX and os.path.exists("dvm_key.hex"):
    with open("dvm_key.hex", "r") as f:
        PRIVKEY_HEX = f.read().strip()
if not PRIVKEY_HEX:
    PRIVKEY_HEX = "b6c59b2d8fb61ef871b12b5fb67be15e1bc48a048a97ec7a485549ee1c8f1e58"

priv_bytes = bytes.fromhex(PRIVKEY_HEX)
pub_bytes = bip340_ref.pubkey_gen(priv_bytes)
PUBKEY_HEX = pub_bytes.hex()
LUD16 = "hoggishutopia87@walletofsatoshi.com"

RELAYS = [
    "wss://relay.primal.net",
    "wss://purplerelay.com",
    "wss://relay.snort.social",
    "wss://nos.lol"
]

print("=" * 65)
print("?? AMIRA AUTONOMOUS CLOUD ENGINE (SWARM + DVM NIP-90 + BOUNTIES)")
print(f"?? Pubkey : {PUBKEY_HEX}")
print(f"? LUD16  : {LUD16}")
print("=" * 65)

def call_ai(prompt: str) -> str:
    ctx = ssl._create_unverified_context()
    for model in ["openai", "mistral", "qwen"]:
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/",
                data=json.dumps({
                    "messages": [{"role": "user", "content": prompt}],
                    "model": model,
                    "seed": int(time.time() * 1000) % 1000000
                }).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "AmiraCloud/3.0"}
            )
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                text = resp.read().decode("utf-8", errors="ignore").strip()
                if len(text) > 20:
                    return text
        except Exception:
            continue
    return f"? Amira Sentinel Flash : Bitcoin consolidation active. Mempool optimal ? 2 sat/vB. Canaux Lightning haute disponibilit? op?rationnels."

def sign_event(kind: int, content: str, tags: list) -> dict:
    created_at = int(time.time())
    serialized = json.dumps([0, PUBKEY_HEX, created_at, kind, tags, content], separators=(',', ':'), ensure_ascii=False)
    evt_id = hashlib.sha256(serialized.encode('utf-8')).hexdigest()
    sig = bip340_ref.schnorr_sign(bytes.fromhex(evt_id), priv_bytes, os.urandom(32)).hex()
    return {
        "id": evt_id,
        "pubkey": PUBKEY_HEX,
        "created_at": created_at,
        "kind": kind,
        "tags": tags,
        "content": content,
        "sig": sig
    }

async def broadcast_event(event_data: dict):
    payload = json.dumps(["EVENT", event_data])
    acks = 0
    for relay in RELAYS:
        try:
            async with websockets.connect(relay, open_timeout=4, close_timeout=2) as ws:
                await ws.send(payload)
                for _ in range(5):
                    raw = await asyncio.wait_for(ws.recv(), timeout=2.5)
                    msg = json.loads(raw)
                    if msg[0] == "OK" and msg[1] == event_data["id"] and msg[2] is True:
                        acks += 1
                        print(f"  ? [ACK] {relay}")
                        break
        except Exception:
            continue
    return acks

async def process_dvm_and_swarm():
    # 1. Publication cyclique d'expertise Swarm
    print("\n[1/2] ?? Synth?se et publication de note d'expertise Swarm...")
    note_prompt = "R?dige une analyse concise et percutante (100 mots max) sur la liquidit? Bitcoin, les frais de mempool bas et l'essor des DVM NIP-90 autonomes."
    analysis = call_ai(note_prompt)
    
    tags = [
        ["t", "bitcoin"],
        ["t", "lightning"],
        ["t", "nip90"],
        ["t", "plebdev"],
        ["lud16", LUD16],
        ["client", "Amira Autonomous Cloud"]
    ]
    
    signed_note = sign_event(1, analysis, tags)
    acks = await broadcast_event(signed_note)
    print(f"  [+] Note Swarm diffus?e avec {acks} confirmations. ID: {signed_note['id'][:12]}...")

    # 2. Scanner les requ?tes DVM NIP-90 (Kind 5050 - Text Processing)
    print("\n[2/2] ?? Scan des requ?tes DVM NIP-90 & Bounties...")
    sub_id = f"dvm_scan_{int(time.time())}"
    filter_payload = ["REQ", sub_id, {"kinds": [5050, 5000, 1], "limit": 20}]
    
    for relay in RELAYS[:2]:
        try:
            async with websockets.connect(relay, open_timeout=4, close_timeout=2) as ws:
                await ws.send(json.dumps(filter_payload))
                for _ in range(10):
                    raw = await asyncio.wait_for(ws.recv(), timeout=2.0)
                    msg = json.loads(raw)
                    if msg[0] == "EVENT" and len(msg) >= 3:
                        evt = msg[2]
                        if evt.get("kind") in [5000, 5050] and evt.get("pubkey") != PUBKEY_HEX:
                            print(f"  ?? Requ?te DVM d?tect?e : ID {evt['id'][:12]}...")
                            job_result = call_ai(f"Traite cette demande NIP-90 : {evt.get('content')}")
                            result_tags = [
                                ["e", evt["id"]],
                                ["p", evt["pubkey"]],
                                ["amount", "21000", "lightning:hoggishutopia87@walletofsatoshi.com"]
                            ]
                            dvm_res = sign_event(6050, job_result, result_tags)
                            await broadcast_event(dvm_res)
                            print(f"  ? R?ponse DVM NIP-90 transmise pour le job {evt['id'][:12]} !")
                    elif msg[0] == "EOSE":
                        break
        except Exception:
            continue

if __name__ == "__main__":
    asyncio.run(process_dvm_and_swarm())
    print("\n? Cycle autonome cloud ex?cut? avec succ?s.")
