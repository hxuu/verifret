"""Generate the code for the disposable browser account's test factor."""
import base64
import hashlib
import hmac
import struct
import time


def current_totp(secret: str) -> str:
    normalized = "".join(secret.split()).upper()
    padding = "=" * ((-len(normalized)) % 8)
    key = base64.b32decode(normalized + padding)
    step = int(time.time()) // 30
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    value = int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF
    return f"{value % 1_000_000:06}"
