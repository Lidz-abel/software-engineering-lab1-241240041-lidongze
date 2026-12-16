"""Lab 4: independently specified input boundaries and regression tests."""

import unittest
from decimal import Decimal, localcontext

from market.models import DomainError, money_cents, text, password_value, username_value


class MoneyTests(unittest.TestCase):
    """Each method is a separately collected test case for the currency subfunction."""

    def test_minimum(self):
        self.assertEqual(money_cents("0.01"), 1)

    def test_maximum(self):
        self.assertEqual(money_cents("999999.99"), 99999999)

    def test_integer(self):
        self.assertEqual(money_cents(12), 1200)

    def test_decimal(self):
        self.assertEqual(money_cents(Decimal("0.29")), 29)

    def test_float(self):
        self.assertEqual(money_cents(0.29), 29)

    def test_whitespace(self):
        self.assertEqual(money_cents(" 28.50 "), 2850)

    def test_scientific_notation(self):
        self.assertEqual(money_cents("1e2"), 10000)

    def test_trailing_zeroes(self):
        self.assertEqual(money_cents("1.2300"), 123)

    def test_zero(self):
        with self.assertRaises(DomainError):
            money_cents("0")

    def test_negative(self):
        with self.assertRaises(DomainError):
            money_cents("-0.01")

    def test_above_maximum(self):
        with self.assertRaises(DomainError):
            money_cents("1000000")

    def test_subcent(self):
        with self.assertRaises(DomainError):
            money_cents("0.001")

    def test_nan(self):
        with self.assertRaises(DomainError):
            money_cents("NaN")

    def test_signalling_nan(self):
        with self.assertRaises(DomainError):
            money_cents("sNaN")

    def test_infinity(self):
        with self.assertRaises(DomainError):
            money_cents("Infinity")

    def test_empty(self):
        with self.assertRaises(DomainError):
            money_cents("")

    def test_non_number(self):
        with self.assertRaises(DomainError):
            money_cents("hello")

    def test_none(self):
        with self.assertRaises(DomainError):
            money_cents(None)

    def test_precision_regression(self):
        with self.assertRaises(DomainError):
            money_cents("1.0000000000000000000000000001")

    def test_underflow_regression(self):
        with self.assertRaises(DomainError):
            money_cents("1e-999999999999999999")

    def test_independent_decimal_context(self):
        with localcontext() as context:
            context.prec = 2
            self.assertEqual(money_cents("28.51"), 2851)

    def test_huge_exponent(self):
        with self.assertRaises(DomainError):
            money_cents("1e9999999999999999999999")

    def test_boolean(self):
        with self.assertRaises(DomainError):
            money_cents(True)

    def test_excessive_input_length(self):
        with self.assertRaises(DomainError):
            money_cents("1" * 257)


class TextTests(unittest.TestCase):
    """Reject values which cannot be safely persisted in SQLite UTF-8 text."""

    def test_missing_text(self):
        with self.assertRaises(DomainError):
            text(None, "标题")

    def test_surrogate_text(self):
        with self.assertRaises(DomainError):
            text("\ud800", "标题")

    def test_surrogate_password(self):
        with self.assertRaises(DomainError):
            password_value("abc12345\ud800")

    def test_controls(self):
        with self.assertRaises(DomainError):
            text("a\x00b", "标题")

    def test_unicode_and_trim(self):
        self.assertEqual(text(" 教材📚 ", "标题"), "教材📚")

    def test_length(self):
        with self.assertRaises(DomainError):
            text("x" * 81, "标题", 80)

    def test_multiline(self):
        self.assertEqual(text("a\nb\tc", "描述"), "a\nb\tc")

    def test_username(self):
        self.assertEqual(username_value(" User_1 "), "User_1")

    def test_username_punctuation(self):
        with self.assertRaises(DomainError):
            username_value("abc'")

    def test_password_spaces(self):
        self.assertEqual(password_value(" abc12345 "), " abc12345 ")
