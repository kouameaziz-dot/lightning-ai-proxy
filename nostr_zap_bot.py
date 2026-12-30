import json
import time
import ssl
import hashlib
import urllib.request
import urllib.parse
from websocket import create_connection

LIGHTNING_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = ["wss://relay.damus.io", "wss://nos.lol", "wss://relay.primal.net", "wss://purplerelay.com"]
KEYWORDS = ["#asknostr", "#bitcoin", "lightning network", "l402", "how to code", "#askai", "python question"]
BOT_PRIVKEY = hashlib.sha256(b"nostr-proactive-zap-bot-amira-production-2025").hexdigest()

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

def ask_free_ai(prompt: str) -> str:
    try:
        sys_p = "You are a helpful Bitcoin & Technical AI assistant on Nostr. Keep answers clear and concise (under 100 words)."
        full_query = urllib.parse.quote(f"{sys_p}\n\nQuestion: {prompt}")
        url = f"https://text.pollinations.ai/{full_query}"
        req = urllib.request.Request(url, headers={"User-Agent": "NostrZapBot/1.0"})
        with urllib.request.urlopen(req, timeout=12) as response:
            return response.read().decode('utf-8', errors='ignore').strip()
    except Exception:
        return "Bitcoin and Lightning Network provide instant micro-settlements."

def run_zap_bot(duration_seconds=60):
    print(f"[+] Nostr Zap-Bot actif avec pubkey: {BOT_PUBKEY}")
    print(f"[+] Destination Zaps: {LIGHTNING_ADDRESS}")
    answered_ids = set()
    start_time = time.time()
    for relay_url in RELAYS:
        try:
            ws = create_connection(relay_url, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=8)
            req_id = "zap_harvester_" + str(int(time.time()))
            sub_filter = {"kinds": [1], "limit": 10, "since": int(time.time()) - 3600}
            ws.send(json.dumps(["REQ", req_id, sub_filter]))
            while time.time() - start_time < duration_seconds:
                try:
                    msg = ws.recv()
                    data = json.loads(msg)
                    if data[0] == "EVENT" and len(data) >= 3:
                        event = data[2]
                        event_id = event.get("id")
                        content = event.get("content", "").lower()
                        pubkey = event.get("pubkey")
                        if event_id in answered_ids or pubkey == BOT_PUBKEY:
                            continue
                        if any(kw in content for kw in KEYWORDS) and len(content) > 15:
                            answered_ids.add(event_id)
                            ai_answer = ask_free_ai(event.get("content"))
                            reply_text = f"{ai_answer}\n\n⚡ Zap me sats: {LIGHTNING_ADDRESS}"
                            reply_event = {
                                "pubkey": BOT_PUBKEY,
                                "created_at": int(time.time()),
                                "kind": 1,
                                "tags": [["e", event_id, relay_url, "reply"], ["p", pubkey], ["lud16", LIGHTNING_ADDRESS]],
                                "content": reply_text
                            }
                            ser = json.dumps([0, reply_event["pubkey"], reply_event["created_at"], reply_event["kind"], reply_event["tags"], reply_event["content"]], separators=(',', ':'), ensure_ascii=False)
                            msg_hash = hashlib.sha256(ser.encode('utf-8')).digest()
                            reply_event["id"] = msg_hash.hex()
                            reply_event["sig"] = schnorr_sign(msg_hash, BOT_PRIVKEY)
                            ws.send(json.dumps(["EVENT", reply_event]))
                            print(f"[✓] Reponse avec tag Zap envoyee pour event {event_id[:8]} !")
                            time.sleep(3)
                except Exception:
                    break
            ws.close()
        except Exception as e:
            print(f"[-] Relais {relay_url} ignore: {e}")

if __name__ == "__main__":
    run_zap_bot(60)
