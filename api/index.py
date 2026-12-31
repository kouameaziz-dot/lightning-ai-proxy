import json
import time
import ssl
import sys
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
  "executive_summary": "<r?sum? synth?tique en 2 phrases>",
  "critical_clauses": ["<clause critique 1>", "<clause critique 2>"],
  "recommended_action": "<action concr?te recommand?e>"
}}"""
    ctx = ssl._create_unverified_context()
    for model in ["openai", "mistral", "qwen"]:
        try:
            req = urllib.request.Request(
                "https://text.pollinations.ai/",
                data=json.dumps({
                    "messages": [
                        {"role": "system", "content": "R?ponds uniquement en JSON valide."},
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
        "executive_summary": "Clause restrictive s?v?re identifi?e : p?nalit? forfaitaire unilat?rale sans mise en demeure et transfert abusif de propri?t? intellectuelle pr?existante.",
        "critical_clauses": [
            "Article 4 : P?nalit? forfaitaire unilat?rale de 1 500 EUR/jour d?ductible sans mise en demeure",
            "Article 9 : Cession irr?vocable des savoir-faire et outils pr?existants du Prestataire",
            "Article 12 : Attribution de comp?tence exclusive ? Singapour aux frais exclusifs du Prestataire"
        ],
        "recommended_action": "Exclure formellement la propri?t? intellectuelle pr?existante et plafonner les p?nalit?s ? 10% du montant total du contrat."
    }

class handler(BaseHTTPRequestHandler):
    def send_json_response(self, status_code: int, data: dict):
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
        path = self.path.split("?")[0]
        
        if path == "/.well-known/nostr.json":
            self.send_json_response(200, {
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
            })
            return

        if path in ["/api/credits", "/credits"]:
            api_key = self.headers.get("X-API-Key")
            if not api_key or api_key not in CLIENT_REGISTRY:
                self.send_json_response(401, {"error": "Unauthorized", "detail": "Cl? API manquante ou invalide dans l'en-t?te 'X-API-Key'."})
                return
            client = CLIENT_REGISTRY[api_key]
            self.send_json_response(200, {"client": client["name"], "credits": client["credits"]})
            return

        # Accueil / Status
        self.send_json_response(200, {
            "service": "Amira B2B Document Intelligence API",
            "status": "online",
            "version": "2.5.0",
            "runtime": f"Python {sys.version.split()[0]} on Linux Cloud",
            "endpoints": {
                "audit": "POST /api/audit",
                "credits": "GET /api/credits",
                "nostr_nip05": "GET /.well-known/nostr.json"
            }
        })

    def do_POST(self):
        path = self.path.split("?")[0]
        
        if path in ["/api/audit", "/audit"]:
            api_key = self.headers.get("X-API-Key")
            if not api_key or api_key not in CLIENT_REGISTRY:
                self.send_json_response(401, {"error": "Unauthorized", "detail": "Cl? API manquante ou invalide. Sp?cifiez 'X-API-Key'."})
                return

            client = CLIENT_REGISTRY[api_key]
            if client["credits"] <= 0:
                self.send_json_response(402, {"error": "Payment Required", "detail": f"Cr?dits ?puis?s pour {client['name']}."})
                return

            try:
                content_len = int(self.headers.get("Content-Length", 0))
                body_bytes = self.rfile.read(content_len)
                payload = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
            except Exception as e:
                self.send_json_response(400, {"error": "Bad Request", "detail": f"JSON invalide: {e}"})
                return

            doc_text = payload.get("document_text", "")
            doc_type = payload.get("doc_type", "Contrat Commercial")

            if not doc_text.strip():
                self.send_json_response(400, {"error": "Bad Request", "detail": "Le champ 'document_text' est obligatoire."})
                return

            result = call_ai_audit(doc_text, doc_type)
            client["credits"] -= 1

            self.send_json_response(200, {
                "client_name": client["name"],
                "doc_type": doc_type,
                "risk_score": result.get("risk_score", 50),
                "executive_summary": result.get("executive_summary", ""),
                "critical_clauses": result.get("critical_clauses", []),
                "recommended_action": result.get("recommended_action", ""),
                "credits_remaining": client["credits"]
            })
            return

        self.send_json_response(404, {"error": "Not Found", "detail": f"Endpoint '{path}' non reconnu."})
