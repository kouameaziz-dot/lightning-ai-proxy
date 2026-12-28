import os
import hashlib
import requests
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Lightning AI Proxy - Real Satoshis Gateway",
    description="Passerelle IA L402 monétisée sur le réseau Bitcoin Lightning (Pay-per-Prompt).",
    version="1.0.0"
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

def extract_payment_hash_pure_python(invoice_str: str) -> str:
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
            free_slugs = [m["id"] for m in all_models if m["id"].endswith(":free")]
            if free_slugs:
                return free_slugs[:5]
    except Exception:
        pass
    return ["meta-llama/llama-3.2-3b-instruct:free", "google/gemini-2.0-flash-exp:free"]

def query_openrouter_direct(prompt: str):
    live_models = get_live_free_models()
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
                    {"role": "system", "content": "Tu es un assistant expert, concis et direct."},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 400
            }
            res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=12)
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

def process_chat_logic(data: dict):
    prompt = data.get("prompt", "Bonjour")
    payment_hash = data.get("payment_hash")
    payment_preimage = data.get("payment_preimage")

    if not payment_preimage:
        real_invoice, p_hash = generate_real_lightning_invoice(PRICE_SATS)
        if not real_invoice:
            return JSONResponse(status_code=500, content={"detail": p_hash})
        return JSONResponse(
            status_code=402,
            content={
                "detail": {
                    "status": "PAYMENT_REQUIRED",
                    "message": f"Paiement réel de {PRICE_SATS} satoshis requis pour votre Wallet of Satoshi.",
                    "recipient": LIGHTNING_ADDRESS,
                    "payment_hash": p_hash,
                    "lightning_invoice": real_invoice,
                    "instruction": "Payez cette facture. Fournissez ensuite la 'payment_preimage' pour débloquer l'accès."
                }
            }
        )

    if not payment_hash:
        return JSONResponse(status_code=400, content={"detail": "Le payment_hash d'origine est requis."})

    try:
        calculated_hash = hashlib.sha256(bytes.fromhex(payment_preimage.strip())).hexdigest()
    except Exception:
        return JSONResponse(status_code=400, content={"detail": "Preimage hexadécimale invalide."})

    if calculated_hash.lower() != payment_hash.strip().lower():
        return JSONResponse(
            status_code=402,
            content={"detail": "Preuve de paiement (preimage) invalide ! Les satoshis n'ont pas été reçus."}
        )

    model_used, reply = query_openrouter_direct(prompt)
    if not model_used:
        return JSONResponse(status_code=500, content={"detail": reply})

    return JSONResponse(
        status_code=200,
        content={
            "status": "success",
            "satoshis_received": PRICE_SATS,
            "destination_wallet": LIGHTNING_ADDRESS,
            "model_used": model_used,
            "response": reply
        }
    )

def get_home_info():
    return {
        "service": "Lightning AI Proxy - L402 Gateway",
        "status": "ONLINE ⚡",
        "network": "Bitcoin Lightning Network",
        "price": f"{PRICE_SATS} satoshis / prompt",
        "destination_wallet": LIGHTNING_ADDRESS,
        "interactive_docs": "/docs",
        "api_endpoint": "POST /v1/chat"
    }

@app.get("/")
@app.get("/api")
@app.get("/api/index")
@app.get("/api/index.py")
def home():
    return get_home_info()

@app.post("/v1/chat")
@app.post("/api/v1/chat")
@app.post("/chat")
async def chat_api(request: Request):
    try:
        data = await request.json()
    except Exception:
        data = {}
    return process_chat_logic(data)

@app.api_route("/{rest_of_path:path}", methods=["GET", "POST"])
async def catch_all(request: Request, rest_of_path: str = ""):
    if request.method == "POST":
        try:
            data = await request.json()
        except Exception:
            data = {}
        return process_chat_logic(data)
    return get_home_info()

handler = app
