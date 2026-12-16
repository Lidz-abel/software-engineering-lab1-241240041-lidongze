"""Safe reproduction of planted defects; no untrusted commands are executed."""

import importlib.util
import sqlite3
import unittest
from pathlib import Path

FAULTS = Path(__file__).resolve().parents[1] / "faults"


def load_fixture(name):
    spec = importlib.util.spec_from_file_location(name, FAULTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SeededTests(unittest.TestCase):
    """All deliberate defects are isolated from the application import graph."""

    def test_runtime_defects_and_repairs(self):
        bad = load_fixture("seeded_defects")
        good = load_fixture("repaired_defects")
        for name, error in (("undefined_result", NameError), ("missing_argument", TypeError),
                            ("invalid_attribute", AttributeError), ("unpacking_error", ValueError)):
            with self.subTest(name=name):
                with self.assertRaises(error):
                    getattr(bad, name)()
                getattr(good, name)()

    def test_history_does_not_cross_callers_after_repair(self):
        bad = load_fixture("seeded_defects")
        good = load_fixture("repaired_defects")
        self.assertEqual(bad.shared_history("buyer-1"), ["buyer-1"])
        self.assertEqual(bad.shared_history("buyer-2"), ["buyer-1", "buyer-2"])
        self.assertEqual(good.shared_history("buyer-1"), ["buyer-1"])
        self.assertEqual(good.shared_history("buyer-2"), ["buyer-2"])

    def test_sql_injection_fixture_and_parameterized_repair(self):
        bad = load_fixture("seeded_defects")
        good = load_fixture("repaired_defects")
        with sqlite3.connect(":memory:") as connection:
            connection.execute("CREATE TABLE products(title TEXT)")
            connection.executemany("INSERT INTO products VALUES (?)", [("public",), ("private",)])
            payload = "' OR 1=1 --"
            self.assertEqual(len(bad.unsafe_search(connection, payload).fetchall()), 2)
            self.assertEqual(good.unsafe_search(connection, payload).fetchall(), [])

    def test_password_hash_repair_uses_salts(self):
        good = load_fixture("repaired_defects")
        first = good.weak_password_hash("Password123!")
        second = good.weak_password_hash("Password123!")
        self.assertNotEqual(first, second)
        self.assertEqual(len(first[1]), 64)
