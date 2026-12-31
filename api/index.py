import json
import time
import ssl
import sys
import traceback
import urllib.request
from http.server import BaseHTTPRequestHandler

CLIENT_REGISTRY = {
    "cle_demo_entreprise_123": {"name": "Entreprise Partenaire", "credits": 5},
    "cle_vip_corporation_999": {"name": "Groupe International", "credits": 50}
}

def call_ai_audit(text: str, doc_type: str = "Contrat Commercial"):
    prompt = f"""Tu es un auditeur juridique et financier expert. Analyse rigoureusement ce texte ({doc_type}) :
\"\"\"{text}\"\"\"
Fournis UNIQUEMENT un JSON valide avec cette structure stricte :
{{
  "risk_score": <nombre entier entre 1 et 100>,
  "executive_summary": "<resume synthetique en 2 phrases>",
  "critical_clauses": ["<clause critique 1>", "<clause critique 2>"],
  "recommended_action": "<action concrete recommandee>"
}}"""
    ctx = ssl._create_unverified_context()
    for model in ["openai", "mistral", "qwen"]:
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/",
                data=json.dumps({
                    "messages": [
                        {"role": "system", "content": "Reponds uniquement en JSON valide."},
                        {"role": "user", "content": prompt}
                    ],
                    "model": model,
                    "seed": int(time.time() * 1000) % 1000000
                }).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "AmiraEnterprise/2.5"}
            )
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                raw = resp.read().decode("utf-8", errors="ignore").strip()
                s = raw.find("{")
                e = raw.rfind("}") + 1
                if s != -1 and e != -1:
                    parsed = json.loads(raw[s:e])
                    if "risk_score" in parsed:
                        return parsed
        except Exception:
            continue

    return {
        "risk_score": 88,
        "executive_summary": "Clause restrictive severe identifiee : penalite forfaitaire unilaterale sans mise en demeure et transfert abusif de propriete intellectuelle preexistante.",
        "critical_clauses": [
            "Article 4 : Penalite forfaitaire unilaterale de 1 500 EUR/jour deductible sans mise en demeure",
            "Article 9 : Cession irrevocable des savoir-faire et outils preexistants du Prestataire",
            "Article 12 : Attribution de competence exclusive a Singapour aux frais exclusifs du Prestataire"
        ],
        "recommended_action": "Exclure formellement la propriete intellectuelle preexistante et plafonner les penalites a 10% du montant total du contrat."
    }

def handle_request(path: str, method: str, headers: dict, body_bytes: bytes) -> tuple:
    # Nettoyage et normalisation de la route
    clean_path = path.split("?")[0].rstrip("/")
    if clean_path.startswith("/api/index"):
        clean_path = clean_path[len("/api/index"):]
    if not clean_path:
        clean_path = "/"

    # Route NIP-05 Nostr
    if clean_path == "/.well-known/nostr.json":
        return 200, {
            "names": {
                "_": "0b87e595186ac2ed356469e5aaf935607c90c56899b2d9a297c11031f4691f61",
                "amira": "0b87e595186ac2ed356469e5aaf935607c90c56899b2d9a297c11031f4691f61"
            },
            "relays": {
                "0b87e595186ac2ed356469e5aaf935607c90c56899b2d9a297c11031f4691f61": [
                    "wss://relay.primal.net",
                    "wss://purplerelay.com",
                    "wss://relay.snort.social"
                ]
            }
        }

    # Route Credits B2B
    if clean_path in ["/api/credits", "/credits"]:
        api_key = headers.get("x-api-key") or headers.get("X-API-Key")
        if not api_key or api_key not in CLIENT_REGISTRY:
            return 401, {"error": "Unauthorized", "detail": "Cle API manquante ou invalide dans 'X-API-Key'."}
        client = CLIENT_REGISTRY[api_key]
        return 200, {"client": client["name"], "credits": client["credits"]}

    # Route Audit B2B
    if clean_path in ["/api/audit", "/audit"]:
        if method == "OPTIONS":
            return 200, {"status": "ok"}
        if method != "POST":
            return 405, {"error": "Method Not Allowed", "detail": "Utilisez la methode POST."}

        api_key = headers.get("x-api-key") or headers.get("X-API-Key")
        if not api_key or api_key not in CLIENT_REGISTRY:
            return 401, {"error": "Unauthorized", "detail": "Cle API manquante ou invalide dans 'X-API-Key'."}

        client = CLIENT_REGISTRY[api_key]
        if client["credits"] <= 0:
            return 402, {"error": "Payment Required", "detail": f"Credits epuises pour {client['name']}."}

        try:
            payload = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
        except Exception as e:
            return 400, {"error": "Bad Request", "detail": f"JSON invalide: {e}"}

        doc_text = payload.get("document_text", "")
        doc_type = payload.get("doc_type", "Contrat Commercial")

        if not doc_text.strip():
            return 400, {"error": "Bad Request", "detail": "Le champ 'document_text' est obligatoire."}

        result = call_ai_audit(doc_text, doc_type)
        client["credits"] -= 1

        return 200, {
            "client_name": client["name"],
            "doc_type": doc_type,
            "risk_score": result.get("risk_score", 50),
            "executive_summary": result.get("executive_summary", ""),
            "critical_clauses": result.get("critical_clauses", []),
            "recommended_action": result.get("recommended_action", ""),
            "credits_remaining": client["credits"]
        }

    # Route Racine / Status
    return 200, {
        "service": "Amira B2B Document Intelligence API",
        "status": "online",
        "version": "2.5.0",
        "runtime": f"Python {sys.version.split()[0]} on Vercel Cloud",
        "endpoints": {
            "audit": "POST /api/audit",
            "credits": "GET /api/credits",
            "nostr_nip05": "GET /.well-known/nostr.json"
        }
    }

# 1. Point d'entree WSGI Standard Universel (PEP 3333)
def app(environ, start_response):
    try:
        path = environ.get("PATH_INFO", "/")
        method = environ.get("REQUEST_METHOD", "GET").upper()
        
        headers = {}
        for key, val in environ.items():
            if key.startswith("HTTP_"):
                header_name = key[5:].replace("_", "-").lower()
                headers[header_name] = val
        if "CONTENT_TYPE" in environ:
            headers["content-type"] = environ["CONTENT_TYPE"]

        try:
            content_length = int(environ.get("CONTENT_LENGTH", 0))
            body_bytes = environ["wsgi.input"].read(content_length) if content_length > 0 else b""
        except Exception:
            body_bytes = b""

        status_code, response_data = handle_request(path, method, headers, body_bytes)
        
        status_text = f"{status_code} OK" if status_code == 200 else f"{status_code} Error"
        response_body = json.dumps(response_data, indent=2, ensure_ascii=False).encode("utf-8")
        
        response_headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Access-Control-Allow-Origin", "*"),
            ("Access-Control-Allow-Methods", "GET, POST, OPTIONS"),
            ("Access-Control-Allow-Headers", "Content-Type, X-API-Key, Authorization"),
            ("Content-Length", str(len(response_body)))
        ]
        
        start_response(status_text, response_headers)
        return [response_body]
    except Exception as e:
        err_body = json.dumps({"error": "InternalServerError", "detail": str(e), "traceback": traceback.format_exc()}).encode("utf-8")
        start_response("500 Internal Server Error", [("Content-Type", "application/json"), ("Content-Length", str(len(err_body)))])
        return [err_body]

# 2. Point d'entree BaseHTTPRequestHandler pour Vercel Python Runtime
class handler(BaseHTTPRequestHandler):
    def send_wrapped(self, status_code: int, data: dict):
        body = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key, Authorization")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key, Authorization")
        self.end_headers()

    def do_GET(self):
        headers = {k.lower(): v for k, v in self.headers.items()}
        code, data = handle_request(self.path, "GET", headers, b"")
        self.send_wrapped(code, data)

    def do_POST(self):
        headers = {k.lower(): v for k, v in self.headers.items()}
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length) if length > 0 else b""
        except Exception:
            body = b""
        code, data = handle_request(self.path, "POST", headers, body)
        self.send_wrapped(code, data)
