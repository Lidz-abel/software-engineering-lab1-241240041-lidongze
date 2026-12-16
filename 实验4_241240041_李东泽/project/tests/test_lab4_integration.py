"""Bottom-up integration through the real service, with no database mocks."""

import unittest
from unittest.mock import patch

import test_market as fixtures
from market.models import DomainError


class IntegrationTests(unittest.TestCase):
    """Exercise models, database, core, catalog, trading, queries and service."""

    setUp = fixtures.MarketTests.setUp
    product = fixtures.MarketTests.product
    trade = fixtures.MarketTests.trade
    row = fixtures.MarketTests.row

    def test_complete_lifecycle_and_privacy(self):
        product = self.product()
        self.assertEqual(self.market.products()[0]["id"], product)
        reservation = self.market.reserve(self.buyer, product, "integration-1")
        self.assertEqual(self.market.reserve(self.buyer, product, "integration-1"), reservation)
        self.assertNotEqual(self.market.trade_details(self.buyer, reservation)["contact"], "seller-contact")
        self.market.respond_reservation(self.seller, reservation, True)
        self.assertEqual(self.market.trade_details(self.buyer, reservation)["contact"], "seller-contact")
        self.market.complete_trade(self.buyer, reservation)
        self.assertEqual(self.row("products", product)["status"], "COMPLETED")
        self.assertEqual(self.row("reservations", reservation)["status"], "COMPLETED")
        self.assertNotEqual(self.market.trade_details(self.buyer, reservation)["contact"], "seller-contact")
        self.assertEqual(self.market.statistics(self.seller)["completed"], {"count": 1, "cents": 2850})
        self.assertGreaterEqual(len(self.market.notifications(self.buyer)), 2)
        self.assertEqual(len(self.market.logs(self.admin, action="complete_trade")), 1)

    def test_transaction_rolls_back_when_notification_fails(self):
        product = self.product()
        with patch.object(self.market, "notify", side_effect=RuntimeError("injected notification failure")):
            with self.assertRaises(RuntimeError):
                self.market.reserve(self.buyer, product, "integration-rollback")
        self.assertEqual(self.row("products", product)["status"], "PUBLISHED")
        self.assertEqual(self.market.reservations(self.buyer), [])
        self.assertEqual(self.market.logs(self.admin, action="reserve"), [])
        reservation = self.market.reserve(self.buyer, product, "integration-rollback")
        self.assertEqual(self.row("reservations", reservation)["status"], "PENDING_SELLER")

    def test_invalid_title_leaves_no_partial_product(self):
        for title in (None, "\ud800"):
            with self.subTest(title=repr(title)):
                with self.assertRaises(DomainError):
                    self.market.create_product(self.seller, 1, title, "description", "1.00", "new", "library")
        self.assertEqual(self.market.products(self.seller, scope="mine"), [])

    def test_whitelisted_identifiers_and_bound_values(self):
        self.product()
        self.assertEqual(self.market.products(keyword="%' OR 1=1 --"), [])
        with self.market.database.connect() as connection:
            with self.assertRaises(RuntimeError):
                self.market.one(connection, "users; DROP TABLE users;--", 1)
        with self.assertRaises(DomainError):
            self.market.admin_records(self.admin, "users; DROP TABLE users;--")
        self.assertEqual(len(self.market.admin_records(self.admin, "users")), 4)
