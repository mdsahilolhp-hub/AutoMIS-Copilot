
from pwdlib import PasswordHash


# Recommended secure password hashing configuration (Argon2)
password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Convert a plain password into a secure password hash."""
    if not password:
        raise ValueError("Password cannot be empty.")

    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    stored_hash: str,
) -> bool:
    """Verify a password against its stored hash."""
    if not plain_password or not stored_hash:
        return False

    return password_hasher.verify(plain_password, stored_hash)
