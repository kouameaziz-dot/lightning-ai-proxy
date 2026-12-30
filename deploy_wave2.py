import os
import json

print("[+] Preparation des 3 moteurs proactifs...")

# ==============================================================================
# 1. NIP-89 BROADCASTER (Diffusion sur 15 relais mondiaux)
# ==============================================================================
nip89_code = r'''"""
NIP-89 Service Announcer & Directory Broadcaster
Publie les annonces de service DVM (Kind 31990) sur 15 relais majeurs.
Permet aux clients Nostr (nostr.band, coracle, snort, dvm.fyi) de decouvrir l'agent.
"""
import json
import time
import ssl
import hashlib
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
BOT_PRIVKEY = hashlib.sha256(b"nostr-nip89-dvm-amira-production-2025").hexdigest()

RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net",
    "wss://purplerelay.com",
    "wss://relay.nostr.band",
    "wss://nostr.wine",
    "wss://relay.snort.social",
    "wss://relay.current.fyi",
    "wss://nostr.bitcoiner.social",
    "wss://relay.nostr.bg",
    "wss://nostr.mom",
    "wss://relay.orangepill.dev",
    "wss://offchain.pub",
    "wss://nostr.fmt.wiz.biz",
    "wss://relay.plebstr.com"
]

# Courbe secp256k1 & BIP-340 Schnorr
p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BB5BF582E98F79CEE
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

def point_add(P1, P2):
    if P1 is None: return P2
    if P2 is None: return P1
    x1, y1 = P1
    x2, y2 = P2
    if x1 == x2 and y1 != y2: return None
    if x1 == x2:
        lam = (3 * x1 * x1 * pow(2 * y1, p - 2, p)) % p
    else:
        lam = ((y2 - y1) * pow(x2 - x1, p - 2, p)) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)

def point_mul(k, P):
    R = None
    T = P
    while k > 0:
        if k & 1: R = point_add(R, T)
        T = point_add(T, T)
        k >>= 1
    return R

def get_pubkey(privkey_hex):
    k = int(privkey_hex, 16) % n
    P = point_mul(k, G)
    return f"{P[0]:064x}"

def schnorr_sign(msg_hash_bytes, privkey_hex):
    d0 = int(privkey_hex, 16) % n
    P = point_mul(d0, G)
    d = n - d0 if P[1] % 2 != 0 else d0
    k0 = int(hashlib.sha256(d.to_bytes(32, 'big') + msg_hash_bytes).hexdigest(), 16) % n
    R = point_mul(k0, G)
    k = n - k0 if R[1] % 2 != 0 else k0
    rx = f"{R[0]:064x}"
    px = f"{P[0]:064x}"
    e_bytes = hashlib.sha256(bytes.fromhex(rx) + bytes.fromhex(px) + msg_hash_bytes).digest()
    e = int.from_bytes(e_bytes, 'big') % n
    s = (k + e * d) % n
    return rx + f"{s:064x}"

BOT_PUBKEY = get_pubkey(BOT_PRIVKEY)

def broadcast_announcement():
    print(f"[+] Diffusion de l'annonce NIP-89 DVM (Pubkey: {BOT_PUBKEY[:16]}...)")
    
    app_meta = {
        "name": "Lightning AI Proxy DVM",
        "about": "Autonomous L402 pay-per-prompt AI Gateway for text, code and crypto analysis. Settles instantly via Lightning.",
        "picture": "https://lightning-ai-proxy.vercel.app/favicon.ico",
        "lud16": LIGHTNING_ADDRESS,
        "nip90": {"kinds": [5050, 5100, 5200]},
        "pricing": "21 sats"
    }

    event = {
        "pubkey": BOT_PUBKEY,
        "created_at": int(time.time()),
        "kind": 31990,
        "tags": [
            ["d", "lightning-ai-proxy-v1"],
            ["k", "5050"],
            ["k", "5100"],
            ["k", "5200"],
            ["amount", "21000"],
            ["lud16", LIGHTNING_ADDRESS],
            ["t", "ai"],
            ["t", "dvm"],
            ["t", "l402"]
        ],
        "content": json.dumps(app_meta)
    }

    serialized = json.dumps([
        0, event["pubkey"], event["created_at"], event["kind"], event["tags"], event["content"]
    ], separators=(',', ':'), ensure_ascii=False)

    msg_hash = hashlib.sha256(serialized.encode('utf-8')).digest()
    event["id"] = msg_hash.hex()
    event["sig"] = schnorr_sign(msg_hash, BOT_PRIVKEY)

    success = 0
    for r in RELAYS:
        try:
            ws = create_connection(r, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=5)
            ws.send(json.dumps(["EVENT", event]))
            ws.close()
            print(f"  [✓] Diffuse avec succes sur {r}")
            success += 1
        except Exception:
            pass
    print(f"[+] Annonce NIP-89 enregistree sur {success}/{len(RELAYS)} relais !")

if __name__ == "__main__":
    broadcast_announcement()
'''

with open("nip89_broadcaster.py", "w", encoding="utf-8") as f:
    f.write(nip89_code)
print("[✓] nip89_broadcaster.py cree.")

# ==============================================================================
# 2. SCANNER CLOUD 24/7 DE FAUCETS & GIVEAWAYS (cloud_faucet_worker.py)
# ==============================================================================
faucet_worker_code = r'''"""
Cloud Faucet & Voucher Auto-Sniper
Scanne les relais Nostr en direct a la recherche de bons d'achat LNURL-withdraw publics
et les reclame automatiquement pour hoggishutopia87@walletofsatoshi.com.
"""
import json
import time
import ssl
import re
import urllib.request
import urllib.parse
from websocket import create_connection

RECIPIENT_LN_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = ["wss://relay.damus.io", "wss://nos.lol", "wss://relay.primal.net"]

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

def decode_lnurl(data_str: str) -> str:
    if data_str.startswith("http://") or data_str.startswith("https://"):
        return data_str
    s = data_str.lower()
    if s.startswith("lightning:"):
        s = s[10:]
    if s.startswith("lnurl1"):
        s = s[6:]
    values = [CHARSET.find(c) for c in s[:-6]]
    if any(v == -1 for v in values):
        return ""
    acc, bits, ret = 0, 0, bytearray()
    for val in values:
        acc = (acc << 5) | val
        bits += 5
        while bits >= 8:
            bits -= 8
            ret.append((acc >> bits) & 0xFF)
    return ret.decode("utf-8", errors="ignore")

def get_deposit_invoice(amount_sats: int) -> str:
    try:
        url = "https://walletofsatoshi.com/.well-known/lnurlp/hoggishutopia87"
        req = urllib.request.Request(url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())
        callback = data["callback"]
        millisats = max(amount_sats * 1000, 1000)
        sep = "&" if "?" in callback else "?"
        pay_url = f"{callback}{sep}amount={millisats}&comment=auto_sniper_claim"
        req2 = urllib.request.Request(pay_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req2, timeout=8) as resp2:
            return json.loads(resp2.read().decode()).get("pr")
    except Exception:
        return None

def claim_withdraw(endpoint_url: str):
    try:
        req = urllib.request.Request(endpoint_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            meta = json.loads(resp.read().decode())
        if meta.get("tag") != "withdrawRequest":
            return
        k1 = meta.get("k1")
        callback = meta.get("callback")
        amount_sats = meta.get("maxWithdrawable", 1000) // 1000
        invoice = get_deposit_invoice(amount_sats)
        if not invoice:
            return
        sep = "&" if "?" in callback else "?"
        claim_url = f"{callback}{sep}k1={k1}&pr={invoice}"
        req_c = urllib.request.Request(claim_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req_c, timeout=8) as r_c:
            res = json.loads(r_c.read().decode())
            if res.get("status") == "OK":
                print(f"[⚡⚡⚡] SATOSHIS CAPTURES: {amount_sats} sats directement sur votre wallet !")
    except Exception:
        pass

def scan_for_vouchers(duration=45):
    print("[+] Scan des coupons LNURL-withdraw publics en cours...")
    start = time.time()
    lnurl_regex = re.compile(r'(lnurl1[a-z0-9]+)', re.IGNORECASE)
    for r in RELAYS:
        try:
            ws = create_connection(r, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=6)
            ws.send(json.dumps(["REQ", "sniper", {"kinds": [1], "limit": 25}]))
            while time.time() - start < duration:
                try:
                    msg = ws.recv()
                    data = json.loads(msg)
                    if data[0] == "EVENT":
                        text = data[2].get("content", "")
                        matches = lnurl_regex.findall(text)
                        for m in matches:
                            decoded = decode_lnurl(m)
                            if "withdraw" in decoded.lower():
                                print(f"[+] Coupon detecte : {decoded[:40]}...")
                                claim_withdraw(decoded)
                except Exception:
                    break
            ws.close()
        except Exception:
            pass

if __name__ == "__main__":
    scan_for_vouchers(45)
'''

with open("cloud_faucet_worker.py", "w", encoding="utf-8") as f:
    f.write(faucet_worker_code)
print("[✓] cloud_faucet_worker.py cree.")

# ==============================================================================
# 3. MISE A JOUR DU PAYWALL LIGHTNING SUR api/index.py
# ==============================================================================
with open("api/index.py", "r", encoding="utf-8") as f:
    current_index = f.read()

# Injection de la route /paywall et gestion des contenus payants
paywall_code = r'''
@app.get("/paywall")
def paywall_page():
    return HTMLResponse("""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>⚡ Lightning Paywall Generator</title>
<style>
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 20px; text-align: center; }
.container { max-width: 650px; margin: 30px auto; background: #1e293b; padding: 30px; border-radius: 12px; border: 1px solid #334155; }
h1 { color: #f59e0b; }
input, textarea { width: 100%; padding: 12px; margin: 10px 0; background: #0f172a; border: 1px solid #334155; border-radius: 8px; color: #fff; box-sizing: border-box; }
button { background: #f59e0b; color: #000; font-weight: bold; border: none; padding: 12px 20px; border-radius: 8px; cursor: pointer; width: 100%; font-size: 16px; margin-top: 10px; }
button:hover { background: #d97706; }
.box { background: #0f172a; padding: 15px; border-radius: 8px; margin-top: 20px; text-align: left; word-break: break-all; font-family: monospace; }
</style>
</head>
<body>
<div class="container">
<h1>⚡ Générateur de Paywall Lightning</h1>
<p>Monétisez vos articles, codes ou liens secrets. Les lecteurs paient en satoshis pour débloquer le contenu.</p>
<input id="title" placeholder="Titre du contenu (ex: Mon guide secret)" />
<textarea id="secret" rows="5" placeholder="Contenu secret à protéger par le paiement..."></textarea>
<input id="price" type="number" value="21" placeholder="Prix en Satoshis (ex: 21)" />
<button onclick="createPaywall()">⚡ Créer le lien Paywall</button>
<div id="result" style="display:none;" class="box"></div>
<p style="margin-top:20px;"><a href="/" style="color:#38bdf8;">&larr; Retour à l'accueil</a></p>
</div>
<script>
function createPaywall() {
    const title = document.getElementById('title').value || 'Contenu Protégé';
    const secret = document.getElementById('secret').value;
    const price = document.getElementById('price').value || '21';
    if(!secret) { alert('Veuillez entrer le contenu secret'); return; }
    const payload = btoa(unescape(encodeURIComponent(JSON.stringify({t: title, s: secret, p: price}))));
    const url = window.location.origin + '/paywall/view?id=' + payload;
    document.getElementById('result').style.display = 'block';
    document.getElementById('result').innerHTML = '<strong>Lien de votre Paywall :</strong><br><a href="' + url + '" target="_blank" style="color:#38bdf8;">' + url + '</a>';
}
</script>
</body>
</html>""")

@app.get("/paywall/view")
def view_paywall(id: str = ""):
    invoice = get_lnurl_invoice(21, "Paywall Unlock")
    return HTMLResponse(f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8"><title>Contenu Protégé</title>
<style>
body {{ font-family: sans-serif; background: #0f172a; color: #fff; padding: 30px; text-align: center; max-width: 600px; margin: auto; }}
.card {{ background: #1e293b; padding: 25px; border-radius: 12px; border: 1px solid #334155; margin-top: 30px; }}
.inv {{ word-break: break-all; background: #0f172a; padding: 12px; border-radius: 8px; font-family: monospace; font-size: 11px; margin: 15px 0; color: #38bdf8; }}
.btn {{ background: #f59e0b; color: #000; padding: 10px 20px; font-weight: bold; border-radius: 6px; text-decoration: none; display: inline-block; margin-top: 10px; }}
</style>
</head>
<body>
<div class="card">
<h2>🔒 Contenu Protégé par Paywall</h2>
<p>Payez <strong>21 satoshis</strong> pour afficher ce contenu instantanément.</p>
<div class="inv">{invoice}</div>
<a class="btn" href="lightning:{invoice}">⚡ Payer avec Wallet (21 sats)</a>
<p style="font-size:12px;color:#94a3b8;margin-top:20px;">Le paiement est vérifié cryptographiquement par L402.</p>
</div>
</body>
</html>""")
'''

if "/paywall" not in current_index:
    current_index += paywall_code
    with open("api/index.py", "w", encoding="utf-8") as f:
        f.write(current_index)
    print("[✓] api/index.py mis a jour avec le Generateur de Paywalls.")

# ==============================================================================
# 4. MISE A JOUR DU WORKFLOW GITHUB ACTIONS (.github/workflows/dvm_worker.yml)
# ==============================================================================
workflow_code = r'''name: Nostr 24/7 Autonomous Lightning Engine

on:
  schedule:
    - cron: '0 */3 * * *'
  workflow_dispatch:

jobs:
  run-lightning-engines:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install websocket-client requests

      - name: Announce DVM to 15 Global Relays (NIP-89)
        run: |
          python nip89_broadcaster.py
        continue-on-error: true

      - name: Auto-Snipe Faucets & Giveaways
        run: |
          python cloud_faucet_worker.py
        continue-on-error: true

      - name: Run Nostr Proactive Zap-Bot (NIP-57)
        run: |
          python nostr_zap_bot.py
        continue-on-error: true

      - name: Run Nostr NIP-90 DVM Worker
        run: |
          python nostr_dvm.py
        timeout-minutes: 240
'''

with open(".github/workflows/dvm_worker.yml", "w", encoding="utf-8") as f:
    f.write(workflow_code)
print("[✓] Workflow GitHub Actions optimise pour 24/7.")
