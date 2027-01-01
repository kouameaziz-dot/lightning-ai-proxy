# Implementation de reference officielle BIP-0340 (Pieter Wuille)
import hashlib

p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BB5BF5670D9430E2F
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798, 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

def point_add(P1, P2):
    if P1 is None: return P2
    if P2 is None: return P1
    if P1[0] == P2[0] and P1[1] != P2[1]: return None
    if P1[0] == P2[0]:
        lam = (3 * P1[0] * P1[0] * pow(2 * P1[1], p - 2, p)) % p
    else:
        lam = ((P2[1] - P1[1]) * pow(P2[0] - P1[0], p - 2, p)) % p
    x3 = (lam * lam - P1[0] - P2[0]) % p
    return (x3, (lam * (P1[0] - x3) - P1[1]) % p)

def point_mul(P, d):
    R = None
    for i in range(256):
        if (d >> i) & 1:
            R = point_add(R, P)
        P = point_add(P, P)
    return R

def bytes_from_int(x):
    return x.to_bytes(32, byteorder="big")

def bytes_from_point(P):
    return bytes_from_int(P[0])

def xor_bytes(b0, b1):
    return bytes(x ^ y for (x, y) in zip(b0, b1))

def tagged_hash(tag, msg):
    tag_hash = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(tag_hash + tag_hash + msg).digest()

def pubkey_gen(seckey):
    d0 = int.from_bytes(seckey, 'big')
    if not (1 <= d0 <= n - 1):
        raise ValueError('Secret key hors limites')
    P = point_mul(G, d0)
    assert P is not None
    return bytes_from_point(P)

def schnorr_sign(msg, seckey, aux_rand):
    d0 = int.from_bytes(seckey, 'big')
    if not (1 <= d0 <= n - 1):
        raise ValueError('Secret key hors limites')
    if len(aux_rand) != 32:
        raise ValueError('aux_rand doit faire 32 octets')
    P = point_mul(G, d0)
    assert P is not None
    d = d0 if P[1] % 2 == 0 else n - d0
    t = xor_bytes(bytes_from_int(d), tagged_hash("BIP0340/aux", aux_rand))
    rand = tagged_hash("BIP0340/nonce", t + bytes_from_point(P) + msg)
    k0 = int.from_bytes(rand, 'big') % n
    if k0 == 0:
        raise RuntimeError('k0 est 0')
    R = point_mul(G, k0)
    assert R is not None
    k = k0 if R[1] % 2 == 0 else n - k0
    e = int.from_bytes(tagged_hash("BIP0340/challenge", bytes_from_point(R) + bytes_from_point(P) + msg), 'big') % n
    sig = bytes_from_point(R) + bytes_from_int((k + e * d) % n)
    return sig
