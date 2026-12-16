"""Atheris harness and ordinary CPython replay share the exact same target."""

import json
import sqlite3
import sys
from pathlib import Path


def test_one_input(data):
    """Validate a generated title and pass it to the actual SQLite text adapter."""
    from market.models import DomainError, text  # pylint: disable=import-outside-toplevel

    try:
        document = json.loads(data)
    except (ValueError, UnicodeError, RecursionError):
        return
    if not isinstance(document, dict) or "title" not in document:
        return
    try:
        title = text(document["title"], "标题", 80)
    except DomainError:
        return
    with sqlite3.connect(":memory:") as connection:
        connection.execute("SELECT ?", (title,)).fetchone()


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--replay":
        test_one_input(Path(sys.argv[2]).read_bytes())
        print("Replay finished without an unhandled exception")
        return
    import atheris  # pylint: disable=import-outside-toplevel,import-error

    with atheris.instrument_imports():
        import market.models  # pylint: disable=import-outside-toplevel,unused-import
    atheris.instrument_all()
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
