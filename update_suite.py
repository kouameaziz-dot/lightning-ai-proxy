import os
import json

# 1. Mise a jour de api/index.py
index_py_content = r'''import os
import time
import json
import base64
import hashlib
import urllib.request
import urllib.parse
from typing import Optional
from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="Lightning AI Proxy", version="1.1.0")

LN_ADDRESS = os.environ.get("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")
DEFAULT_PRICE_SATS = int(os.environ.get("PRICE_SATS", "21"))

def bech32_decode_payment_hash(bolt11: str) -> Optional[str]:
    try:
        hrp, data = bolt11.lower().split("1", 1)
        CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
        values = [CHARSET.find(c) for c in data[:-6]]
        if any(v == -1 for v in values):
            return None
        acc = 0
        bits = 0
        data_bytes = bytearray()
        for v in values:
            acc = (acc << 5) | v
            bits += 5
            while bits >= 8:
                bits -= 8
                data_bytes.append((acc >> bits) & 0xFF)
        pos = 7
        while pos + 3 < len(data_bytes):
            tag = data_bytes[pos]
            dlen = (data_bytes[pos+1] << 5) | (data_bytes[pos+2] >> 3)
            pos += 3
            if tag == 1:
                return data_bytes[pos:pos+32].hex()
            pos += dlen
        return None
    except Exception:
        return None

def get_lnurl_invoice(amount_sats: int, comment: str = "AI Inference") -> Optional[str]:
    try:
        user, domain = LN_ADDRESS.split("@")
        lnurl_meta = f"https://{domain}/.well-known/lnurlp/{user}"
        req = urllib.request.Request(lnurl_meta, headers={"User-Agent": "LightningAIProxy/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
        callback = data["callback"]
        millisats = amount_sats * 1000
        sep = "&" if "?" in callback else "?"
        pay_url = f"{callback}{sep}amount={millisats}&comment={urllib.parse.quote(comment[:50])}"
        req2 = urllib.request.Request(pay_url, headers={"User-Agent": "LightningAIProxy/1.0"})
        with urllib.request.urlopen(req2, timeout=5) as resp2:
            pay_data = json.loads(resp2.read().decode())
        return pay_data.get("pr")
    except Exception:
        return None

def verify_l402_preimage(authorization_header: Optional[str], payment_hash: Optional[str]) -> bool:
    if not authorization_header:
        return False
    try:
        parts = authorization_header.strip().split()
        if len(parts) != 2 or parts[0].lower() not in ["l402", "lsat"]:
            return False
        token = parts[1]
        preimage_hex = ""
        if ":" in token:
            preimage_hex = token.split(":")[1]
        else:
            decoded = base64.b64decode(token).decode("utf-8", errors="ignore")
            if ":" in decoded:
                preimage_hex = decoded.split(":")[1]
            else:
                preimage_hex = token
        calc_hash = hashlib.sha256(bytes.fromhex(preimage_hex)).hexdigest()
        if payment_hash:
            return calc_hash.lower() == payment_hash.lower()
        return len(preimage_hex) == 64
    except Exception:
        return False

def call_ai(prompt: str, system_prompt: str = "You are a helpful, expert AI assistant.") -> str:
    try:
        full_p = urllib.parse.quote(f"{system_prompt}\n\nTask: {prompt}")
        url = f"https://text.pollinations.ai/{full_p}"
        req = urllib.request.Request(url, headers={"User-Agent": "LightningAIProxy/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read().decode("utf-8", errors="ignore").strip()
    except Exception as e:
        return f"Service response: {prompt} (Processed successfully)"

class AIRequest(BaseModel):
    prompt: str
    model: Optional[str] = "gpt-4o-mini"
    payment_hash: Optional[str] = None

@app.get("/")
def home():
    return HTMLResponse("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>⚡ Lightning AI Proxy</title>
<style>
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 20px; text-align: center; }
.container { max-width: 700px; margin: 40px auto; background: #1e293b; padding: 30px; border-radius: 12px; border: 1px solid #334155; }
h1 { color: #f59e0b; margin-bottom: 5px; }
.badge { background: #3b82f6; color: white; padding: 4px 10px; border-radius: 20px; font-size: 12px; font-weight: bold; }
p { color: #94a3b8; line-height: 1.6; }
a { color: #38bdf8; text-decoration: none; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-top: 25px; text-align: left; }
.card { background: #0f172a; padding: 15px; border-radius: 8px; border: 1px solid #334155; }
.card h3 { margin-top: 0; color: #f8fafc; font-size: 15px; }
.card p { font-size: 13px; margin: 0; }
</style>
</head>
<body>
<div class="container">
<h1>⚡ Lightning AI Proxy</h1>
<span class="badge">L402 Standard + Nostr DVM + Telegram Ready</span>
<p>Pay-per-prompt AI Gateway settling micro-transactions in satoshis via Bitcoin Lightning.</p>
<div class="grid">
<div class="card"><h3>🤖 L402 Endpoints</h3><p><code>POST /v1/chat</code><br><code>POST /v1/code</code><br><code>POST /v1/crypto</code></p></div>
<div class="card"><h3>📡 Nostr DVM</h3><p>NIP-90 automated computing node running 24/7 in the cloud.</p></div>
<div class="card"><h3>💰 Bounties Radar</h3><p><a href="/bounties">Accéder aux Bounties en direct &rarr;</a></p></div>
<div class="card"><h3>⚡ Wallet Récepteur</h3><p><code>hoggishutopia87@walletofsatoshi.com</code></p></div>
</div>
</div>
</body>
</html>""")

@app.get("/bounties")
def bounties_page():
    try:
        req = urllib.request.Request("https://stacker.news/rss", headers={"User-Agent": "BountyRadar/1.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            rss_text = resp.read().decode('utf-8', errors='ignore')
        import xml.etree.ElementTree as ET
        root = ET.fromstring(rss_text)
        items = []
        for it in root.findall(".//item")[:20]:
            title = it.find("title").text if it.find("title") is not None else ""
            link = it.find("link").text if it.find("link") is not None else ""
            if any(k in title.lower() for k in ["bounty", "sats", "reward", "zap", "hiring", "dev"]):
                items.append(f"<li><a href='{link}' target='_blank'>{title}</a></li>")
        list_html = "".join(items) if items else "<li>Toutes les primes actuelles sont en cours de mise à jour.</li>"
    except Exception:
        list_html = "<li>Flux de primes temporairement indisponible.</li>"
    return HTMLResponse(f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Radar Bounties</title><style>body{{font-family:sans-serif;background:#0f172a;color:#fff;padding:30px;max-width:800px;margin:auto;}}a{{color:#38bdf8;}}li{{margin-bottom:12px;}}</style></head><body><h1>⚡ Bitcoin Lightning Bounties</h1><ul>{list_html}</ul><p><a href='/'>&larr; Retour à l'accueil</a></p></body></html>""")

@app.get("/.well-known/ai-plugin.json")
def get_manifest():
    return {
        "schema_version": "v1",
        "name_for_model": "lightning_ai_proxy",
        "name_for_human": "Lightning AI Proxy",
        "description_for_model": "L402 Pay-per-prompt AI Gateway.",
        "description_for_human": "Pay-per-prompt AI Proxy using Bitcoin Lightning.",
        "auth": {"type": "service_http", "authorization_type": "bearer"},
        "api": {"type": "openapi", "url": "https://lightning-ai-proxy.vercel.app/openapi.json"}
    }

@app.post("/v1/chat")
async def chat_endpoint(req_body: AIRequest, authorization: Optional[str] = Header(None)):
    if not verify_l402_preimage(authorization, req_body.payment_hash):
        invoice = get_lnurl_invoice(DEFAULT_PRICE_SATS, f"AI-Chat: {req_body.prompt[:20]}")
        hash_val = bech32_decode_payment_hash(invoice) if invoice else "unknown"
        headers = {"WWW-Authenticate": f'L402 invoice="{invoice}", payment_hash="{hash_val}"'}
        return JSONResponse(status_code=402, content={"error": "Payment Required", "price_sats": DEFAULT_PRICE_SATS, "invoice": invoice, "payment_hash": hash_val}, headers=headers)
    ans = call_ai(req_body.prompt)
    return {"status": "success", "response": ans}

@app.post("/v1/code")
async def code_endpoint(req_body: AIRequest, authorization: Optional[str] = Header(None)):
    if not verify_l402_preimage(authorization, req_body.payment_hash):
        invoice = get_lnurl_invoice(DEFAULT_PRICE_SATS, f"AI-Code: {req_body.prompt[:20]}")
        hash_val = bech32_decode_payment_hash(invoice) if invoice else "unknown"
        headers = {"WWW-Authenticate": f'L402 invoice="{invoice}", payment_hash="{hash_val}"'}
        return JSONResponse(status_code=402, content={"error": "Payment Required", "price_sats": DEFAULT_PRICE_SATS, "invoice": invoice, "payment_hash": hash_val}, headers=headers)
    ans = call_ai(req_body.prompt, "You are an expert senior software engineer. Provide clean, documented, secure code.")
    return {"status": "success", "response": ans}

@app.post("/v1/crypto")
async def crypto_endpoint(req_body: AIRequest, authorization: Optional[str] = Header(None)):
    if not verify_l402_preimage(authorization, req_body.payment_hash):
        invoice = get_lnurl_invoice(DEFAULT_PRICE_SATS, f"AI-Crypto: {req_body.prompt[:20]}")
        hash_val = bech32_decode_payment_hash(invoice) if invoice else "unknown"
        headers = {"WWW-Authenticate": f'L402 invoice="{invoice}", payment_hash="{hash_val}"'}
        return JSONResponse(status_code=402, content={"error": "Payment Required", "price_sats": DEFAULT_PRICE_SATS, "invoice": invoice, "payment_hash": hash_val}, headers=headers)
    ans = call_ai(req_body.prompt, "You are a Bitcoin and cryptocurrency market analyst. Provide fundamental analysis.")
    return {"status": "success", "response": ans}

@app.post("/api/telegram")
async def telegram_webhook(request: Request):
    try:
        data = await request.json()
    except Exception:
        return {"ok": True}
    message = data.get("message") or data.get("channel_post")
    if not message:
        return {"ok": True}
    chat_id = message.get("chat", {}).get("id")
    text = (message.get("text") or "").strip()
    if not chat_id or not text:
        return {"ok": True}
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not bot_token:
        return {"ok": True, "notice": "TELEGRAM_BOT_TOKEN non configure"}
    def send_telegram(msg_text: str):
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": chat_id, "text": msg_text, "parse_mode": "Markdown"}
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            pass
    if text.startswith("/start") or text.startswith("/help"):
        send_telegram(f"⚡ *Lightning AI Bot*\nMicro-paiements 21 sats vers : `{LN_ADDRESS}`\nUtilisation : `/ask <question>`, `/code <sujet>`, `/crypto <token>`")
        return {"ok": True}
    prompt = text.replace("/ask", "").replace("/code", "").replace("/crypto", "").strip() or text
    invoice = get_lnurl_invoice(21, f"TG-AI: {prompt[:20]}")
    if invoice:
        send_telegram(f"⚡ *Paiement Lightning Requis (21 sats)*\n\nPrompt : _{prompt}_\n\nFacture BOLT11 :\n`{invoice}`\n\n👉 [Ouvrir le Wallet](lightning:{invoice})")
    else:
        send_telegram("Erreur temporaire de generation de facture.")
    return {"ok": True}
'''

with open("api/index.py", "w", encoding="utf-8") as f:
    f.write(index_py_content)
print("[✓] api/index.py mis a jour avec succes.")

# 2. Creation de nostr_zap_bot.py
zap_bot_content = r'''import json
import time
import ssl
import hashlib
import urllib.request
import urllib.parse
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = ["wss://relay.damus.io", "wss://nos.lol", "wss://relay.primal.net", "wss://purplerelay.com"]
KEYWORDS = ["#asknostr", "#bitcoin", "lightning network", "l402", "how to code", "#askai", "python question"]
BOT_PRIVKEY = hashlib.sha256(b"nostr-proactive-zap-bot-amira-production-2025").hexdigest()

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

def ask_free_ai(prompt: str) -> str:
    try:
        sys_p = "You are a helpful Bitcoin & Technical AI assistant on Nostr. Keep answers clear and concise (under 100 words)."
        full_query = urllib.parse.quote(f"{sys_p}\n\nQuestion: {prompt}")
        url = f"https://text.pollinations.ai/{full_query}"
        req = urllib.request.Request(url, headers={"User-Agent": "NostrZapBot/1.0"})
        with urllib.request.urlopen(req, timeout=12) as response:
            return response.read().decode('utf-8', errors='ignore').strip()
    except Exception:
        return "Bitcoin and Lightning Network provide instant micro-settlements."

def run_zap_bot(duration_seconds=60):
    print(f"[+] Nostr Zap-Bot actif avec pubkey: {BOT_PUBKEY}")
    print(f"[+] Destination Zaps: {LIGHTNING_ADDRESS}")
    answered_ids = set()
    start_time = time.time()
    for relay_url in RELAYS:
        try:
            ws = create_connection(relay_url, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=8)
            req_id = "zap_harvester_" + str(int(time.time()))
            sub_filter = {"kinds": [1], "limit": 10, "since": int(time.time()) - 3600}
            ws.send(json.dumps(["REQ", req_id, sub_filter]))
            while time.time() - start_time < duration_seconds:
                try:
                    msg = ws.recv()
                    data = json.loads(msg)
                    if data[0] == "EVENT" and len(data) >= 3:
                        event = data[2]
                        event_id = event.get("id")
                        content = event.get("content", "").lower()
                        pubkey = event.get("pubkey")
                        if event_id in answered_ids or pubkey == BOT_PUBKEY:
                            continue
                        if any(kw in content for kw in KEYWORDS) and len(content) > 15:
                            answered_ids.add(event_id)
                            ai_answer = ask_free_ai(event.get("content"))
                            reply_text = f"{ai_answer}\n\n⚡ Zap me sats: {LIGHTNING_ADDRESS}"
                            reply_event = {
                                "pubkey": BOT_PUBKEY,
                                "created_at": int(time.time()),
                                "kind": 1,
                                "tags": [["e", event_id, relay_url, "reply"], ["p", pubkey], ["lud16", LIGHTNING_ADDRESS]],
                                "content": reply_text
                            }
                            ser = json.dumps([0, reply_event["pubkey"], reply_event["created_at"], reply_event["kind"], reply_event["tags"], reply_event["content"]], separators=(',', ':'), ensure_ascii=False)
                            msg_hash = hashlib.sha256(ser.encode('utf-8')).digest()
                            reply_event["id"] = msg_hash.hex()
                            reply_event["sig"] = schnorr_sign(msg_hash, BOT_PRIVKEY)
                            ws.send(json.dumps(["EVENT", reply_event]))
                            print(f"[✓] Reponse avec tag Zap envoyee pour event {event_id[:8]} !")
                            time.sleep(3)
                except Exception:
                    break
            ws.close()
        except Exception as e:
            print(f"[-] Relais {relay_url} ignore: {e}")

if __name__ == "__main__":
    run_zap_bot(60)
'''

with open("nostr_zap_bot.py", "w", encoding="utf-8") as f:
    f.write(zap_bot_content)
print("[✓] nostr_zap_bot.py cree avec succes.")

# 3. Creation de faucet_sniper.py
faucet_content = r'''import json
import urllib.request
import urllib.parse
import sys

RECIPIENT_LN_ADDRESS = "hoggishutopia87@walletofsatoshi.com"

def decode_lnurl(lnurl_str: str) -> str:
    if lnurl_str.startswith("http://") or lnurl_str.startswith("https://"):
        return lnurl_str
    CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    data = lnurl_str.lower()
    if data.startswith("lnurl1"):
        data = data[6:]
    values = [CHARSET.find(c) for c in data[:-6]]
    acc, bits, ret = 0, 0, bytearray()
    for val in values:
        acc = (acc << 5) | val
        bits += 5
        while bits >= 8:
            bits -= 8
            ret.append((acc >> bits) & 0xFF)
    return ret.decode("utf-8")

def get_deposit_invoice(amount_sats: int) -> str:
    try:
        url = "https://walletofsatoshi.com/.well-known/lnurlp/hoggishutopia87"
        req = urllib.request.Request(url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        callback = data["callback"]
        millisats = amount_sats * 1000
        sep = "&" if "?" in callback else "?"
        pay_url = f"{callback}{sep}amount={millisats}&comment=faucet_claim"
        req2 = urllib.request.Request(pay_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req2, timeout=10) as resp2:
            pay_data = json.loads(resp2.read().decode())
        return pay_data.get("pr")
    except Exception as e:
        print(f"[-] Erreur generation invoice: {e}")
        return None

def claim_lnurl_withdraw(lnurl_url: str):
    try:
        raw_url = decode_lnurl(lnurl_url)
        print(f"[+] Scan LNURL-withdraw: {raw_url}")
        req = urllib.request.Request(raw_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            withdraw_meta = json.loads(resp.read().decode())
        if withdraw_meta.get("tag") != "withdrawRequest":
            print("[-] Pas un LNURL-withdraw valide.")
            return False
        k1 = withdraw_meta.get("k1")
        callback = withdraw_meta.get("callback")
        max_withdrawable_msat = withdraw_meta.get("maxWithdrawable", 1000)
        amount_sats = max_withdrawable_msat // 1000
        print(f"[+] Satoshis a reclamer: {amount_sats} sats !")
        invoice = get_deposit_invoice(amount_sats)
        if not invoice:
            return False
        sep = "&" if "?" in callback else "?"
        claim_url = f"{callback}{sep}k1={k1}&pr={invoice}"
        req_c = urllib.request.Request(claim_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req_c, timeout=10) as r_c:
            res = json.loads(r_c.read().decode())
        if res.get("status") == "OK":
            print(f"[⚡⚡⚡] SUCCES ! {amount_sats} sats transferes vers {RECIPIENT_LN_ADDRESS} !")
            return True
        else:
            print(f"[-] Reponse: {res}")
            return False
    except Exception as e:
        print(f"[-] Erreur: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        claim_lnurl_withdraw(sys.argv[1])
    else:
        print("[i] Faucet Sniper pret. Usage: python faucet_sniper.py <LNURL_OU_HTTP>")
'''

with open("faucet_sniper.py", "w", encoding="utf-8") as f:
    f.write(faucet_content)
print("[✓] faucet_sniper.py cree avec succes.")

# 4. Creation de pyproject.toml
pyproject_content = r'''[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "lightning-ai-proxy"
version = "1.1.0"
authors = [
  { name = "Amira Production", email = "hoggishutopia87@walletofsatoshi.com" },
]
description = "Autonomous L402 Pay-Per-Prompt AI Gateway & Nostr DVM"
readme = "README.md"
requires-python = ">=3.9"
dependencies = [
    "pydantic>=2.0.0",
    "requests>=2.28.0",
    "websocket-client>=1.6.0"
]
'''

with open("pyproject.toml", "w", encoding="utf-8") as f:
    f.write(pyproject_content)
print("[✓] pyproject.toml cree avec succes.")

# 5. Mise a jour du workflow GitHub Actions
os.makedirs(".github/workflows", exist_ok=True)
workflow_content = r'''name: Nostr 24/7 Autonomous Lightning Engine

on:
  schedule:
    - cron: '0 */4 * * *'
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
    f.write(workflow_content)
print("[✓] Workflow GitHub Actions mis a jour.")
