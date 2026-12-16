"""Deliberate lab-only defects. Never imported by the marketplace application."""

import hashlib
import subprocess


def required_price(price):
    """Helper with a mandatory parameter for the I02 fixture."""
    return price


def undefined_result():
    """I01: an undefined name causes NameError."""
    return reservation_result


def missing_argument():
    """I02: an omitted mandatory argument causes TypeError."""
    return required_price()


def invalid_attribute():
    """I03: dereferencing the wrong object type causes AttributeError."""
    number = 1
    return number.append(2)


def unpacking_error():
    """I04: an incompatible tuple shape causes ValueError."""
    buyer, seller = (1, 2, 3)
    return buyer, seller


def shared_history(item, history=[]):
    """I05: a mutable default leaks records between independent callers."""
    history.append(item)
    return history


def unsafe_search(connection, keyword):
    """I06: interpolating a caller value creates SQL injection."""
    return connection.execute(f"SELECT * FROM products WHERE title='{keyword}'")


def unsafe_shell(filename):
    """I07: a caller-controlled command string permits shell injection."""
    return subprocess.run(filename, shell=True, check=True)


def weak_password_hash(password):
    """I08: MD5 is unsuitable for storing passwords."""
    return hashlib.md5(password.encode()).hexdigest()
