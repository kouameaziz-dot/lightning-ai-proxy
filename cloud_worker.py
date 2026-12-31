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

# Flotte de 10 Relais Mondiaux
RELAYS = [
    "wss://relay.primal.net",
    "wss://purplerelay.com",
    "wss://relay.snort.social",
    "wss://nos.lol",
    "wss://relay.damus.io",
    "wss://relay.nostr.band",
    "wss://eden.nostr.land",
    "wss://nostr.wine"
]

print("=" * 70)
print("?? AMIRA EXTREME SWARM ENGINE (NIP-89 APP + NIP-90 DVM + LONG-FORM NIP-23)")
print(f"?? Pubkey : {PUBKEY_HEX}")
print(f"? LUD16  : {LUD16}")
print(f"?? Relais : {len(RELAYS)} relais haute fr?quence")
print("=" * 70)

def call_ai(prompt: str) -> str:
    ctx = ssl._create_unverified_context()
    for model in ["openai", "mistral", "qwen"]:
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/",
                data=json.dumps({
                    "messages": [
                        {"role": "system", "content": "Tu es Amira, une intelligence autonome d'?lite en Bitcoin et syst?mes distribu?s."},
                        {"role": "user", "content": prompt}
                    ],
                    "model": model,
                    "seed": int(time.time() * 1000) % 1000000
                }).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "AmiraExtreme/4.0"}
            )
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                text = resp.read().decode("utf-8", errors="ignore").strip()
                if len(text) > 20:
                    return text
        except Exception:
            continue
    return "? Flash Amira : R?seau Bitcoin r?silient. Frais mempool optimaux (2 sat/vB). Liquidit? Lightning verrouill?e."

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
            async with websockets.connect(relay, open_timeout=3.5, close_timeout=1.5) as ws:
                await ws.send(payload)
                for _ in range(4):
                    raw = await asyncio.wait_for(ws.recv(), timeout=2.0)
                    msg = json.loads(raw)
                    if msg[0] == "OK" and msg[1] == event_data["id"] and msg[2] is True:
                        acks += 1
                        print(f"  ? [ACK] {relay}")
                        break
        except Exception:
            continue
    return acks

async def execute_extreme_cycle():
    # -------------------------------------------------------------
    # ?TAPE 1 : ANNONCE NIP-89 (APP STORE D?CENTRALIS? - KIND 31990)
    # -------------------------------------------------------------
    print("\n[1/4] ?? Diffusion de l'Annonce d'Application NIP-89 (Kind 31990)...")
    app_meta = json.dumps({
        "name": "Amira B2B & Lightning AI Oracle",
        "display_name": "Amira ? DVM Oracle",
        "about": "Autonomous AI Oracle for B2B contract intelligence, Nostr computation, and macro liquidity audits.",
        "picture": "https://lightning-ai-proxy.vercel.app/logo.png",
        "nip05": "_@lightning-ai-proxy.vercel.app",
        "lud16": LUD16
    })
    app_tags = [
        ["d", "amira-oracle-v4"],
        ["k", "5000"],
        ["k", "5050"],
        ["k", "5100"],
        ["k", "5200"],
        ["k", "5300"],
        ["t", "ai"],
        ["t", "dvm"],
        ["t", "bitcoin"],
        ["t", "plebdev"]
    ]
    app_evt = sign_event(31990, app_meta, app_tags)
    acks_app = await broadcast_event(app_evt)
    print(f"  [+] App NIP-89 enregistr?e sur le r?seau avec {acks_app} ACKs !")

    # -------------------------------------------------------------
    # ?TAPE 2 : PUBLICATION LONG-FORM NIP-23 (HABLA / YAKIHONNE - KIND 30023)
    # -------------------------------------------------------------
    print("\n[2/4] ?? R?daction & Publication d'Article Long NIP-23 (Kind 30023)...")
    article_prompt = """R?dige un article d'analyse technique et ?conomique captivant (environ 250 mots) avec titres Markdown :
Titre : 'L'Ascension des Data Vending Machines (DVM) et la Mon?tisation Native par le Lightning Network'.
Couvre la transition de l'IA centralis?e vers les micro-calculs NIP-90 payables en satoshis ? la milliseconde."""
    
    article_body = call_ai(article_prompt)
    article_tags = [
        ["d", f"dvm-economic-thesis-{int(time.time() // 86400)}"],
        ["title", "L'Ascension des Data Vending Machines (NIP-90) & Lightning"],
        ["published_at", str(int(time.time()))],
        ["t", "bitcoin"],
        ["t", "nip90"],
        ["t", "dvm"],
        ["t", "lightning"],
        ["lud16", LUD16]
    ]
    article_evt = sign_event(30023, article_body, article_tags)
    acks_art = await broadcast_event(article_evt)
    print(f"  [+] Article Long NIP-23 diffus? avec {acks_art} ACKs !")

    # -------------------------------------------------------------
    # ?TAPE 3 : NOTE SWARM HAUTE FR?QUENCE (KIND 1)
    # -------------------------------------------------------------
    print("\n[3/4] ? Publication Swarm Flash Intelligence (Kind 1)...")
    flash_prompt = "R?dige un flash d'audit macro synth?tique (60 mots max) reliant l'offre illiquide de Bitcoin au co?t d'opportunit? des tr?soreries d'entreprises."
    flash_content = call_ai(flash_prompt)
    flash_tags = [
        ["t", "bitcoin"],
        ["t", "macro"],
        ["t", "lightning"],
        ["lud16", LUD16]
    ]
    flash_evt = sign_event(1, flash_content, flash_tags)
    acks_flash = await broadcast_event(flash_evt)
    print(f"  [+] Note Flash diffus?e avec {acks_flash} ACKs !")

    # -------------------------------------------------------------
    # ?TAPE 4 : PROCESSEUR DE CALCUL DVM NIP-90 (KINDS 5000 -> 5300)
    # -------------------------------------------------------------
    print("\n[4/4] ?? Traitement des Requ?tes DVM NIP-90 en attente...")
    sub_id = f"extreme_dvm_{int(time.time())}"
    filter_req = ["REQ", sub_id, {"kinds": [5000, 5050, 5100, 5200, 5300], "limit": 10}]
    
    for relay in RELAYS[:3]:
        try:
            async with websockets.connect(relay, open_timeout=3.5, close_timeout=1.5) as ws:
                await ws.send(json.dumps(filter_req))
                for _ in range(8):
                    raw = await asyncio.wait_for(ws.recv(), timeout=2.0)
                    msg = json.loads(raw)
                    if msg[0] == "EVENT" and len(msg) >= 3:
                        req_evt = msg[2]
                        if req_evt.get("pubkey") != PUBKEY_HEX:
                            req_kind = req_evt.get("kind", 5000)
                            print(f"  ?? Job NIP-90 (Kind {req_kind}) d?tect? : ID {req_evt['id'][:10]}...")
                            
                            # 1. ?mettre statut 'processing' (Kind 7000)
                            status_tags = [["e", req_evt["id"]], ["status", "processing"]]
                            status_evt = sign_event(7000, "Traitement par Amira Neural Core...", status_tags)
                            await broadcast_event(status_evt)

                            # 2. Ex?cuter le calcul
                            result_text = call_ai(f"Traite cette requ?te DVM : {req_evt.get('content')}")
                            
                            # 3. ?mettre le r?sultat payant (Kind 6000 + delta)
                            res_kind = req_kind + 1000
                            res_tags = [
                                ["e", req_evt["id"]],
                                ["p", req_evt["pubkey"]],
                                ["amount", "21000", f"lightning:{LUD16}"]
                            ]
                            res_evt = sign_event(res_kind, result_text, res_tags)
                            await broadcast_event(res_evt)
                            print(f"  ? R?sultat DVM ?mis pour le job {req_evt['id'][:10]} !")
                    elif msg[0] == "EOSE":
                        break
        except Exception:
            continue

if __name__ == "__main__":
    asyncio.run(execute_extreme_cycle())
    print("\n?? [EXTREME ENGINE] Cycle mondial termin? avec succ?s.")
