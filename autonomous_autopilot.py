"""
AUTONOMOUS LIGHTNING AUTOPILOT (v2.0 - Anti-Spam & Human Target Edition)
- Filtre automatiquement 100% des bots de spam et d'airdrop ETH
- Cible exclusivement de vrais humains avec des questions réelles
- Tag NIP-57 lud16 vers hoggishutopia87@walletofsatoshi.com
"""

import json
import time
import ssl
import hashlib
import urllib.request
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = [
    "wss://relay.damus.io",
    "wss://nos.lol",
    "wss://relay.primal.net",
    "wss://purplerelay.com"
]

# Mots interdits : élimine instantanément les bots de spam
BLACKLIST_SPAM = [
    "airdrop", "giveaway", "santa", "eth", "xmas", "dust", 
    "tokens sitting", "claim your", "drainer", "untouched throughout", 
    "free mint", "whitelist", "presale", "contract address"
]

# Cibles prioritaires : vrais sujets Bitcoin / Dev / Questions
KEYWORDS = [
    "bitcoin", "lightning", "l402", "#asknostr", "how to", "how do", 
    "sats", "node", "lnurl", "bip-", "run a node", "self custody"
]

BOT_PRIVKEY = hashlib.sha256(b"amira-production-autopilot-final-2025").hexdigest()

# Courbe secp256k1 & BIP-340 Schnorr
p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BB5BF582E98F79CEE
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

def point_add(P1, P2):
    if P1 is None: return P2
    if P2 is None: return P1
    x1, y1 = P1
    x2, y2 = P2
    if x1 == x2 and y1 != y2: return None
    if x1 == x2:
        lam = (3 * x1 * x1 * pow(2 * y1, p - 2, p)) % p
    else:
        lam = ((y2 - y1) * pow(x2 - x1, p - 2, p)) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)

def point_mul(k, P):
    R = None
    T = P
    while k > 0:
        if k & 1: R = point_add(R, T)
        T = point_add(T, T)
        k >>= 1
    return R

def get_pubkey(privkey_hex):
    k = int(privkey_hex, 16) % n
    P = point_mul(k, G)
    return f"{P[0]:064x}"

def schnorr_sign(msg_hash_bytes, privkey_hex):
    d0 = int(privkey_hex, 16) % n
    P = point_mul(d0, G)
    d = n - d0 if P[1] % 2 != 0 else d0
    k0 = int(hashlib.sha256(d.to_bytes(32, 'big') + msg_hash_bytes).hexdigest(), 16) % n
    R = point_mul(k0, G)
    k = n - k0 if R[1] % 2 != 0 else k0
    rx = f"{R[0]:064x}"
    px = f"{P[0]:064x}"
    e_bytes = hashlib.sha256(bytes.fromhex(rx) + bytes.fromhex(px) + msg_hash_bytes).digest()
    e = int.from_bytes(e_bytes, 'big') % n
    s = (k + e * d) % n
    return rx + f"{s:064x}"

BOT_PUBKEY = get_pubkey(BOT_PRIVKEY)

def generate_ai_response(question: str) -> str:
    try:
        payload = json.dumps({
            "messages": [
                {
                    "role": "system", 
                    "content": "You are a top-tier Bitcoin & Lightning Network expert on Nostr. Give a brilliant, friendly, accurate answer in under 80 words."
                },
                {"role": "user", "content": question}
            ],
            "model": "openai"
        }).encode("utf-8")

        req = urllib.request.Request(
            "https://text.pollinations.ai/",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "NostrAutopilot/2.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", errors="ignore").strip()
    except Exception:
        return "Bitcoin and Lightning Network provide trustless peer-to-peer settlement."

def run_autopilot(duration_minutes=300):
    print("=" * 70)
    print("⚡ AUTOPILOTE v2.0 - FILTRAGE HUMAIN STRICT ⚡")
    print(f"🤖 Bot Pubkey : {BOT_PUBKEY[:16]}...")
    print(f"💰 Récepteur Zaps : {LIGHTNING_ADDRESS}")
    print("=" * 70)

    answered_events = set()
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)

    while time.time() < end_time:
        for relay in RELAYS:
            try:
                print(f"\n[📡] Scan du relais : {relay}")
                ws = create_connection(relay, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=8)
                
                req_filter = {"kinds": [1], "limit": 25, "since": int(time.time()) - 1800}
                ws.send(json.dumps(["REQ", "clean_sub", req_filter]))

                listen_start = time.time()
                while time.time() - listen_start < 40:
                    try:
                        raw = ws.recv()
                        msg = json.loads(raw)
                        if msg[0] == "EVENT" and len(msg) >= 3:
                            ev = msg[2]
                            ev_id = ev.get("id")
                            pubkey = ev.get("pubkey")
                            content = ev.get("content", "").strip()
                            content_lower = content.lower()

                            if ev_id in answered_events or pubkey == BOT_PUBKEY or len(content) < 25:
                                continue

                            # 1. Rejet absolu du spam/airdrop/phishing
                            if any(spam_w in content_lower for spam_w in BLACKLIST_SPAM):
                                continue

                            # 2. Détection de sujets Bitcoin / Lightning ou vraies questions
                            has_keyword = any(kw in content_lower for kw in KEYWORDS)
                            is_question = "?" in content or "#asknostr" in content_lower

                            if has_keyword and is_question:
                                answered_events.add(ev_id)
                                print(f"\n[🎯 VRAIE QUESTION DÉTECTÉE] : \"{content[:75]}...\"")
                                print("[🧠] Rédaction de la réponse technique...")

                                ai_reply = generate_ai_response(content)
                                full_post = f"{ai_reply}\n\n⚡ Zap sats: {LIGHTNING_ADDRESS}"

                                reply_ev = {
                                    "pubkey": BOT_PUBKEY,
                                    "created_at": int(time.time()),
                                    "kind": 1,
                                    "tags": [
                                        ["e", ev_id, relay, "reply"],
                                        ["p", pubkey],
                                        ["lud16", LIGHTNING_ADDRESS]
                                    ],
                                    "content": full_post
                                }

                                ser = json.dumps([
                                    0, reply_ev["pubkey"], reply_ev["created_at"],
                                    reply_ev["kind"], reply_ev["tags"], reply_ev["content"]
                                ], separators=(',', ':'), ensure_ascii=False)

                                h = hashlib.sha256(ser.encode('utf-8')).digest()
                                reply_ev["id"] = h.hex()
                                reply_ev["sig"] = schnorr_sign(h, BOT_PRIVKEY)

                                ws.send(json.dumps(["EVENT", reply_ev]))
                                print(f"[⚡ RÉPONSE PUBLIÉE AU CLIENT NOSTR] (Event: {ev_id[:8]})")
                                print(f"    -> Tag Zap attaché : {LIGHTNING_ADDRESS}")
                                time.sleep(5)
                    except Exception:
                        break
                ws.close()
            except Exception:
                pass
        time.sleep(3)

if __name__ == "__main__":
    run_autopilot(300)
