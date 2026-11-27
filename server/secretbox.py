"""Password encryption for the email plugin (standard library only).

Cipher: HMAC-SHA256 in counter mode for the keystream, then encrypt-then-MAC
with a separate HMAC-SHA256 key (a random 16-byte nonce per secret). Both
subkeys derive from one random 32-byte master key.

The master key is kept, in order of preference, in:
  macOS    the login Keychain (`security`)
  Windows  a file protected with DPAPI (only your Windows user can unprotect it)
  Linux    the Secret Service keyring (`secret-tool`, e.g. GNOME Keyring/KWallet)
  anywhere a key file readable only by you (HOME/.key, chmod 600) as the fallback

The backend in use is recorded in HOME/.keystore so the same key is found again.
"""
import base64
import hashlib
import hmac
import os
import secrets
import subprocess
import sys
from pathlib import Path

SERVICE = "claude-email-plugin"
PREFIX = "v1:"
_cache = {}


def _run(cmd, inp=None):
    r = subprocess.run(cmd, input=inp, capture_output=True, text=True, timeout=20)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or f"{cmd[0]} failed")
    return r.stdout.strip()


# ---- Windows DPAPI via ctypes
def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    inp, out = BLOB(len(data), buf), BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out)):
        raise RuntimeError("DPAPI call failed")
    res = ctypes.string_at(out.pbData, out.cbData)
    ctypes.windll.kernel32.LocalFree(out.pbData)
    return res


def _write_private(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(path, 0o600)


def _load(backend, home):
    if backend == "macos-keychain":
        return bytes.fromhex(_run(["security", "find-generic-password", "-a", "master", "-s", SERVICE, "-w"]))
    if backend == "windows-dpapi":
        return _dpapi((home / ".key.dpapi").read_bytes(), protect=False)
    if backend == "secret-service":
        return bytes.fromhex(_run(["secret-tool", "lookup", "service", SERVICE, "key", "master"]))
    if backend == "file":
        return bytes.fromhex((home / ".key").read_text().strip())
    raise RuntimeError(f"unknown key store {backend}")


def _store(key, home):
    """Try each backend in order; return the name of the one that worked."""
    attempts = []
    if sys.platform == "darwin":
        attempts.append(("macos-keychain", lambda: _run(
            ["security", "add-generic-password", "-U", "-a", "master", "-s", SERVICE, "-w", key.hex()])))
    if sys.platform == "win32":
        attempts.append(("windows-dpapi", lambda: _write_private(home / ".key.dpapi", _dpapi(key, protect=True))))
    if sys.platform.startswith("linux"):
        attempts.append(("secret-service", lambda: _run(
            ["secret-tool", "store", "--label=Claude email plugin key", "service", SERVICE, "key", "master"],
            inp=key.hex())))
    attempts.append(("file", lambda: _write_private(home / ".key", key.hex().encode())))
    for name, fn in attempts:
        try:
            fn()
            if _load(name, home) == key:  # verify round trip
                return name
        except Exception:
            continue
    raise RuntimeError("Could not store the encryption key anywhere")


def master_key(home: Path):
    home = Path(home)
    if "key" in _cache:
        return _cache["key"]
    marker = home / ".keystore"
    if marker.exists():
        backend = marker.read_text().strip()
        key = _load(backend, home)
    else:
        key = secrets.token_bytes(32)
        backend = _store(key, home)
        _write_private(marker, backend.encode())
    _cache.update(key=key, backend=backend)
    return key


def backend_name(home):
    master_key(home)
    return _cache["backend"]


def _subkeys(key):
    return (hmac.new(key, b"enc", hashlib.sha256).digest(), hmac.new(key, b"mac", hashlib.sha256).digest())


def _stream(k, nonce, n):
    out, i = bytearray(), 0
    while len(out) < n:
        out += hmac.new(k, nonce + i.to_bytes(8, "big"), hashlib.sha256).digest()
        i += 1
    return bytes(out[:n])


def encrypt(plaintext: str, home) -> str:
    ek, mk = _subkeys(master_key(home))
    nonce = secrets.token_bytes(16)
    pt = plaintext.encode()
    ct = bytes(a ^ b for a, b in zip(pt, _stream(ek, nonce, len(pt))))
    tag = hmac.new(mk, nonce + ct, hashlib.sha256).digest()
    return PREFIX + base64.b64encode(nonce + ct + tag).decode()


def decrypt(token: str, home) -> str:
    if not token.startswith(PREFIX):
        raise ValueError("unknown password format")
    raw = base64.b64decode(token[len(PREFIX):])
    nonce, ct, tag = raw[:16], raw[16:-32], raw[-32:]
    ek, mk = _subkeys(master_key(home))
    if not hmac.compare_digest(tag, hmac.new(mk, nonce + ct, hashlib.sha256).digest()):
        raise ValueError("Stored password can't be decrypted (the encryption key changed). "
                         "Re-enter the password on the setup page.")
    return bytes(a ^ b for a, b in zip(ct, _stream(ek, nonce, len(ct)))).decode()
