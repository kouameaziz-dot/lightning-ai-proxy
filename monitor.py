"""
⚡ Lightning AI Proxy - Health & Availability Monitor
Vérifie la disponibilité de l'API Vercel et de la génération de factures L402.
"""

import time
import requests

PROD_URL = "https://lightning-ai-proxy.vercel.app"

def check_health():
    print(f"\n🔍 [MONITOR] Vérification de {PROD_URL} à {time.strftime('%Y-%m-%d %H:%M:%S')}...")
    
    # 1. Test GET /
    try:
        r_get = requests.get(PROD_URL, headers={"Accept": "application/json"}, timeout=10)
        if r_get.status_code == 200:
            print("  ✅ Page d'accueil & API racine : ONLINE (HTTP 200)")
        else:
            print(f"  ⚠️ Statut racine inattendu : HTTP {r_get.status_code}")
    except Exception as e:
        print(f"  ❌ Erreur d'accès racine : {e}")

    # 2. Test POST /v1/chat (Facture L402)
    try:
        r_post = requests.post(f"{PROD_URL}/v1/chat", json={"prompt": "Ping"}, timeout=15)
        if r_post.status_code == 402:
            data = r_post.json().get("detail", {})
            invoice = data.get("lightning_invoice", "")
            if invoice.startswith("lnbc"):
                print(f"  ✅ Passerelle L402 & Factures BOLT11 : OPÉRATIONNELLES ({invoice[:20]}...)")
            else:
                print("  ⚠️ Facture non reconnue.")
        else:
            print(f"  ⚠️ Statut POST inattendu : HTTP {r_post.status_code}")
    except Exception as e:
        print(f"  ❌ Erreur lors du test L402 : {e}")

if __name__ == "__main__":
    check_health()