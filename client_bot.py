import time
import requests

# ==========================================================
# CONFIGURATION DU CLIENT
# ==========================================================
# Remplacez par votre URL Cloudflare publique actuelle (sans slash à la fin)
API_BASE_URL = "https://oldest-montreal-pair-already.trycloudflare.com"

PROMPT_TEXT = "Donne-moi 3 idées de business automatisés sur Internet en 3 puces."


def call_lightning_ai(prompt: str):
    """
    Consomme l'API L402 de bout en bout :
    Requête -> Réception Facture (402) -> Paiement -> Déblocage (200)
    """
    endpoint = f"{API_BASE_URL}/v1/chat"
    
    print(f"\n[1/4] 🤖 Envoi de la requête au serveur : '{prompt}'")
    
    # --- ÉTAPE 1 : Premier appel sans paiement ---
    response = requests.post(endpoint, json={"prompt": prompt})
    
    # Si le serveur répond 402 : Le péage fonctionne !
    if response.status_code == 402:
        data = response.json().get("detail", {})
        payment_hash = data.get("payment_hash")
        bolt11_invoice = data.get("lightning_invoice")
        amount = data.get("message")
        recipient = data.get("recipient")

        print("\n[2/4] ⚡ PÉAGE DÉCLENCHÉ (HTTP 402) !")
        print(f"       Montant requis : {amount}")
        print(f"       Destinataire    : {recipient}")
        print(f"       Payment Hash    : {payment_hash}")
        print(f"\n--- FACTURE BOLT11 À PAYER ---\n{bolt11_invoice}\n-------------------------------")

        # --- ÉTAPE 2 : Exécution du paiement Lightning ---
        # Note d'ingénierie : Un bot complètement autonome est branché à un portefeuille 
        # programmatique (ex: via Nostr Wallet Connect (NWC), LNbits ou LND) qui règle 
        # la facture automatiquement en tâche de fond en moins de 500 ms.
        
        print("\n[3/4] ⏳ En attente de paiement sur le réseau Lightning...")
        print("       (Scannez la facture avec un wallet ou collez la 'preimage' reçue)")
        
        preimage = input("\n👉 Entrez la 'payment_preimage' de validation : ").strip()

        # --- ÉTAPE 3 : Renvoyer la preuve pour débloquer l'accès ---
        print("\n[4/4] 🔓 Envoi de la preuve cryptographique au serveur...")
        unlock_payload = {
            "prompt": prompt,
            "payment_hash": payment_hash,
            "payment_preimage": preimage
        }
        
        final_res = requests.post(endpoint, json=unlock_payload)
        
        if final_res.status_code == 200:
            result = final_res.json()
            print("\n" + "=" * 60)
            print("✅ SUCCÈS - SERVICE LIVRÉ PAR L'IA !")
            print(f"Satoshis encaissés : {result.get('satoshis_received')}")
            print(f"Portefeuille crédité : {result.get('destination_wallet')}")
            print(f"Modèle utilisé       : {result.get('model_used')}")
            print("=" * 60)
            print("\nRéponse de l'IA :\n")
            print(result.get("response"))
            print("\n" + "=" * 60)
        else:
            print(f"❌ Échec de déverrouillage : {final_res.status_code} - {final_res.text}")

    elif response.status_code == 200:
        print("✅ Réponse reçue directement (sans péage).")
    else:
        print(f"❌ Erreur inattendue : {response.status_code} - {response.text}")


if __name__ == "__main__":
    call_lightning_ai(PROMPT_TEXT)