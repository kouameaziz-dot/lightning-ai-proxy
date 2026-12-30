import json, time, os, ssl, hashlib, socket, struct, urllib.request, re
from bip340_ref import schnorr_sign, schnorr_verify, pubkey_gen

PRIVKEY_HEX = "b6c59b36029311394c3d8a9e04664a7815bf5e9ff0f5e1f0e4b7890cf2c125dc"
priv_bytes = bytes.fromhex(PRIVKEY_HEX)
PUBKEY_HEX = pubkey_gen(priv_bytes).hex()

WALLET = "hoggishutopia87@walletofsatoshi.com"
RELAYS = [
    "relay.primal.net",
    "purplerelay.com",
    "relay.snort.social"
]

def get_market():
    ctx = ssl._create_unverified_context()
    try:
        r = urllib.request.urlopen("https://fapi.binance.com/fapi/v1/premiumIndex?symbol=BTCUSDT", timeout=6, context=ctx)
        d = json.loads(r.read())
        p = float(d.get("markPrice", 96500))
        f = float(d.get("lastFundingRate", 0)) * 100
    except: p, f = 96500.0, 0.005
    try:
        r2 = urllib.request.urlopen("https://mempool.space/api/v1/fees/recommended", timeout=6, context=ctx)
        m = json.loads(r2.read())
        fee = m.get("fastestFee", 12)
    except: fee = 12
    return p, f, fee

def query_ai(prompt):
    ctx = ssl._create_unverified_context()
    for model in ["openai", "mistral", "qwen"]:
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/",
                data=json.dumps({"messages": [{"role": "user", "content": prompt}], "model": model, "seed": int(time.time())}).encode(),
                headers={"Content-Type": "application/json", "User-Agent": "AmiraNode/3.0"}
            )
            resp = urllib.request.urlopen(req, timeout=12, context=ctx)
            ans = resp.read().decode("utf-8", errors="ignore").strip()
            if len(ans) > 40 and "HTTP" not in ans and "Erreur" not in ans:
                return ans
        except: continue
    return None

def publish_note(content, tags=None):
    if tags is None:
        tags = [["t", "bitcoin"], ["t", "lightning"], ["t", "alpha"], ["lud16", WALLET]]
    created_at = int(time.time())
    ser = json.dumps([0, PUBKEY_HEX, created_at, 1, tags, content], separators=(',', ':'), ensure_ascii=False)
    ev_id = hashlib.sha256(ser.encode('utf-8')).hexdigest()
    sig = schnorr_sign(bytes.fromhex(ev_id), priv_bytes, os.urandom(32)).hex()
    
    event_dict = {
        "id": ev_id, "pubkey": PUBKEY_HEX, "created_at": created_at,
        "kind": 1, "tags": tags, "content": content, "sig": sig
    }
    
    success_count = 0
    for host in RELAYS:
        try:
            s = socket.create_connection((host, 443), timeout=7)
            ws = ssl.create_default_context().wrap_socket(s, server_hostname=host)
            ws.sendall(
                f"GET / HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
            )
            ws.recv(1024)
            msg = json.dumps(["EVENT", event_dict], ensure_ascii=False).encode('utf-8')
            length = len(msg)
            if length <= 125: h = bytes([0x81, 0x80 | length])
            elif length <= 65535: h = bytes([0x81, 0xFE]) + struct.pack('!H', length)
            else: h = bytes([0x81, 0xFF]) + struct.pack('!Q', length)
            mask = os.urandom(4)
            ws.sendall(h + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(msg)))
            raw = ws.recv(2048)
            ws.close()
            if "OK" in raw.decode('utf-8', errors='ignore'):
                success_count += 1
                print(f"   [+] {host} : ACCEPTÉ")
        except Exception as e:
            print(f"   [-] {host} : {e}")
    return ev_id, success_count

print("=" * 65)
print(f"🦅 AMIRA CLOUD ORACLE (PUBKEY: {PUBKEY_HEX[:16]}...)")
print("=" * 65)

p, f, fee = get_market()
print(f"📊 Données marché : BTC ${p:,.2f} | Funding {f:+.4f}% | Mempool {fee} sat/vB")

# Choix de l'agent rotatif
hour = int(time.time() // 3600) % 4
if hour == 0:
    agent_name = "SENTINEL ALPHA (BTC On-Chain)"
    prompt = f"Rédige une brève note d'analyse Alpha pour Nostr. BTC: ${p:,.0f}, Funding: {f:+.4f}%, Mempool: {fee} sat/vB. Donne un conseil d'arbitrage ou de gestion de liquidité. Sois professionnel et concis."
elif hour == 1:
    agent_name = "LEGISPULSE (MiCA & Fiscalité Crypto)"
    prompt = "Rédige une brève astuce réglementaire pour les entrepreneurs Web3 / Bitcoin sous le cadre MiCA ou fiscalité des plus-values. Donne un conseil pratique en 3 lignes."
elif hour == 2:
    agent_name = "RETAIL HUNTER (Arbitrage E-Commerce)"
    prompt = "Rédige un flash d'opportunité d'arbitrage e-commerce ou revente de matériel tech/ASIC Bitcoin. Donne une méthode concrète de calcul de marge nette."
else:
    agent_name = "LEADRADAR (B2B Tech & IA)"
    prompt = "Rédige un conseil B2B court pour vendre des intégrations d'agents IA et micropaiements Lightning L402 à des entreprises SaaS. Donne un argument commercial choc."

print(f"🤖 Exécution de l'agent : {agent_name}")
ai_resp = query_ai(prompt)

if not ai_resp:
    ai_resp = f"⚡ [{agent_name}] Analyse de marché : BTC à ${p:,.0f} | Funding {f:+.4f}% | Frais {fee} sat/vB.\nConditions propices aux transactions Lightning et aux intégrations L402."

full_content = f"""{ai_resp}

⚡ ━━━━━━━━━━━━━━━━━━━━━━━━
💡 Publié par Amira ({agent_name})
⚡ Zaps acceptés : {WALLET}"""

ev_id, oks = publish_note(full_content)
print(f"\n✅ Publication réussie ({oks}/{len(RELAYS)} relais) | ID: {ev_id[:16]}...")
print("=" * 65)
