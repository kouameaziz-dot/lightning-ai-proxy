import json
import urllib.request
import urllib.parse
import sys

RECIPIENT_LN_ADDRESS = "hoggishutopia87@walletofsatoshi.com"

def decode_lnurl(lnurl_str: str) -> str:
    if lnurl_str.startswith("http://") or lnurl_str.startswith("https://"):
        return lnurl_str
    CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    data = lnurl_str.lower()
    if data.startswith("lnurl1"):
        data = data[6:]
    values = [CHARSET.find(c) for c in data[:-6]]
    acc, bits, ret = 0, 0, bytearray()
    for val in values:
        acc = (acc << 5) | val
        bits += 5
        while bits >= 8:
            bits -= 8
            ret.append((acc >> bits) & 0xFF)
    return ret.decode("utf-8")

def get_deposit_invoice(amount_sats: int) -> str:
    try:
        url = "https://walletofsatoshi.com/.well-known/lnurlp/hoggishutopia87"
        req = urllib.request.Request(url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        callback = data["callback"]
        millisats = amount_sats * 1000
        sep = "&" if "?" in callback else "?"
        pay_url = f"{callback}{sep}amount={millisats}&comment=faucet_claim"
        req2 = urllib.request.Request(pay_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req2, timeout=10) as resp2:
            pay_data = json.loads(resp2.read().decode())
        return pay_data.get("pr")
    except Exception as e:
        print(f"[-] Erreur generation invoice: {e}")
        return None

def claim_lnurl_withdraw(lnurl_url: str):
    try:
        raw_url = decode_lnurl(lnurl_url)
        print(f"[+] Scan LNURL-withdraw: {raw_url}")
        req = urllib.request.Request(raw_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            withdraw_meta = json.loads(resp.read().decode())
        if withdraw_meta.get("tag") != "withdrawRequest":
            print("[-] Pas un LNURL-withdraw valide.")
            return False
        k1 = withdraw_meta.get("k1")
        callback = withdraw_meta.get("callback")
        max_withdrawable_msat = withdraw_meta.get("maxWithdrawable", 1000)
        amount_sats = max_withdrawable_msat // 1000
        print(f"[+] Satoshis a reclamer: {amount_sats} sats !")
        invoice = get_deposit_invoice(amount_sats)
        if not invoice:
            return False
        sep = "&" if "?" in callback else "?"
        claim_url = f"{callback}{sep}k1={k1}&pr={invoice}"
        req_c = urllib.request.Request(claim_url, headers={"User-Agent": "FaucetSniper/1.0"})
        with urllib.request.urlopen(req_c, timeout=10) as r_c:
            res = json.loads(r_c.read().decode())
        if res.get("status") == "OK":
            print(f"[⚡⚡⚡] SUCCES ! {amount_sats} sats transferes vers {RECIPIENT_LN_ADDRESS} !")
            return True
        else:
            print(f"[-] Reponse: {res}")
            return False
    except Exception as e:
        print(f"[-] Erreur: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        claim_lnurl_withdraw(sys.argv[1])
    else:
        print("[i] Faucet Sniper pret. Usage: python faucet_sniper.py <LNURL_OU_HTTP>")
