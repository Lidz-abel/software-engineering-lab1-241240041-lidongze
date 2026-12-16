"""Safe equivalents of deliberate lab fixtures, separate from production code."""

import hashlib
import secrets
from pathlib import Path


def undefined_result():
    """Return an explicitly initialized result."""
    return None


def missing_argument():
    """Supply the mandatory parsing input."""
    return int("0")


def invalid_attribute():
    """Append to a list rather than dereferencing an integer."""
    numbers = [1]
    numbers.append(2)
    return numbers


def unpacking_error():
    """Use a data shape matching the consumer."""
    buyer, seller = (1, 2)
    return buyer, seller


def shared_history(item, history=None):
    """Allocate independent history unless explicitly provided."""
    if history is None:
        history = []
    history.append(item)
    return history


def unsafe_search(connection, keyword):
    """Bind data without modifying the SQL structure."""
    return connection.execute("SELECT * FROM products WHERE title=?", (keyword,))


def unsafe_shell(filename):
    """Read file metadata through Python without interpreting command syntax."""
    return Path(filename).stat()


def weak_password_hash(password):
    """Return a random salt and an intentionally slow password derivation."""
    salt = secrets.token_bytes(16)
    return salt.hex(), hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 210000).hex()
