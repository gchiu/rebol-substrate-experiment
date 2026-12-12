"""Independent Firebird SRP256 reference and fixed ChaCha vectors.

The SRP formulas are the published Firebird ones (srp.cpp): SHA-1 for
k/x/u/K, SHA-256 for M1, minimal big-endian magnitude bytes, and the
modPow(H(N), H(g), N) quirk.  This Python implementation shares no code with
the C host.  ChaCha vectors were generated with Node/OpenSSL's ChaCha20 using
the IV mapping in node-firebird's socket.ts (12-byte nonce + 32-bit counter,
or 8-byte nonce + 64-bit counter).
"""
import hashlib

N = int(
    "E67D2E994B2F900C3F41F08F5BB2627ED0D49EE1FE767A52EFCD565C"
    "D6E768812C3E1E9CE8F0A8BEA6CB13CD29DDEBF7A96D4A93B55D488D"
    "F099A15C89DCB0640738EB2CBDD9A8F7BAB561AB1B0DC1C6CDABF303"
    "264A08D1BCA932D1F1EE428B619D970F342ABA9A65793B8B2F041AE5"
    "364350C16F735F56ECBCA87BD57B29E7", 16)
G = 2
SALT = "02E268803000000079A478A700000002D1A6979000000026E1601C000000054F"
USER = "SYSDBA"
PASSWORD = "masterkey"


def bmin(x):
    return x.to_bytes((x.bit_length() + 7) // 8, "big")


def h1(b):
    return hashlib.sha1(b).digest()


def h256(b):
    return hashlib.sha256(b).digest()


def k_multiplier():
    nb, gb = bmin(N), bmin(G)
    return int.from_bytes(h1(nb + b"\0" * (len(nb) - len(gb)) + gb), "big")


def fixed_a():
    return int.from_bytes(hashlib.sha256(b"glon-a").digest() * 4, "big") % N


def fixed_b():
    return int.from_bytes(hashlib.sha256(b"glon-b").digest() * 4, "big") % N


def fb_upper(name):
    simple = all((c.isascii() and (c.isalnum() or c in "_$")) for c in name)
    if name and name[0].isdigit():
        simple = False
    return name.upper() if simple else name


def vectors(user=USER, password=PASSWORD, salt=SALT):
    k = k_multiplier()
    a, b = fixed_a(), fixed_b()
    A = pow(G, a, N)
    uu = fb_upper(user)
    x = int.from_bytes(h1(salt.encode() + h1((uu + ":" + password).encode())), "big")
    v = pow(G, x, N)
    B = (k * v + pow(G, b, N)) % N
    u = int.from_bytes(h1(bmin(A) + bmin(B)), "big")
    S = pow((B - k * pow(G, x, N)) % N, (a + u * x) % N, N)
    K = h1(bmin(S))
    n3 = pow(int.from_bytes(h1(bmin(N)), "big"),
             int.from_bytes(h1(bmin(G)), "big"), N)
    n4 = int.from_bytes(h1(uu.encode()), "big")
    m1 = h256(bmin(n3) + bmin(n4) + salt.encode() + bmin(A) + bmin(B) + K)
    return {
        "k": k,
        "a_hex": format(a, "x"),
        "A_hex": format(A, "x"),
        "B_hex": format(B, "x"),
        "K_hex": K.hex(),
        "M1_hex": m1.hex(),
    }


# ChaCha20(key=SHA256(K), 12-byte nonce 000102..0b, counter 0)
SESSION_IV = "000102030405060708090a0b00000000"
SESSION_PT = "glon-firebird"
SESSION_CT = "412792f6fbbd497d818da8e07f"

# RFC 8439 section 2.4.2, key 00..1f, 12-byte nonce 000000000000004a00000000.
RFC_KEY = "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f"
RFC_PT = ("Ladies and Gentlemen of the class of '99: If I could offer you "
          "only one tip for the future, sunscreen would be it.")
RFC_CT_1 = (
    "6e2e359a2568f98041ba0728dd0d6981e97e7aec1d4360c20a27afccfd9fae0b"
    "f91b65c5524733ab8f593dabcd62b3571639d624e65152ab8f530c359f0861d8"
    "07ca0dbf500d6a6156a38e088a22b65e52bc514d16ccf806818ce91ab7793736"
    "5af90bbf74a35be6b40b8eedf2785e42874d")
RFC_IV = "000000000000004a0000000000000000"

# ChaCha64: key 00..1f, 8-byte nonce 000000000000004a.
C64_IV = "000000000000004a"
C64_CT_0 = (
    "2c30515765afef307f705fb7f21deea1cd6e384dd0455ba0c238ad150a7bf198"
    "249a9cbe4e56b3470cb5dadc01c53f9c9cb206a68ec57f943544dd49f55f0b41"
    "3f14774de2afc49dddad1afcef4024d28a0b00383510cd842ca05ed47e2fb21a"
    "ea4a0a7b168f3c766c21b45ff26563d7a6e5")
C64_CT_1 = (
    "1d196a04e8b281dcc7a04a9bec41229e9b0e0076730adfd12aad17d46e36bd1a"
    "fa18007858887220236d9919b04963ddbdbe99369014e9b9d098401ab29935e3"
    "22f8bfa4e9e84633c73edbd5134eb765cb6aec52bc0c592eb9fd956250a040af"
    "30cb70061e0d47d105add4c175b876488165")

if __name__ == "__main__":
    import json
    print(json.dumps(vectors(), indent=2))
