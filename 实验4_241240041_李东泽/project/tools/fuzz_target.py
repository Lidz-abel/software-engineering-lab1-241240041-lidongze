"""Atheris harness and ordinary CPython replay share the exact same target."""

import sqlite3
import sys
from pathlib import Path


def test_one_input(data):
    """Decode arbitrary UTF-16 code units, then exercise validation and SQLite."""
    from market.models import DomainError, text  # pylint: disable=import-outside-toplevel

    try:
        title = data.decode("utf-16-le", errors="surrogatepass")
    except UnicodeDecodeError:
        return
    try:
        title = text(title, "标题", 80)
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
    print("Target module: " + market.models.__file__, file=sys.stderr, flush=True)
    atheris.instrument_all()
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
