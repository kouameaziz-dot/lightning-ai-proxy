import os
import sys
import hashlib
from typing import Optional
import requests
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="Lightning AI Proxy - Multi-Model L402 Suite",
    description="Suite d'outils IA monétisée sur le réseau Bitcoin Lightning.",
    version="1.1.0"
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
        if pos == -1:
            return None
        data = [BECH32_CHARSET.find(c) for c in invoice_str[pos + 1 :]]
        if any(d == -1 for d in data) or len(data) < 7:
            return None
        data = data[:-6][7:]
        i = 0
        while i < len(data):
            tag = data[i]
            tag_len = (data[i + 1] << 5) | data[i + 2]
            tag_data = data[i + 3 : i + 3 + tag_len]
            if tag == 1:
                acc = 0
                bits = 0
                ret = []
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
        lnurl_url = f"https://{domain}/.well-known/lnurlp/{username}"
        r1 = requests.get(lnurl_url, timeout=10)
        if r1.status_code != 200:
            return None, "Serveur Wallet of Satoshi inaccessible."
        callback = r1.json().get("callback")
        if not callback:
            return None, "Protocole LNURL invalide."
        amount_msats = amount_sats * 1000
        r2 = requests.get(f"{callback}?amount={amount_msats}", timeout=10)
        if r2.status_code != 200:
            return None, "Échec de création de la facture."
        invoice_pr = r2.json().get("pr")
        if not invoice_pr:
            return None, "Facture introuvable dans la réponse."
        payment_hash = extract_payment_hash_pure_python(invoice_pr)
        if not payment_hash:
            return None, "Impossible de décoder le payment_hash."
        return invoice_pr, payment_hash
    except Exception as e:
        return None, f"Erreur passerelle Lightning : {str(e)}"

def get_live_free_models():
    try:
        res = requests.get("https://openrouter.ai/api/v1/models", timeout=5)
        if res.status_code == 200:
            all_models = res.json().get("data", [])
            free_slugs = [m["id"] for m in all_models if isinstance(m.get("id"), str) and m["id"].endswith(":free")]
            if free_slugs:
                return free_slugs[:5]
    except Exception:
        pass
    return ["meta-llama/llama-3.2-3b-instruct:free", "google/gemini-2.0-flash-exp:free"]

def query_openrouter_direct(prompt: str, mode: str = "general"):
    live_models = get_live_free_models()
    system_instruction = SYSTEM_PROMPTS.get(mode, SYSTEM_PROMPTS["general"])
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY.strip() if OPENROUTER_API_KEY else 'dummy_key'}",
        "HTTP-Referer": "https://vercel.app",
        "Content-Type": "application/json"
    }
    last_error = "Aucun modèle n'a répondu"
    for model_name in live_models:
        try:
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 600
            }
            res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=15)
            if res.status_code == 200:
                res_data = res.json()
                choices = res_data.get("choices", [])
                if choices:
                    msg = choices[0].get("message", {})
                    reply = msg.get("content") or msg.get("reasoning") or ""
                    if reply.strip():
                        return model_name, reply.strip()
            else:
                last_error = res.text
        except Exception as e:
            last_error = str(e)
            continue
    return None, f"Erreur d'inférence OpenRouter: {last_error}"

class ChatRequest(BaseModel):
    prompt: str = "Bonjour"
    mode: Optional[str] = "general"
    payment_hash: Optional[str] = None
    payment_preimage: Optional[str] = None

def handle_l402_inference(req: ChatRequest, default_mode: str = "general"):
    mode = req.mode if req.mode in SYSTEM_PROMPTS else default_mode
    if not req.payment_preimage:
        real_invoice, p_hash = generate_real_lightning_invoice(PRICE_SATS)
        if not real_invoice:
            return JSONResponse(status_code=500, content={"detail": p_hash})
        return JSONResponse(
            status_code=402,
            content={
                "detail": {
                    "status": "PAYMENT_REQUIRED",
                    "mode": mode,
                    "message": f"Paiement réel de {PRICE_SATS} satoshis requis pour votre Wallet of Satoshi.",
                    "recipient": LIGHTNING_ADDRESS,
                    "payment_hash": p_hash,
                    "lightning_invoice": real_invoice,
                    "instruction": "Payez cette facture. Fournissez ensuite la 'payment_preimage' pour débloquer l'accès."
                }
            }
        )

    if not req.payment_hash:
        return JSONResponse(status_code=400, content={"detail": "Le payment_hash d'origine est requis."})

    try:
        calculated_hash = hashlib.sha256(bytes.fromhex(req.payment_preimage.strip())).hexdigest()
    except Exception:
        return JSONResponse(status_code=400, content={"detail": "Preimage hexadécimale invalide."})

    if calculated_hash.lower() != req.payment_hash.strip().lower():
        return JSONResponse(
            status_code=402,
            content={"detail": "Preuve de paiement (preimage) invalide ! Les satoshis n'ont pas été reçus."}
        )

    model_used, reply = query_openrouter_direct(req.prompt, mode=mode)
    if not model_used:
        return JSONResponse(status_code=500, content={"detail": reply})

    return {
        "status": "success",
        "mode": mode,
        "satoshis_received": PRICE_SATS,
        "destination_wallet": LIGHTNING_ADDRESS,
        "model_used": model_used,
        "response": reply
    }

RAW_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="fr" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Lightning AI Proxy - Micro-SaaS L402 Suite</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col items-center justify-center p-4 font-sans">
  <div class="max-w-2xl w-full bg-slate-900 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-2xl space-y-6">
    <div class="flex items-center justify-between border-b border-slate-800 pb-4">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-full bg-amber-500/20 text-amber-400 flex items-center justify-center font-bold text-xl shadow-inner">⚡</div>
        <div>
          <h1 class="text-xl font-bold text-white tracking-tight">Lightning AI Proxy</h1>
          <p class="text-xs text-slate-400">Pay-per-Prompt via Bitcoin Lightning L402</p>
        </div>
      </div>
      <div class="text-right">
        <span class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
          ● En ligne 24/7
        </span>
        <p class="text-xs text-slate-400 mt-1">__PRICE_SATS__ satoshis / prompt</p>
      </div>
    </div>

    <div>
      <label class="block text-xs font-medium text-slate-400 mb-2">Sélectionnez le mode IA :</label>
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <button onclick="setMode('general', 'Posez une question technique, une idée, une analyse...')" id="btn-general" class="mode-btn py-2 px-3 rounded-xl text-xs font-semibold border transition bg-amber-500/10 text-amber-400 border-amber-500/40">🤖 Général</button>
        <button onclick="setMode('code', 'Écris un script Python pour surveiller une transaction Bitcoin...')" id="btn-code" class="mode-btn py-2 px-3 rounded-xl text-xs font-semibold border transition bg-slate-950 text-slate-400 border-slate-800 hover:border-slate-700">💻 Code Expert</button>
        <button onclick="setMode('crypto', 'Analyse la dynamique du halving Bitcoin et le réseau Lightning...')" id="btn-crypto" class="mode-btn py-2 px-3 rounded-xl text-xs font-semibold border transition bg-slate-950 text-slate-400 border-slate-800 hover:border-slate-700">⚡ Bitcoin/Macro</button>
        <button onclick="setMode('translate', 'Traduis ce paragraphe en anglais technique professionnel...')" id="btn-translate" class="mode-btn py-2 px-3 rounded-xl text-xs font-semibold border transition bg-slate-950 text-slate-400 border-slate-800 hover:border-slate-700">🌍 Traduction</button>
      </div>
    </div>

    <div class="space-y-2">
      <label class="block text-sm font-medium text-slate-300">Votre Prompt :</label>
      <textarea id="promptInput" rows="3" class="w-full bg-slate-950 border border-slate-700 rounded-xl p-3 text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500 text-sm" placeholder="Posez une question technique, une idée, une analyse..."></textarea>
      <button id="sendBtn" onclick="submitPrompt()" class="w-full bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-600 hover:to-orange-600 text-slate-950 font-bold py-3 px-4 rounded-xl transition duration-200 flex items-center justify-center space-x-2 shadow-lg shadow-amber-500/10">
        <span>⚡ Générer la facture (__PRICE_SATS__ sats)</span>
      </button>
    </div>

    <div id="invoiceSection" class="hidden bg-slate-950 border border-amber-500/30 rounded-xl p-5 space-y-4">
      <div class="flex items-center justify-between">
        <span class="text-xs font-bold uppercase tracking-wider text-amber-400 flex items-center">
          ⚡ Facture Lightning Requise
        </span>
        <span class="text-xs text-slate-400 font-mono">__LIGHTNING_ADDRESS__</span>
      </div>
      
      <div class="flex flex-col sm:flex-row items-center gap-4">
        <div id="qrcode" class="p-2 bg-white rounded-lg shadow-md shrink-0"></div>
        <div class="space-y-2 w-full overflow-hidden">
          <p class="text-xs text-slate-300">Scannez le QR Code avec votre wallet ou copiez la facture :</p>
          <div class="flex items-center space-x-2">
            <input id="invoiceText" readonly class="w-full bg-slate-900 border border-slate-700 rounded-lg p-2 text-xs font-mono text-slate-300 truncate" />
            <button onclick="copyInvoice()" class="bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-2 rounded-lg text-xs font-medium shrink-0">Copier</button>
          </div>
          <p class="text-[11px] text-slate-500">Après paiement, collez la <strong>preimage</strong> reçue :</p>
        </div>
      </div>

      <div class="space-y-2 pt-2 border-t border-slate-800">
        <label class="block text-xs font-medium text-slate-300">Preuve de paiement (Payment Preimage) :</label>
        <div class="flex space-x-2">
          <input id="preimageInput" type="text" placeholder="ex: 4a2f8b9c..." class="w-full bg-slate-900 border border-slate-700 rounded-lg p-2.5 text-xs font-mono text-slate-100 focus:ring-1 focus:ring-amber-500 focus:outline-none" />
          <button onclick="unlockResponse()" class="bg-emerald-600 hover:bg-emerald-500 text-white font-bold px-4 py-2 rounded-lg text-xs shrink-0 transition shadow-md shadow-emerald-600/20">
            Débloquer l'IA
          </button>
        </div>
      </div>
    </div>

    <div id="resultSection" class="hidden bg-slate-950 border border-emerald-500/30 rounded-xl p-5 space-y-3">
      <div class="flex items-center justify-between border-b border-slate-800 pb-2">
        <span class="text-xs font-bold text-emerald-400 flex items-center">
          ✓ Réponse IA Débloquée (__PRICE_SATS__ satoshis reçus)
        </span>
        <span id="modelBadge" class="text-[10px] bg-slate-800 px-2 py-0.5 rounded text-slate-400 font-mono"></span>
      </div>
      <div id="aiResponse" class="text-sm text-slate-200 leading-relaxed whitespace-pre-wrap font-sans"></div>
    </div>

    <div class="text-center text-xs text-slate-500 border-t border-slate-800/60 pt-4 flex justify-between items-center px-1">
      <span>Endpoints : <code class="text-amber-400 font-mono">/v1/chat</code> · <code class="text-amber-400 font-mono">/v1/code</code> · <code class="text-amber-400 font-mono">/v1/crypto</code></span>
      <a href="https://github.com/kouameaziz-dot/lightning-ai-proxy" target="_blank" class="hover:text-slate-300 underline">GitHub Docs</a>
    </div>
  </div>

  <script>
    var currentMode = 'general';
    var currentPaymentHash = '';
    var currentPrompt = '';

    function setMode(mode, placeholderText) {
      currentMode = mode;
      document.querySelectorAll('.mode-btn').forEach(function(btn) {
        btn.className = 'mode-btn py-2 px-3 rounded-xl text-xs font-semibold border transition bg-slate-950 text-slate-400 border-slate-800 hover:border-slate-700';
      });
      var activeBtn = document.getElementById('btn-' + mode);
      if (activeBtn) {
        activeBtn.className = 'mode-btn py-2 px-3 rounded-xl text-xs font-semibold border transition bg-amber-500/10 text-amber-400 border-amber-500/40';
      }
      var input = document.getElementById('promptInput');
      input.placeholder = placeholderText;
    }

    function submitPrompt() {
      var prompt = document.getElementById('promptInput').value.trim();
      if (!prompt) return alert('Veuillez entrer un prompt.');
      currentPrompt = prompt;

      var btn = document.getElementById('sendBtn');
      btn.disabled = true;
      btn.innerText = '⚡ Création de la facture Lightning...';

      fetch('/v1/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: prompt, mode: currentMode })
      })
      .then(function(res) { return res.json().then(function(data) { return { status: res.status, data: data }; }); })
      .then(function(resObj) {
        if (resObj.status === 402 && resObj.data.detail) {
          var l402 = resObj.data.detail;
          currentPaymentHash = l402.payment_hash;
          document.getElementById('invoiceText').value = l402.lightning_invoice;
          
          var qrDiv = document.getElementById('qrcode');
          qrDiv.innerHTML = '';
          new QRCode(qrDiv, { text: l402.lightning_invoice.toUpperCase(), width: 140, height: 140 });

          document.getElementById('invoiceSection').classList.remove('hidden');
          document.getElementById('resultSection').classList.add('hidden');
        } else {
          alert('Erreur: ' + JSON.stringify(resObj.data));
        }
      })
      .catch(function(err) {
        alert('Erreur réseau: ' + err.message);
      })
      .finally(function() {
        btn.disabled = false;
        btn.innerText = '⚡ Générer la facture (__PRICE_SATS__ sats)';
      });
    }

    function copyInvoice() {
      var inv = document.getElementById('invoiceText');
      inv.select();
      navigator.clipboard.writeText(inv.value);
      alert('Facture copiée dans le presse-papier !');
    }

    function unlockResponse() {
      var preimage = document.getElementById('preimageInput').value.trim();
      if (!preimage) return alert('Veuillez entrer la preimage de paiement.');

      fetch('/v1/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: currentPrompt,
          mode: currentMode,
          payment_hash: currentPaymentHash,
          payment_preimage: preimage
        })
      })
      .then(function(res) { return res.json().then(function(data) { return { ok: res.ok, data: data }; }); })
      .then(function(resObj) {
        if (resObj.ok && resObj.data.status === 'success') {
          document.getElementById('aiResponse').innerText = resObj.data.response;
          document.getElementById('modelBadge').innerText = resObj.data.model_used + ' (' + resObj.data.mode + ')';
          document.getElementById('resultSection').classList.remove('hidden');
          document.getElementById('invoiceSection').classList.add('hidden');
        } else {
          alert('Erreur de validation: ' + (resObj.data.detail || JSON.stringify(resObj.data)));
        }
      })
      .catch(function(err) {
        alert('Erreur: ' + err.message);
      });
    }
  </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
@app.get("/demo", response_class=HTMLResponse)
async def home_view(request: Request):
    accept = request.headers.get("accept", "")
    if "application/json" in accept and "text/html" not in accept:
        return JSONResponse({
            "service": "Lightning AI Proxy - L402 Suite",
            "status": "ONLINE ⚡",
            "network": "Bitcoin Lightning Network",
            "price": f"{PRICE_SATS} satoshis / prompt",
            "destination_wallet": LIGHTNING_ADDRESS,
            "endpoints": ["POST /v1/chat", "POST /v1/code", "POST /v1/crypto", "POST /v1/translate"]
        })
    html_rendered = RAW_HTML_TEMPLATE.replace("__PRICE_SATS__", str(PRICE_SATS)).replace("__LIGHTNING_ADDRESS__", LIGHTNING_ADDRESS)
    return HTMLResponse(content=html_rendered)

@app.post("/v1/chat")
@app.post("/api/v1/chat")
@app.post("/chat")
async def chat_api(req: ChatRequest):
    return handle_l402_inference(req, default_mode="general")

@app.post("/v1/code")
@app.post("/api/v1/code")
async def code_api(req: ChatRequest):
    return handle_l402_inference(req, default_mode="code")

@app.post("/v1/crypto")
@app.post("/api/v1/crypto")
async def crypto_api(req: ChatRequest):
    return handle_l402_inference(req, default_mode="crypto")

@app.post("/v1/translate")
@app.post("/api/v1/translate")
async def translate_api(req: ChatRequest):
    return handle_l402_inference(req, default_mode="translate")