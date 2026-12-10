from app.security.passwords import hash_password, verify_password
from app.security.tokens import constant_time_equals, generate_secure_token, hash_token
from app.storage.files import validate_file_header
from app.utils.validation import validate_email


def test_argon2id_password_hashing():
    pw_hash = hash_password("TeknaraSecure99!")
    assert pw_hash.startswith("$argon2id$")
    assert verify_password(pw_hash, "TeknaraSecure99!") is True
    assert verify_password(pw_hash, "WrongPassword") is False


def test_token_hashing_and_constant_time():
    raw = generate_secure_token(32)
    digest = hash_token(raw)
    assert len(digest) == 64
    assert digest != raw
    assert constant_time_equals(digest, hash_token(raw)) is True
    assert constant_time_equals(digest, "0" * 64) is False


def test_file_magic_header_validation():
    assert validate_file_header(".pdf", b"%PDF-1.7\n") is True
    assert validate_file_header(".pdf", b"MZ\x90\x00") is False
    assert validate_file_header(".png", b"\x89PNG\r\n\x1a\n") is True
    assert validate_file_header(".zip", b"PK\x03\x04") is True


def test_email_validation():
    assert validate_email("  Student@Teknara.IN ") == "student@teknara.in"
