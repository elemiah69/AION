"""Chiffrement AES-256-GCM des secrets stockés en base.

Format stocké : "v<version>:<base64(nonce|ciphertext)>". La version permet la rotation de clé.
Les secrets d'organisation passent par une clé de données par organisation
(chiffrement par enveloppe, voir plus bas) ; la clé maîtresse ne chiffre que ces clés de données.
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


# --- Chiffrement par enveloppe -------------------------------------------------------------
# Chaque organisation a sa propre clé de données (32 octets aléatoires). Cette clé est stockée
# chiffrée par la clé maîtresse ; les secrets de l'organisation sont chiffrés par la clé de
# données. Changer la clé maîtresse ne demande donc de rechiffrer que les clés de données.

_DATA_PREFIX = "d1:"


def new_data_key() -> bytes:
    return AESGCM.generate_key(bit_length=256)


def wrap_data_key(key: bytes, org_id: str) -> str:
    return encrypt(base64.urlsafe_b64encode(key).decode(), aad=f"org-key:{org_id}".encode())


def unwrap_data_key(token: str, org_id: str) -> bytes:
    return base64.urlsafe_b64decode(decrypt(token, aad=f"org-key:{org_id}".encode()))


def encrypt_with(key: bytes, plaintext: str, aad: bytes = b"") -> str:
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode(), aad)
    return _DATA_PREFIX + base64.urlsafe_b64encode(nonce + ct).decode()


def decrypt_with(key: bytes, token: str, aad: bytes = b"") -> str:
    if not token.startswith(_DATA_PREFIX):
        raise ValueError("Format de secret inconnu")
    raw = base64.urlsafe_b64decode(token[len(_DATA_PREFIX) :])
    return AESGCM(key).decrypt(raw[:12], raw[12:], aad).decode()
