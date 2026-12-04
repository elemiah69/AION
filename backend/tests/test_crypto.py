import pytest
from cryptography.exceptions import InvalidTag

from app.core import crypto


def test_encrypt_roundtrip_and_randomized():
    a, b = crypto.encrypt("secret-totp"), crypto.encrypt("secret-totp")
    assert a != b and a.startswith("v1:")
    assert crypto.decrypt(a) == "secret-totp"


def test_tampering_is_detected():
    token = crypto.encrypt("valeur")
    prefix, payload = token.split(":")
    tampered = prefix + ":" + payload[:-4] + ("AAAA" if payload[-4:] != "AAAA" else "BBBB")
    with pytest.raises((InvalidTag, ValueError)):
        crypto.decrypt(tampered)


def test_associated_data_must_match():
    token = crypto.encrypt("valeur", aad=b"org-1")
    with pytest.raises(InvalidTag):
        crypto.decrypt(token, aad=b"org-2")
