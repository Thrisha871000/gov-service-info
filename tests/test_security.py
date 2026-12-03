import pytest

from app.core.security import (
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    hash_password,
    needs_rehash,
    validate_new_password,
    verify_password,
)

PHRASE = "correct horse battery"


def test_hash_does_not_contain_the_password():
    assert PHRASE not in hash_password(PHRASE)


def test_hash_uses_argon2id():
    assert hash_password(PHRASE).startswith("$argon2id$")


def test_correct_password_verifies():
    assert verify_password(hash_password(PHRASE), PHRASE) is True


def test_wrong_password_is_rejected():
    assert verify_password(hash_password(PHRASE), "wrong horse battery") is False


def test_same_password_gives_different_hashes():
    assert hash_password(PHRASE) != hash_password(PHRASE)


def test_garbage_hash_is_rejected_without_crashing():
    assert verify_password("not-a-real-hash", PHRASE) is False


def test_very_long_password_is_rejected_without_hashing():
    assert verify_password(hash_password(PHRASE), "x" * (MAX_PASSWORD_LENGTH + 1)) is False


def test_short_password_cannot_be_set():
    with pytest.raises(ValueError):
        hash_password("x" * (MIN_PASSWORD_LENGTH - 1))


def test_too_long_password_cannot_be_set():
    with pytest.raises(ValueError):
        validate_new_password("x" * (MAX_PASSWORD_LENGTH + 1))


def test_password_of_minimum_length_is_allowed():
    validate_new_password("x" * MIN_PASSWORD_LENGTH)


def test_fresh_hash_does_not_need_rehash():
    assert needs_rehash(hash_password(PHRASE)) is False
