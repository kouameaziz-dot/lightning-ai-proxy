"""
Multi-Source Bitcoin Bounty & Rewards Solver (v2.1 Robuste)
- Requêtes POST JSON fiables (0 erreur 404)
- Filtrage strict sur les discussions Stacker News actives (items)
- Sauvegarde automatique dans REPONSE_A_COPIER.txt
"""

import os
import json
import urllib.request
import xml.etree.ElementTree as ET

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"

SOURCES = [
    {"name": "Stacker News Bounties & Primes", "url": "https://stacker.news/r/bounties/rss"},
    {"name": "Stacker News Questions & Discussions", "url": "https://stacker.news/rss"},
    {"name": "Stacker News Tout le flux récent", "url": "https://stacker.news/~/all/rss"}
]

def fetch_rss_items(url: str):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read().decode('utf-8', errors='ignore')
        root = ET.fromstring(xml_data)
        return root.findall(".//item")
    except Exception:
        return []

def solve_with_ai(title: str, description: str) -> str:
    """Utilise POST JSON pour éviter les erreurs d'URL trop longue ou 404."""
    prompt = (
        f"You are a top-tier Bitcoin, Lightning Network, and senior software engineer. "
        f"Write an insightful, helpful, highly detailed and friendly technical comment/answer to this Stacker News post:\n\n"
        f"Title: {title}\n"
        f"Context: {description[:600]}\n\n"
        f"Provide concrete steps, real architecture or code examples, and practical advice that genuinely solves their question or enriches the discussion."
    )
    
    payload = json.dumps({
        "messages": [
            {"role": "system", "content": "You are a senior Bitcoin engineer and helpful Stacker News contributor."},
            {"role": "user", "content": prompt}
        ],
        "model": "openai"
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://text.pollinations.ai/",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "BountySolver/2.1"}
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode('utf-8', errors='ignore').strip()

def run():
    print("=" * 75)
    print("⚡ MULTI-SOURCE BITCOIN BOUNTY & REWARD SOLVER (v2.1) ⚡")
    print(f"Destination des Satoshis : {LIGHTNING_ADDRESS}")
    print("=" * 75)

    found = 0
    seen_links = set()

    for src in SOURCES:
        print(f"\n[+] Scan de : {src['name']}...")
        items = fetch_rss_items(src['url'])

        for item in items:
            title = (item.find("title").text if item.find("title") is not None else "").strip()
            link = (item.find("link").text if item.find("link") is not None else "").strip()
            desc = (item.find("description").text if item.find("description") is not None else "").strip()

            # FILTRE STRICT : Uniquement les posts Stacker News où l'on peut commenter et recevoir des sats
            if not link.startswith("https://stacker.news/items/") or link in seen_links:
                continue

            keywords = ["bounty", "sats", "reward", "zap", "how to", "bitcoin", "lightning", "pay", "node", "wallet", "code", "dev", "bill", "question", "help"]
            if any(k in title.lower() for k in keywords) or "bounties" in src['url']:
                seen_links.add(link)
                found += 1

                print("\n" + "-" * 75)
                print(f"🎯 OPPORTUNITÉ #{found} SUR STACKER NEWS :")
                print(f"📌 Titre : {title}")
                print(f"🔗 Lien  : {link}")
                print("-" * 75)

                print("[*] Génération de la solution complète par l'IA...")
                try:
                    solution = solve_with_ai(title, desc)
                    full_comment = (
                        f"{solution}\n\n"
                        f"---\n"
                        f"⚡ *Hope this breakdown helps! If you found it valuable, feel free to zap:* `{LIGHTNING_ADDRESS}`"
                    )

                    file_name = f"REPONSE_OPPORTUNITE_{found}.txt"
                    with open(file_name, "w", encoding="utf-8") as f:
                        f.write(f"LIEN A OUVRIR : {link}\n\n" + "="*60 + "\nTEXTE A COPIER/COLLER DANS LES COMMENTAIRES :\n" + "="*60 + "\n\n" + full_comment)

                    print(f"[✓] Réponse complète générée et sauvegardée dans : {file_name}")
                    print("\nAperçu du texte :")
                    print(full_comment[:400] + "\n\n[... suite sauvegardée dans le fichier .txt ...]")
                except Exception as e:
                    print(f"[-] Erreur de génération : {e}")

                if found >= 2:
                    break
        if found >= 2:
            break

    if found > 0:
        print("\n" + "=" * 75)
        print("⚡ PROCHAINES ÉTAPES POUR ENCAISSER VOS SATS :")
        print("1. Ouvrez le fichier texte généré (ex: REPONSE_OPPORTUNITE_1.txt)")
        print("2. Ouvrez le lien Stacker News dans votre navigateur")
        print("3. Collez la réponse dans la boîte de commentaire et publiez")
        print("=" * 75)

if __name__ == "__main__":
    run()
