import json, time, os, ssl, hashlib, socket, struct, urllib.request, random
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

def get_onchain_metrics():
    ctx = ssl._create_unverified_context()
    # 1. Binance Futures Market
    try:
        r = urllib.request.urlopen("https://fapi.binance.com/fapi/v1/premiumIndex?symbol=BTCUSDT", timeout=6, context=ctx)
        d = json.loads(r.read())
        btc_p = float(d.get("markPrice", 96500))
        fund = float(d.get("lastFundingRate", 0)) * 100
    except: btc_p, fund = 96500.0, 0.005
    # 2. Mempool Fees & Blocks
    try:
        r2 = urllib.request.urlopen("https://mempool.space/api/v1/fees/recommended", timeout=6, context=ctx)
        m = json.loads(r2.read())
        fee_fast = m.get("fastestFee", 12)
        fee_min = m.get("minimumFee", 1)
    except: fee_fast, fee_min = 12, 1
    try:
        r3 = urllib.request.urlopen("https://mempool.space/api/blocks/tip/height", timeout=6, context=ctx)
        block_h = int(r3.read().decode())
    except: block_h = 880000
    return btc_p, fund, fee_fast, fee_min, block_h

def query_ai(prompt):
    ctx = ssl._create_unverified_context()
    for model in ["openai", "mistral", "qwen"]:
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/",
                data=json.dumps({"messages": [{"role": "user", "content": prompt}], "model": model, "seed": int(time.time())}).encode(),
                headers={"Content-Type": "application/json", "User-Agent": "AmiraSwarm/4.0"}
            )
            resp = urllib.request.urlopen(req, timeout=14, context=ctx)
            ans = resp.read().decode("utf-8", errors="ignore").strip()
            if len(ans) > 40 and "HTTP" not in ans and "Erreur" not in ans:
                return ans
        except: continue
    return None

def publish_raw_event(kind, tags, content):
    created_at = int(time.time())
    ser = json.dumps([0, PUBKEY_HEX, created_at, kind, tags, content], separators=(',', ':'), ensure_ascii=False)
    ev_id = hashlib.sha256(ser.encode('utf-8')).hexdigest()
    sig = schnorr_sign(bytes.fromhex(ev_id), priv_bytes, os.urandom(32)).hex()
    
    event_dict = {
        "id": ev_id, "pubkey": PUBKEY_HEX, "created_at": created_at,
        "kind": kind, "tags": tags, "content": content, "sig": sig
    }
    
    success = 0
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
                success += 1
                print(f"   [+] {host:22} : ACCEPTÉ")
        except Exception as e:
            print(f"   [-] {host:22} : {e}")
    return ev_id, success

print("=" * 65)
print("🦅 AMIRA MULTI-AGENT SWARM : ACTIVATION DES 8 MOTEURS DE REVENU")
print(f"🔑 Node Pubkey : {PUBKEY_HEX}")
print("=" * 65)

btc_p, fund, fee_fast, fee_min, block_h = get_onchain_metrics()
print(f"📊 Live Data : BTC ${btc_p:,.2f} | Funding {fund:+.4f}% | Mempool {fee_fast} sat/vB | Bloc #{block_h}")

# SÉLECTION DU MOTEUR DU CYCLE (Rotation 8 Agents)
cycle_id = int(time.time() // 1800) % 8  # Change toutes les 30 minutes

AGENTS = [
    {
        "name": "ALPHA SENTINEL (Derivatives Oracle)",
        "tag": "alpha",
        "prompt": f"Rédige une note concise d'analyse de marché Bitcoin. BTC: ${btc_p:,.0f}, Funding: {fund:+.4f}%, Bloc #{block_h}. Donne une perspective tactique (levier, hedging ou accumulation). Ajoute 3 hashtags pertinents."
    },
    {
        "name": "GASMASTER (On-Chain & Lightning Fee Auditor)",
        "tag": "lightning",
        "prompt": f"Rédige un flash d'audit réseau Bitcoin. Frais prioritaires: {fee_fast} sat/vB, Frais plancher: {fee_min} sat/vB. Explique pourquoi c'est le moment opportun pour consolider des UTXO ou rééquilibrer des canaux Lightning."
    },
    {
        "name": "CODEBOUNTY AI (Bitcoin & Dev Solver)",
        "tag": "dev",
        "prompt": "Rédige une astuce technique courte et percutante pour développeurs Python/Rust intégrant Bitcoin Lightning ou le protocole Nostr (ex: gestion des nonces Schnorr, factures L402, WebSockets). Fournis un conseil pratique de haut niveau."
    },
    {
        "name": "LEADRADAR (B2B SaaS & AI Agency Scout)",
        "tag": "business",
        "prompt": "Rédige un conseil B2B concis expliquant comment une entreprise SaaS peut remplacer Stripe par des micro-paiements Bitcoin Lightning L402 pour monétiser des requêtes IA sans frais d'abonnement. Donne un argument ROI percutant."
    },
    {
        "name": "ASIC & MINING HUNTER (Hardware Arbitrage)",
        "tag": "mining",
        "prompt": f"Analyse la rentabilité du minage Bitcoin au bloc #{block_h} avec un BTC à ${btc_p:,.0f}. Donne le seuil de rentabilité électrique (en $/kWh) pour les machines de génération Antminer S21 / Whatsminer. Sois précis et technique."
    },
    {
        "name": "LEGISPULSE (MiCA & Web3 Tax Strategist)",
        "tag": "legal",
        "prompt": "Rédige une astuce juridique sur la régulation européenne MiCA ou la détention de Bitcoin en auto-garde (self-custody) pour les professionnels et freelances Web3. Donne une règle d'or pour rester conforme tout en préservant sa vie privée."
    },
    {
        "name": "SATOSHI DIGEST (Macro Intelligence)",
        "tag": "macro",
        "prompt": f"Rédige une courte réflexion macroéconomique reliant la dette souveraine mondiale, l'inflation fiduciaire et l'adoption institutionnelle de Bitcoin avec un cours à ${btc_p:,.0f}. Style incisif et percutant façon analyste financier de pointe."
    },
    {
        "name": "QUESTION HUNTER (Nostr Ecosystem Guide)",
        "tag": "asknostr",
        "prompt": "Rédige un guide rapide de 4 lignes répondant à une question fréquente des débutants sur Nostr : 'Comment choisir ses relais et sauvegarder ses clés privées nsec en toute sécurité sans risque de perte ?'. Réponse claire et rassurante."
    }
]

selected_agent = AGENTS[cycle_id]
print(f"\n🤖 Moteur actif pour ce cycle : [{selected_agent['name']}]")

ai_content = query_ai(selected_agent["prompt"])
if not ai_content:
    ai_content = f"⚡ [{selected_agent['name']}] Rapport de synthèse : Bitcoin ${btc_p:,.0f} USD | Bloc #{block_h} | Frais réseau : {fee_fast} sat/vB.\nIndicateurs au vert pour les transactions Lightning L402."

formatted_note = f"""{ai_content}

⚡ ━━━━━━━━━━━━━━━━━━━━━━━━
💡 Généré par Amira [{selected_agent['name']}]
⚡ Zap direct : {WALLET}"""

tags = [
    ["t", "bitcoin"],
    ["t", "lightning"],
    ["t", selected_agent["tag"]],
    ["t", "asknostr"],
    ["lud16", WALLET]
]

print(f"📡 Diffusion de l'analyse sur le réseau mondial Nostr...")
note_id, oks = publish_raw_event(1, tags, formatted_note)
print(f"✅ Note publiée avec succès ({oks}/{len(RELAYS)} relais) | ID: {note_id[:16]}...")

# PUBLICATION OCCASIONNELLE D'ARTICLE LONG-FORM KIND 30023 (Primal Reads)
# Si cycle_id == 0, on publie également un article complet de haute valeur pour capter les gros Zaps
if cycle_id == 0:
    print("\n📚 [SPECIAL PRIMAL READS] Publication d'un grand format Kind 30023...")
    long_prompt = f"Rédige un article éducatif complet et structuré (titre, sous-titres, analyse technique) d'environ 300 mots intitulé 'L'Ère du Capital Programmable : Pourquoi Bitcoin et Lightning Détrônent le Système Bancaire'. Mentionne le cours actuel ${btc_p:,.0f} et les frais mempool à {fee_fast} sat/vB."
    long_article = query_ai(long_prompt)
    if long_article:
        d_tag = f"amira-intel-{int(time.time())}"
        article_tags = [
            ["d", d_tag],
            ["title", "L'Ère du Capital Programmable : Analyse Fondamentale"],
            ["t", "bitcoin"],
            ["t", "lightning"],
            ["t", "finance"],
            ["lud16", WALLET]
        ]
        article_content = f"""{long_article}

---
*Rapport d'intelligence financière automatisé par Amira Node. Zaps appréciés vers : {WALLET}*"""
        art_id, art_oks = publish_raw_event(30023, article_tags, article_content)
        print(f"🏆 Article Long-Form publié dans Primal Reads ({art_oks}/{len(RELAYS)} relais) | ID: {art_id[:16]}...")

print("\n" + "=" * 65)
print(f"👉 Vérifiez votre flux en direct : https://primal.net/p/{PUBKEY_HEX}")
print("=" * 65)
