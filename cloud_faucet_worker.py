"""
Cloud Faucet & Voucher Auto-Sniper
Scanne les relais Nostr en direct a la recherche de bons d'achat LNURL-withdraw publics
et les reclame automatiquement pour hoggishutopia87@walletofsatoshi.com.
"""
import json
import time
import ssl
import re
import urllib.request
import urllib.parse
from websocket import create_connection

RECIPIENT_LN_ADDRESS = "hoggishutopia87@walletofsatoshi.com"
RELAYS = ["wss://relay.damus.io", "wss://nos.lol", "wss://relay.primal.net"]

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

def decode_lnurl(data_str: str) -> str:
    if data_str.startswith("http://") or data_str.startswith("https://"):
        return data_str
    s = data_str.lower()
    if s.startswith("lightning:"):
        s = s[10:]
    if s.startswith("lnurl1"):
        s = s[6:]
    values = [CHARSET.find(c) for c in s[:-6]]
    if any(v == -1 for v in values):
        return ""
    acc, bits, ret = 0, 0, bytearray()
    for val in values:
        acc = (acc << 5) | val
        bits += 5
        while bits >= 8:
            bits -= 8
            ret.append((acc >> bits) & 0xFF)
    return ret.decode("utf-8", errors="ignore")

def get_deposit_invoice(amount_sats: int) -> str:
    try:
        url = "https://walletofsatoshi.com/.well-known/lnurlp/hoggishutopia87"
        req = urllib.request.Request(url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())
        callback = data["callback"]
        millisats = max(amount_sats * 1000, 1000)
        sep = "&" if "?" in callback else "?"
        pay_url = f"{callback}{sep}amount={millisats}&comment=auto_sniper_claim"
        req2 = urllib.request.Request(pay_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req2, timeout=8) as resp2:
            return json.loads(resp2.read().decode()).get("pr")
    except Exception:
        return None

def claim_withdraw(endpoint_url: str):
    try:
        req = urllib.request.Request(endpoint_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            meta = json.loads(resp.read().decode())
        if meta.get("tag") != "withdrawRequest":
            return
        k1 = meta.get("k1")
        callback = meta.get("callback")
        amount_sats = meta.get("maxWithdrawable", 1000) // 1000
        invoice = get_deposit_invoice(amount_sats)
        if not invoice:
            return
        sep = "&" if "?" in callback else "?"
        claim_url = f"{callback}{sep}k1={k1}&pr={invoice}"
        req_c = urllib.request.Request(claim_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req_c, timeout=8) as r_c:
            res = json.loads(r_c.read().decode())
            if res.get("status") == "OK":
                print(f"[⚡⚡⚡] SATOSHIS CAPTURES: {amount_sats} sats directement sur votre wallet !")
    except Exception:
        pass

def scan_for_vouchers(duration=45):
    print("[+] Scan des coupons LNURL-withdraw publics en cours...")
    start = time.time()
    lnurl_regex = re.compile(r'(lnurl1[a-z0-9]+)', re.IGNORECASE)
    for r in RELAYS:
        try:
            ws = create_connection(r, sslopt={"cert_reqs": ssl.CERT_NONE}, timeout=6)
            ws.send(json.dumps(["REQ", "sniper", {"kinds": [1], "limit": 25}]))
            while time.time() - start < duration:
                try:
                    msg = ws.recv()
                    data = json.loads(msg)
                    if data[0] == "EVENT":
                        text = data[2].get("content", "")
                        matches = lnurl_regex.findall(text)
                        for m in matches:
                            decoded = decode_lnurl(m)
                            if "withdraw" in decoded.lower():
                                print(f"[+] Coupon detecte : {decoded[:40]}...")
                                claim_withdraw(decoded)
                except Exception:
                    break
            ws.close()
        except Exception:
            pass

if __name__ == "__main__":
    scan_for_vouchers(45)
