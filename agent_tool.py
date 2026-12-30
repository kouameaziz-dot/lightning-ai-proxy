"""
⚡ Lightning AI Proxy - LangChain & Agent Tool Definition
Permet à n'importe quel agent IA autonome (LangChain / CrewAI / ElizaOS)
d'utiliser votre proxy en payant automatiquement en satoshis.
"""

from typing import Optional
import requests

class LightningAITool:
    name = "lightning_ai_proxy"
    description = "Interroge un LLM expert monétisé via Bitcoin Lightning L402 (21 satoshis/prompt)."

    def __init__(self, base_url: str = "https://lightning-ai-proxy.vercel.app"):
        self.base_url = base_url

    def run(self, prompt: str, mode: str = "general", preimage: Optional[str] = None, payment_hash: Optional[str] = None) -> dict:
        url = f"{self.base_url}/v1/chat"
        payload = {"prompt": prompt, "mode": mode}
        if preimage and payment_hash:
            payload["payment_preimage"] = preimage
            payload["payment_hash"] = payment_hash

        res = requests.post(url, json=payload, timeout=20)
        return res.json()