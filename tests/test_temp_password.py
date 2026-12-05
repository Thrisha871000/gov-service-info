from app.core.security import (
    TEMPORARY_PASSWORD_ALPHABET,
    TEMPORARY_PASSWORD_LENGTH,
    generate_temporary_password,
    validate_new_password,
)


def test_temporary_password_has_the_expected_length():
    assert len(generate_temporary_password()) == TEMPORARY_PASSWORD_LENGTH


def test_temporary_password_avoids_look_alike_characters():
    for _ in range(50):
        password = generate_temporary_password()
        assert set(password) <= set(TEMPORARY_PASSWORD_ALPHABET)
        assert not set(password) & set("0O1lI")


def test_temporary_passwords_are_different_each_time():
    assert len({generate_temporary_password() for _ in range(20)}) == 20


def test_temporary_password_meets_the_length_rules():
    validate_new_password(generate_temporary_password())
