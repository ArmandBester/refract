from __future__ import annotations

from app.core.security import (
    generate_session_token,
    hash_password,
    hash_token,
    verify_password,
)


def test_password_hash_round_trip() -> None:
    password_hash = hash_password("correct horse battery staple")
    assert password_hash != "correct horse battery staple"
    assert verify_password(password_hash, "correct horse battery staple")
    assert not verify_password(password_hash, "wrong password")


def test_verify_password_handles_invalid_hash() -> None:
    assert not verify_password("not-a-hash", "anything")


def test_session_tokens_are_unique_and_hash_stably() -> None:
    first = generate_session_token()
    second = generate_session_token()
    assert first != second
    assert len(hash_token(first)) == 64
    assert hash_token(first) == hash_token(first)
    assert hash_token(first) != hash_token(second)
