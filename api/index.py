import os
import hashlib
import requests
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from openai import OpenAI

app = FastAPI(
    title="Lightning AI Proxy - Real Satoshis Gateway",
    description="Passerelle IA L402 monétisée sur le réseau Bitcoin Lightning (Pay-per-Prompt).",
    version="1.0.0",
    docs_url="/docs",
    openapi_url="/openapi.json"
)

LIGHTNING_ADDRESS = os.getenv("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
PRICE_SATS = int(os.getenv("PRICE_SATS", "21"))

AI_CLIENT = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY.strip() if OPENROUTER_API_KEY else "dummy_key",
)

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
            raise Exception("Serveur Wallet of Satoshi inaccessible.")
        callback = r1.json().get("callback")
        if not callback:
            raise Exception("Protocole LNURL invalide.")
        amount_msats = amount_sats * 1000
        r2 = requests.get(f"{callback}?amount={amount_msats}", timeout=10)
        if r2.status_code != 200:
            raise Exception("Échec de création de la facture.")
        invoice_pr = r2.json().get("pr")
        if not invoice_pr:
            raise Exception("Facture introuvable dans la réponse.")
        payment_hash = extract_payment_hash_pure_python(invoice_pr)
        if not payment_hash:
            raise Exception("Impossible de décoder le payment_hash.")
        return invoice_pr, payment_hash
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur passerelle Lightning : {str(e)}")

def get_live_free_models():
    try:
        res = requests.get("https://openrouter.ai/api/v1/models")
        if res.status_code == 200:
            all_models = res.json().get("data", [])
            free_slugs = [m["id"] for m in all_models if m["id"].endswith(":free")]
            if free_slugs:
                return free_slugs[:5]
    except Exception:
        pass
    return ["meta-llama/llama-3.2-3b-instruct:free", "google/gemini-2.0-flash-exp:free"]

class ChatRequest(BaseModel):
    prompt: str = "Test"
    payment_hash: str = None
    payment_preimage: str = None

def execute_chat_logic(req: ChatRequest):
    if not req.payment_preimage:
        real_invoice, payment_hash = generate_real_lightning_invoice(PRICE_SATS)
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "status": "PAYMENT_REQUIRED",
                "message": f"Paiement réel de {PRICE_SATS} satoshis requis pour votre Wallet of Satoshi.",
                "recipient": LIGHTNING_ADDRESS,
                "payment_hash": payment_hash,
                "lightning_invoice": real_invoice,
                "instruction": "Payez cette facture. Fournissez ensuite la 'payment_preimage' pour débloquer l'accès."
            }
        )
    if not req.payment_hash:
        raise HTTPException(status_code=400, detail="Le payment_hash d'origine est requis.")
    calculated_hash = hashlib.sha256(bytes.fromhex(req.payment_preimage.strip())).hexdigest()
    if calculated_hash.lower() != req.payment_hash.strip().lower():
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Preuve de paiement (preimage) invalide ! Les satoshis n'ont pas été reçus."
        )
    live_models = get_live_free_models()
    last_error = None
    for model_name in live_models:
        try:
            completion = AI_CLIENT.chat.completions.create(
                extra_headers={"HTTP-Referer": "https://vercel.app"},
                model=model_name,
                messages=[
                    {"role": "system", "content": "Tu es un assistant expert, concis et direct."},
                    {"role": "user", "content": req.prompt}
                ],
                max_tokens=400
            )
            msg = completion.choices[0].message
            reply_text = getattr(msg, "content", None) or getattr(msg, "reasoning", None) or ""
            if not reply_text.strip():
                continue
            return {
                "status": "success",
                "satoshis_received": PRICE_SATS,
                "destination_wallet": LIGHTNING_ADDRESS,
                "model_used": model_name,
                "response": reply_text.strip()
            }
        except Exception as err:
            last_error = err
            continue
    raise HTTPException(status_code=500, detail=f"Erreur d'inférence OpenRouter: {str(last_error)}")

@app.get("/")
@app.get("/api")
@app.get("/api/index")
@app.get("/{full_path:path}")
def home_endpoint(full_path: str = ""):
    return {
        "service": "Lightning AI Proxy - L402 Gateway",
        "status": "ONLINE ⚡",
        "network": "Bitcoin Lightning Network",
        "price": f"{PRICE_SATS} satoshis / prompt",
        "destination_wallet": LIGHTNING_ADDRESS,
        "interactive_docs": "/docs",
        "api_endpoint": "POST /v1/chat"
    }

@app.post("/")
@app.post("/api")
@app.post("/api/index")
@app.post("/v1/chat")
@app.post("/api/v1/chat")
@app.post("/{full_path:path}")
def chat_endpoint(req: ChatRequest, full_path: str = ""):
    return execute_chat_logic(req)
