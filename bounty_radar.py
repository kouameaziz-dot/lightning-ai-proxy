"""
⚡ Bitcoin Bounties & Paid Gigs Radar
Traque les offres de rémunération en satoshis réels (Stacker News, Nostr Bounties, GitHub).
"""

import time
import json
import urllib.request
import xml.etree.ElementTree as ET

BOUNTY_FEEDS = [
    {"name": "Stacker News (Top / Tech)", "url": "https://stacker.news/rss"},
]

def scan_stacker_news():
    print("🔍 [RADAR BOUNTIES] Analyse des opportunités rémunérées sur Stacker News...")
    try:
        req = urllib.request.Request(
            "https://stacker.news/rss",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read()
            root = ET.fromstring(xml_data)

            found = 0
            for item in root.findall("./channel/item"):
                title = item.find("title").text if item.find("title") is not None else ""
                link = item.find("link").text if item.find("link") is not None else ""
                desc = item.find("description").text if item.find("description") is not None else ""

                t_low = (title + " " + desc).lower()
                if any(k in t_low for k in ["bounty", "sats", "reward", "paying", "job", "dev"]):
                    print(f"\n🎯 [OPPORTUNITÉ DÉTECTÉE] : {title}")
                    print(f"🔗 Lien : {link}")
                    found += 1
                    if found >= 5: break
            
            if found == 0:
                print("ℹ️ Aucune annonce taguée 'bounty' sur le flux immédiat. Relancez dans 1h.")
    except Exception as e:
        print(f"⚠️ Erreur radar : {e}")

if __name__ == "__main__":
    scan_stacker_news()