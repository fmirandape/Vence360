import re

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()  # Argon2id con parámetros recomendados por la librería

# Hash fijo para igualar tiempos cuando el usuario no existe (evita enumeración por tiempo)
DUMMY_HASH = _hasher.hash("vence360-dummy-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def password_problems(password: str) -> list[str]:
    problems = []
    if len(password) < 10:
        problems.append("Debe tener al menos 10 caracteres")
    if len(password) > 128:
        problems.append("Debe tener como máximo 128 caracteres")
    if not re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]", password) or not re.search(r"\d", password):
        problems.append("Debe combinar letras y números")
    return problems
