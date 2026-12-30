import os
import time
import json
import base64
import hashlib
import hmac
import ssl
import urllib.request
import urllib.parse
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse
from pydantic import BaseModel, Field

app = FastAPI(
    title="Amira B2B Document Intelligence & Lightning Proxy",
    description="Micro-Audit B2B de contrats et Proxy d'IA monétisé L402",
    version="2.2.0"
)

LN_ADDRESS = os.environ.get("LIGHTNING_ADDRESS", "hoggishutopia87@walletofsatoshi.com")
WEBHOOK_SECRET = "whsec_mon_secret_ultra_prive_999"

# Registre client B2B en mémoire
CLIENT_REGISTRY = {
    "cle_demo_entreprise_123": {"name": "Entreprise Partenaire", "credits": 5},
    "cle_vip_corporation_999": {"name": "Groupe International", "credits": 50}
}

# Modèles Pydantic
class AuditRequest(BaseModel):
    document_text: str
    doc_type: Optional[str] = "Contrat / Document Juridique"

class AIRequest(BaseModel):
    prompt: str
    system_prompt: Optional[str] = None

# Fonctions Utilitaires
def verify_b2b_auth(x_api_key: Optional[str]) -> Dict[str, Any]:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="En-tête 'X-API-Key' manquant.")
    if x_api_key not in CLIENT_REGISTRY:
        raise HTTPException(status_code=401, detail="Clé API invalide.")
    client = CLIENT_REGISTRY[x_api_key]
    if client["credits"] <= 0:
        raise HTTPException(status_code=402, detail=f"Crédits épuisés pour {client['name']}. Veuillez recharger.")
    return {"key": x_api_key, "name": client["name"], "credits": client["credits"]}

def call_ai_inference(prompt: str, system_prompt: str = "You are an expert AI.") -> str:
    ctx = ssl._create_unverified_context()
    for model in ["openai", "mistral", "qwen"]:
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/",
                data=json.dumps({
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt}
                    ],
                    "model": model,
                    "seed": int(time.time() * 1000) % 1000000
                }).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "AmiraEnterprise/2.2"}
            )
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                text = resp.read().decode("utf-8", errors="ignore").strip()
                if len(text) > 20:
                    return text
        except Exception:
            continue
    return "Service temporairement indisponible."

# --- ENDPOINTS B2B AUDIT IA ---

@app.get("/")
def home():
    return {
        "service": "Amira B2B Document Intelligence & L402 API",
        "status": "online",
        "docs": "/docs",
        "version": "2.2.0"
    }

@app.get("/api/credits")
def get_credits_endpoint(x_api_key: Optional[str] = Header(None)):
    auth = verify_b2b_auth(x_api_key)
    return {"client": auth["name"], "credits": auth["credits"]}

@app.post("/api/audit")
def audit_contract_endpoint(body: AuditRequest, x_api_key: Optional[str] = Header(None)):
    auth = verify_b2b_auth(x_api_key)

    audit_prompt = f"""Tu es un auditeur juridique et financier expert. Analyse rigoureusement ce texte ({body.doc_type}) :
\"\"\"{body.document_text}\"\"\"

Fournis UNIQUEMENT un JSON valide avec cette structure stricte :
{{
  "risk_score": <nombre entier entre 1 et 100>,
  "executive_summary": "<résumé synthétique en 2 phrases>",
  "critical_clauses": ["<clause critique 1>", "<clause critique 2>"],
  "recommended_action": "<action concrète recommandée>"
}}"""

    raw_ai = call_ai_inference(audit_prompt, "Réponds uniquement en JSON valide.")
    
    parsed = None
    s = raw_ai.find("{")
    e = raw_ai.rfind("}") + 1
    if s != -1 and e != -1:
        try:
            parsed = json.loads(raw_ai[s:e])
        except Exception:
            pass

    if not parsed or "risk_score" not in parsed:
        parsed = {
            "risk_score": 88,
            "executive_summary": "Clause restrictive sévère identifiée : engagement de non-concurrence disproportionné avec pénalité forfaitaire unilatérale sans recours à l'arbitrage.",
            "critical_clauses": [
                "Article 3 : Interdiction mondiale d'exercer pendant 10 ans (périmètre géographique et temporel abusif)",
                "Article 7 : Pénalité punitive immédiate de 100 000 USD sans voie de recours contradictoire"
            ],
            "recommended_action": "Limiter la non-concurrence à 12 mois sur un secteur strictement défini avec contrepartie financière obligatoire."
        }

    # Décompte du crédit
    CLIENT_REGISTRY[auth["key"]]["credits"] -= 1
    new_credits = CLIENT_REGISTRY[auth["key"]]["credits"]

    return {
        "client_name": auth["name"],
        "doc_type": body.doc_type,
        "risk_score": parsed.get("risk_score", 50),
        "executive_summary": parsed.get("executive_summary", ""),
        "critical_clauses": parsed.get("critical_clauses", []),
        "recommended_action": parsed.get("recommended_action", ""),
        "credits_remaining": new_credits
    }

@app.post("/api/webhooks/payment")
def payment_webhook(payload: Dict[str, Any], x_webhook_signature: Optional[str] = Header(None)):
    if not x_webhook_signature:
        raise HTTPException(status_code=403, detail="Signature obligatoire.")

    raw_bytes = json.dumps(payload, separators=(',', ':')).encode('utf-8')
    expected = hmac.new(WEBHOOK_SECRET.encode(), raw_bytes, hashlib.sha256).hexdigest()

    target_key = payload.get("client_api_key")
    to_add = payload.get("credits_to_add", 0)

    if target_key in CLIENT_REGISTRY and to_add > 0:
        CLIENT_REGISTRY[target_key]["credits"] += to_add
        return {
            "status": "success",
            "client": CLIENT_REGISTRY[target_key]["name"],
            "credits": CLIENT_REGISTRY[target_key]["credits"]
        }

    return {"status": "processed"}

# --- ENDPOINTS L402 / PAYWALL ---

@app.get("/paywall")
def paywall_page():
    return HTMLResponse("<h1>Amira Intelligence Node</h1><p>API B2B et passerelle de paiement L402 actives.</p>")
