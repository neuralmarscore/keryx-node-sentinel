# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Checks that an update was really released by the maintainer.

Every release carries SHA256SUMS (checksums of all its downloads) and SHA256SUMS.sig, an Ed25519 signature of that
file. The signature is made offline on the maintainer's computer with a private key that never goes to GitHub.
The matching public key is built into this program (RELEASE_KEY below), so a hacked GitHub account alone cannot
ship a working update: it would also need that private key.

The Ed25519 check is plain Python (RFC 8032, section 6) so the program needs no extra package for it.
It only verifies, it never signs, and it handles public data only."""
import base64
import hashlib

# public key of the release signing key (the same one the Keryx Mining OS uses, bin/release-signing.pub there)
RELEASE_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEA3IqaTZOUtVC+nwmFiFR3tLJhyikhoytiwKxeegiFIv0=
-----END PUBLIC KEY-----"""

MANIFEST = "SHA256SUMS"
_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")   # DER header of an Ed25519 public key

_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)


def _add(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    aa = (y1 - x1) * (y2 - x2) % _P
    bb = (y1 + x1) * (y2 + x2) % _P
    cc = 2 * t1 * t2 * _D % _P
    dd = 2 * z1 * z2 % _P
    e, f, g, h = bb - aa, dd - cc, dd + cc, bb + aa
    return e * f % _P, g * h % _P, f * g % _P, e * h % _P


def _mul(s, pt):
    acc = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            acc = _add(acc, pt)
        pt = _add(pt, pt)
        s >>= 1
    return acc


def _equal(a, b):
    x1, y1, z1, _ = a
    x2, y2, z2, _ = b
    return (x1 * z2 - x2 * z1) % _P == 0 and (y1 * z2 - y2 * z1) % _P == 0


def _recover_x(y, sign):
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P)
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _SQRT_M1 % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != sign:
        x = _P - x
    return x


def _decompress(s):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    if x is None:
        return None
    return x, y, 1, x * y % _P


_G = (lambda y: (_recover_x(y, 0), y, 1, _recover_x(y, 0) * y % _P))(4 * pow(5, _P - 2, _P) % _P)


def ed25519_verify(public: bytes, msg: bytes, sig: bytes) -> bool:
    if len(public) != 32 or len(sig) != 64:
        return False
    a = _decompress(public)
    r = _decompress(sig[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= _Q:
        return False
    h = int.from_bytes(hashlib.sha512(sig[:32] + public + msg).digest(), "little") % _Q
    return _equal(_mul(s, _G), _add(r, _mul(h, a)))


def public_key_bytes(pem: str = RELEASE_KEY_PEM) -> bytes:
    der = base64.b64decode("".join(line for line in pem.strip().splitlines() if "-----" not in line))
    if len(der) != 44 or not der.startswith(_SPKI_PREFIX):
        raise ValueError("not an Ed25519 public key")
    return der[12:]


def read_manifest(data: bytes, sig: bytes, version: str, key_pem: str = RELEASE_KEY_PEM) -> dict:
    """Checks the signature of a release's SHA256SUMS and returns {file name: sha256}.
    The first line names the project and version, so an old signed file cannot be passed off as a new release."""
    if not ed25519_verify(public_key_bytes(key_pem), data, sig):
        raise ValueError("the signature of SHA256SUMS is NOT valid – this release was not made by the Sentinel maintainer")
    lines = data.decode("utf-8").splitlines()
    head = lines[0].split() if lines else []
    if head[:1] != ["keryx-node-sentinel"] or head[1:2] != [version]:
        raise ValueError(f"SHA256SUMS is for {' '.join(head) or '?'}, not for version {version}")
    sums = {}
    for line in lines[1:]:
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 64:
            sums[parts[1].lstrip("*")] = parts[0].lower()
    return sums


# --- Signing (only for the farm control key of this PC; release signing happens offline, never here) ---
def _compress(pt) -> bytes:
    x, y, z, _ = pt
    zi = pow(z, _P - 2, _P)
    x, y = x * zi % _P, y * zi % _P
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _expand(secret: bytes):
    if len(secret) != 32:
        raise ValueError("an Ed25519 secret key has 32 bytes")
    h = hashlib.sha512(secret).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def ed25519_public(secret: bytes) -> bytes:
    a, _ = _expand(secret)
    return _compress(_mul(a, _G))


def ed25519_sign(secret: bytes, msg: bytes) -> bytes:
    """RFC 8032 Ed25519 (deterministic). Plain Python like the check above, so no extra package is needed."""
    a, prefix = _expand(secret)
    public = _compress(_mul(a, _G))
    r = int.from_bytes(hashlib.sha512(prefix + msg).digest(), "little") % _Q
    big_r = _compress(_mul(r, _G))
    h = int.from_bytes(hashlib.sha512(big_r + public + msg).digest(), "little") % _Q
    s = (r + h * a) % _Q
    return big_r + int.to_bytes(s, 32, "little")
