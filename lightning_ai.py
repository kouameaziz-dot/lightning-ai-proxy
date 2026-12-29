"""
⚡ Lightning AI Proxy - Python Client SDK
Permet aux agents autonomes et développeurs d'interroger l'IA avec micro-paiement Lightning L402.
"""

import requests
import hashlib
from typing import Optional, Dict, Any

class LightningAI:
    def __init__(self, base_url: str = "https://lightning-ai-proxy.vercel.app"):
        self.base_url = base_url.rstrip("/")

    def ask(self, prompt: str, mode: str = "general", preimage: Optional[str] = None, payment_hash: Optional[str] = None) -> Dict[str, Any]:
        """
        Interroge un des endpoints IA.
        Modes disponibles: 'general', 'code', 'crypto', 'translate'
        """
        endpoint = f"{self.base_url}/v1/{mode}" if mode in ["code", "crypto", "translate"] else f"{self.base_url}/v1/chat"
        payload = {"prompt": prompt, "mode": mode}
        
        if preimage and payment_hash:
            payload["payment_preimage"] = preimage
            payload["payment_hash"] = payment_hash

        res = requests.post(endpoint, json=payload, timeout=20)
        
        if res.status_code == 402:
            detail = res.json().get("detail", {})
            return {
                "status": "PAYMENT_REQUIRED",
                "invoice": detail.get("lightning_invoice"),
                "payment_hash": detail.get("payment_hash"),
                "recipient": detail.get("recipient"),
                "amount_sats": 21,
                "message": "Paiement de 21 satoshis requis. Fournissez la preimage à la méthode unlock()."
            }
        elif res.status_code == 200:
            return res.json()
        else:
            return {"status": "error", "code": res.status_code, "detail": res.text}

    def unlock(self, prompt: str, payment_hash: str, preimage: str, mode: str = "general") -> Dict[str, Any]:
        """Débloque la réponse de l'IA avec la preimage obtenue après paiement."""
        return self.ask(prompt=prompt, mode=mode, preimage=preimage, payment_hash=payment_hash)

if __name__ == "__main__":
    ai = LightningAI()
    print("⚡ [Test SDK] Demande de prompt IA...")
    resp = ai.ask("Explique le halving Bitcoin en 10 mots.", mode="crypto")
    print("\n📦 Réponse L402 reçue :")
    import json
    print(json.dumps(resp, indent=2))