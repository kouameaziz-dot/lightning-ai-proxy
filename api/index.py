import os
import sys
import hashlib
import urllib.request
import xml.etree.ElementTree as ET
from typing import Optional
import requests
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="Lightning AI Proxy - Multi-Model L402 Suite",
    description="Suite d'outils IA monétisée sur le réseau Bitcoin Lightning.",
    version="1.2.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

LIGHTNING_ADDRESS = os.getenv("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
PRICE_SATS = int(os.getenv("PRICE_SATS", "21"))

BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

SYSTEM_PROMPTS = {
    "general": "Tu es un assistant IA expert, concis, direct et pertinent.",
    "code": "Tu es un ingénieur logiciel senior. Fournis du code propre, moderne, commenté et optimisé sans bavardage superflu.",
    "crypto": "Tu es un analyste macro et expert Bitcoin/Lightning. Fournis des analyses techniques, précises et sans jargon inutile.",
    "translate": "Tu es un traducteur polyglotte d'élite. Traduis avec une fidélité parfaite au ton et au contexte."
}

def extract_payment_hash_pure_python(invoice_str: str) -> Optional[str]:
    try:
        invoice_str = invoice_str.lower().strip()
        pos = invoice_str.rfind("1")
        if pos == -1: return None
        data = [BECH32_CHARSET.find(c) for c in invoice_str[pos + 1 :]]
        if any(d == -1 for d in data) or len(data) < 7: return None
        data = data[:-6][7:]
        i = 0
        while i < len(data):
            tag = data[i]
            tag_len = (data[i + 1] << 5) | data[i + 2]
            tag_data = data[i + 3 : i + 3 + tag_len]
            if tag == 1:
                acc, bits, ret = 0, 0, []
                for val in tag_data:
                    acc = (acc << 5) | val
                    bits += 5
                    while bits >= 8:
                        bits -= 8
                        ret.append((acc >> bits) & 0xFF)
                return bytes(ret[:32]).hex()
            i += 3 + tag_len
        return None
    except Exception:
        return None

def generate_real_lightning_invoice(amount_sats: int):
    try:
        username, domain = LIGHTNING_ADDRESS.strip().split("@")
        r1 = requests.get(f"https://{domain}/.well-known/lnurlp/{username}", timeout=10)
        callback = r1.json().get("callback")
        if not callback: return None, "Protocole LNURL invalide."
        r2 = requests.get(f"{callback}?amount={amount_sats * 1000}", timeout=10)
        invoice_pr = r2.json().get("pr")
        if not invoice_pr: return None, "Facture introuvable."
        payment_hash = extract_payment_hash_pure_python(invoice_pr)
        return invoice_pr, payment_hash
    except Exception as e:
        return None, str(e)

def get_live_free_models():
    try:
        res = requests.get("https://openrouter.ai/api/v1/models", timeout=5)
        if res.status_code == 200:
            free_slugs = [m["id"] for m in res.json().get("data", []) if isinstance(m.get("id"), str) and m["id"].endswith(":free")]
            if free_slugs: return free_slugs[:5]
    except Exception:
        pass
    return ["meta-llama/llama-3.2-3b-instruct:free", "google/gemini-2.0-flash-exp:free"]

def query_openrouter_direct(prompt: str, mode: str = "general"):
    live_models = get_live_free_models()
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY.strip() if OPENROUTER_API_KEY else 'dummy_key'}",
        "HTTP-Referer": "https://vercel.app",
        "Content-Type": "application/json"
    }
    last_err = "Aucun modèle"
    for m in live_models:
        try:
            payload = {
                "model": m,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPTS.get(mode, SYSTEM_PROMPTS["general"])},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 500
            }
            res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=12)
            if res.status_code == 200:
                choices = res.json().get("choices", [])
                if choices:
                    reply = choices[0].get("message", {}).get("content", "").strip()
                    if reply: return m, reply
        except Exception as e:
            last_err = str(e)
    return None, last_err

class ChatRequest(BaseModel):
    prompt: str = "Bonjour"
    mode: Optional[str] = "general"
    payment_hash: Optional[str] = None
    payment_preimage: Optional[str] = None

def get_live_bounties():
    bounties = []
    try:
        req = urllib.request.Request("https://stacker.news/rss", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            root = ET.fromstring(resp.read())
            for item in root.findall("./channel/item"):
                title = item.find("title").text or ""
                link = item.find("link").text or ""
                desc = item.find("description").text or ""
                t_low = (title + " " + desc).lower()
                if any(k in t_low for k in ["bounty", "sats", "reward", "paying", "job", "dev"]):
                    bounties.append({"title": title, "link": link})
                if len(bounties) >= 10: break
    except Exception:
        pass
    return bounties

@app.get("/bounties")
async def bounties_view():
    items = get_live_bounties()
    cards_html = ""
    for b in items:
        cards_html += f"""
        <div class='bg-slate-900 border border-slate-800 p-4 rounded-xl hover:border-amber-500/40 transition space-y-2'>
          <h3 class='text-sm font-semibold text-slate-100'>{b['title']}</h3>
          <a href='{b['link']}' target='_blank' class='inline-flex items-center text-xs font-bold text-amber-400 hover:text-amber-300'>⚡ Voir l'opportunité sur Stacker News &rarr;</a>
        </div>"""
    
    if not cards_html:
        cards_html = "<p class='text-xs text-slate-400'>Aucune prime immédiate détectée dans la dernière heure. Le Cloud Worker continue de scanner.</p>"

    html = f"""<!DOCTYPE html>
    <html lang="fr" class="dark">
    <head>
      <meta charset="UTF-8"><title>Bitcoin Bounties Radar Live</title>
      <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-slate-950 text-slate-100 min-h-screen p-6 font-sans flex flex-col items-center">
      <div class="max-w-2xl w-full space-y-4">
        <div class="flex items-center justify-between border-b border-slate-800 pb-4">
          <h1 class="text-lg font-bold text-white flex items-center">⚡ Bounties & Missions Bitcoin en Direct</h1>
          <a href="/" class="text-xs text-amber-400 underline">&larr; Retour au Proxy IA</a>
        </div>
        <p class="text-xs text-slate-400">Opportunités rémunérées en satoshis actualisées automatiquement par nos robots Cloud :</p>
        <div class="space-y-3">{cards_html}</div>
      </div>
    </body></html>"""
    return HTMLResponse(content=html)

@app.get("/")
async def home_view(request: Request):
    return HTMLResponse(content="""<!DOCTYPE html>
<html lang="fr" class="dark"><head><meta charset="UTF-8"><title>Lightning AI Proxy</title><script src="https://cdn.tailwindcss.com"></script><script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script></head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col items-center justify-center p-4 font-sans">
  <div class="max-w-2xl w-full bg-slate-900 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-2xl space-y-6">
    <div class="flex items-center justify-between border-b border-slate-800 pb-4">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-full bg-amber-500/20 text-amber-400 flex items-center justify-center font-bold text-xl">⚡</div>
        <div><h1 class="text-xl font-bold text-white">Lightning AI Proxy</h1><p class="text-xs text-slate-400">Pay-per-Prompt via Bitcoin Lightning L402</p></div>
      </div>
      <a href="/bounties" class="bg-amber-500/10 text-amber-400 border border-amber-500/30 px-3 py-1.5 rounded-full text-xs font-semibold hover:bg-amber-500/20 transition">🎯 Bounties Radar</a>
    </div>
    <textarea id="promptInput" rows="3" class="w-full bg-slate-950 border border-slate-700 rounded-xl p-3 text-slate-100 text-sm focus:ring-2 focus:ring-amber-500 outline-none" placeholder="Posez une question technique, une analyse..."></textarea>
    <button id="sendBtn" onclick="submitPrompt()" class="w-full bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 font-bold py-3 rounded-xl">⚡ Générer la facture (21 sats)</button>
    <div id="invoiceSection" class="hidden bg-slate-950 border border-amber-500/30 rounded-xl p-5 space-y-3">
      <div id="qrcode" class="p-2 bg-white rounded-lg inline-block"></div>
      <input id="invoiceText" readonly class="w-full bg-slate-900 border border-slate-700 rounded-lg p-2 text-xs font-mono text-slate-300" />
      <div class="flex space-x-2 pt-2">
        <input id="preimageInput" placeholder="Preimage de paiement" class="w-full bg-slate-900 border border-slate-700 rounded-lg p-2 text-xs font-mono text-slate-100" />
        <button onclick="unlockResponse()" class="bg-emerald-600 text-white font-bold px-4 py-2 rounded-lg text-xs">Débloquer</button>
      </div>
    </div>
    <div id="resultSection" class="hidden bg-slate-950 border border-emerald-500/30 rounded-xl p-4 text-sm text-slate-200"></div>
  </div>
  <script>
    let curHash = '';
    async function submitPrompt() {
      const p = document.getElementById('promptInput').value.trim();
      if (!p) return;
      const res = await fetch('/v1/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: p}) });
      const d = await res.json();
      if (res.status === 402) {
        curHash = d.detail.payment_hash;
        document.getElementById('invoiceText').value = d.detail.lightning_invoice;
        const qr = document.getElementById('qrcode'); qr.innerHTML = '';
        new QRCode(qr, {text: d.detail.lightning_invoice.toUpperCase(), width: 130, height: 130});
        document.getElementById('invoiceSection').classList.remove('hidden');
      }
    }
    async function unlockResponse() {
      const pre = document.getElementById('preimageInput').value.trim();
      const res = await fetch('/v1/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: document.getElementById('promptInput').value, payment_hash: curHash, payment_preimage: pre}) });
      const d = await res.json();
      if (d.status === 'success') {
        const r = document.getElementById('resultSection');
        r.innerText = d.response;
        r.classList.remove('hidden');
        document.getElementById('invoiceSection').classList.add('hidden');
      }
    }
  </script>
</body></html>""")

@app.post("/v1/chat")
@app.post("/api/v1/chat")
async def chat_api(req: ChatRequest):
    if not req.payment_preimage:
        real_invoice, p_hash = generate_real_lightning_invoice(PRICE_SATS)
        if not real_invoice: return JSONResponse(status_code=500, content={"detail": p_hash})
        return JSONResponse(status_code=402, content={"detail": {"status": "PAYMENT_REQUIRED", "recipient": LIGHTNING_ADDRESS, "payment_hash": p_hash, "lightning_invoice": real_invoice}})
    try:
        c_hash = hashlib.sha256(bytes.fromhex(req.payment_preimage.strip())).hexdigest()
    except Exception:
        return JSONResponse(status_code=400, content={"detail": "Preimage invalide."})
    if c_hash.lower() != req.payment_hash.strip().lower():
        return JSONResponse(status_code=402, content={"detail": "Preimage non correspondante."})
    m, rep = query_openrouter_direct(req.prompt, mode=req.mode or "general")
    return {"status": "success", "satoshis_received": PRICE_SATS, "destination_wallet": LIGHTNING_ADDRESS, "model_used": m, "response": rep}