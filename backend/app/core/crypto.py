"""Chiffrement AES-256-GCM des secrets stockés en base.

Format stocké : "v<version>:<base64(nonce|ciphertext)>". La version permet la rotation de clé.
Au sprint 3, les secrets d'organisation passeront par une clé de données par organisation
(chiffrement par enveloppe) ; la clé maîtresse ne chiffrera plus que ces clés de données.
"""

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings


def _key(version: int) -> bytes:
    settings = get_settings()
    if version != settings.master_key_version:
        raise ValueError(f"Version de clé inconnue : {version}")
    if not settings.master_key:
        raise RuntimeError("AION_MASTER_KEY n'est pas défini")
    key = base64.urlsafe_b64decode(settings.master_key)
    if len(key) != 32:
        raise ValueError("AION_MASTER_KEY doit faire 32 octets")
    return key


def encrypt(plaintext: str, aad: bytes = b"") -> str:
    version = get_settings().master_key_version
    nonce = os.urandom(12)
    ct = AESGCM(_key(version)).encrypt(nonce, plaintext.encode(), aad)
    return f"v{version}:" + base64.urlsafe_b64encode(nonce + ct).decode()


def decrypt(token: str, aad: bytes = b"") -> str:
    prefix, _, payload = token.partition(":")
    raw = base64.urlsafe_b64decode(payload)
    return AESGCM(_key(int(prefix[1:]))).decrypt(raw[:12], raw[12:], aad).decode()
