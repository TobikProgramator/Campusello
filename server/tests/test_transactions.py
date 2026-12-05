"""Every transaction mutation moves exactly the wallet it is booked to, and nothing else."""
import unittest
from datetime import date
from unittest import mock

from support import Account, SessionLocal, Transaction, main


class TransactionBalanceTest(unittest.TestCase):
    def setUp(self):
        self.a = Account()
        self.main_id = self.a.wallets["Hlavní účet"]
        self.cash_id = self.a.wallets["Hotovost"]
        self.a.set_balance(self.main_id, 1000)
        self.a.set_balance(self.cash_id, 200)

    def assert_balances(self, expected):
        self.assertEqual(self.a.balances(), expected)
        self.a.assert_user_totals_match_wallets(self)

    def test_create_expense_and_income_by_wallet_id(self):
        expense = self.a.add(amount=150, wallet=self.cash_id)
        self.a.add(amount=40, kind="income", wallet=self.main_id)
        self.assert_balances({"Hlavní účet": 1040, "Hotovost": 50})
        self.assertEqual(expense["wallet_id"], self.cash_id)
        self.assertEqual(expense["payment_method"], "Hotovost")

    def test_create_by_name_and_legacy_alias(self):
        self.a.add(amount=10, payment_method="Hotovost")
        card = self.a.add(amount=20, payment_method="Karta")
        self.assertEqual(card["wallet_id"], self.main_id)
        self.assert_balances({"Hlavní účet": 980, "Hotovost": 190})

    def test_create_with_unknown_wallet_name_is_refused_not_sent_to_default(self):
        response = self.a.post("/api/transactions", json=self.a.transaction_body(payment_method="Revolut"))
        self.assertEqual(response.status_code, 422)
        self.assert_balances({"Hlavní účet": 1000, "Hotovost": 200})

    def test_delete_returns_the_amount_to_its_wallet(self):
        tx = self.a.add(amount=150, wallet=self.cash_id)
        income = self.a.add(amount=70, kind="income", wallet=self.main_id)
        self.assertEqual(self.a.delete(f"/api/transactions/{tx['id']}").status_code, 204)
        self.assertEqual(self.a.delete(f"/api/transactions/{income['id']}").status_code, 204)
        self.assert_balances({"Hlavní účet": 1000, "Hotovost": 200})
        self.assertIsNone(self.a.transaction(tx["id"]))

    def test_edit_amount(self):
        tx = self.a.add(amount=100, wallet=self.main_id)
        response = self.a.put(f"/api/transactions/{tx['id']}", json=self.a.transaction_body(amount=250, payment_method="Hlavní účet"))
        self.assertEqual(response.status_code, 200, response.text)
        self.assert_balances({"Hlavní účet": 750, "Hotovost": 200})
        self.assertEqual(self.a.transaction(tx["id"]).amount, 250)

    def test_edit_expense_to_income_and_back(self):
        tx = self.a.add(amount=100, wallet=self.main_id)
        to_income = self.a.transaction_body(amount=100, kind="income", payment_method="Hlavní účet")
        self.assertEqual(self.a.put(f"/api/transactions/{tx['id']}", json=to_income).status_code, 200)
        self.assert_balances({"Hlavní účet": 1100, "Hotovost": 200})
        to_expense = self.a.transaction_body(amount=30, kind="expense", payment_method="Hlavní účet")
        self.assertEqual(self.a.put(f"/api/transactions/{tx['id']}", json=to_expense).status_code, 200)
        self.assert_balances({"Hlavní účet": 970, "Hotovost": 200})

    def test_edit_moves_amount_between_wallets(self):
        tx = self.a.add(amount=100, wallet=self.main_id)
        response = self.a.put(f"/api/transactions/{tx['id']}", json=self.a.transaction_body(amount=100, wallet=self.cash_id))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["wallet_id"], self.cash_id)
        self.assertEqual(response.json()["payment_method"], "Hotovost")
        self.assert_balances({"Hlavní účet": 1000, "Hotovost": 100})

    def test_renamed_wallet_keeps_its_transactions(self):
        savings = self.a.create_wallet("Spoření", 500)
        tx = self.a.add(amount=100, wallet=savings)
        renamed = self.a.put(f"/api/wallets/{savings}", json={"name": "Rezerva", "balance": 400})
        self.assertEqual(renamed.status_code, 200)
        # Editing with the old label must not fall back to the default wallet
        edit = self.a.transaction_body(amount=60, payment_method="Spoření")
        self.assertEqual(self.a.put(f"/api/transactions/{tx['id']}", json=edit).status_code, 200)
        self.assert_balances({"Hlavní účet": 1000, "Hotovost": 200, "Rezerva": 440})
        # The history is still found by the wallet's new name
        found = self.a.get("/api/transactions", params={"payment_method": "Rezerva"}).json()
        self.assertEqual([t["id"] for t in found], [tx["id"]])
        self.assertEqual(self.a.delete(f"/api/transactions/{tx['id']}").status_code, 204)
        self.assert_balances({"Hlavní účet": 1000, "Hotovost": 200, "Rezerva": 500})

    def test_wallet_with_history_cannot_be_deleted(self):
        savings = self.a.create_wallet("Spoření", 500)
        tx = self.a.add(amount=100, wallet=savings)
        response = self.a.delete(f"/api/wallets/{savings}")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.a.transaction(tx["id"]).wallet_id, savings)
        self.assert_balances({"Hlavní účet": 1000, "Hotovost": 200, "Spoření": 400})
        # Without history it can go
        self.assertEqual(self.a.delete(f"/api/transactions/{tx['id']}").status_code, 204)
        self.assertEqual(self.a.delete(f"/api/wallets/{savings}").status_code, 204)

    def test_failed_edit_leaves_nothing_behind(self):
        tx = self.a.add(amount=100, wallet=self.main_id)
        before = self.a.balances()
        body = self.a.transaction_body(amount=300, wallet=self.cash_id)
        with mock.patch.object(main, "refresh_user_balances", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.a.put(f"/api/transactions/{tx['id']}", json=body)
        self.assertEqual(self.a.balances(), before)
        stored = self.a.transaction(tx["id"])
        self.assertEqual((stored.amount, stored.wallet_id), (100, self.main_id))

    def test_failed_create_and_delete_leave_nothing_behind(self):
        tx = self.a.add(amount=100, wallet=self.main_id)
        before = self.a.balances()
        with mock.patch.object(main, "refresh_user_balances", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.a.post("/api/transactions", json=self.a.transaction_body(amount=5, wallet=self.cash_id))
            with self.assertRaises(RuntimeError):
                self.a.delete(f"/api/transactions/{tx['id']}")
        self.assertEqual(self.a.balances(), before)
        self.assertIsNotNone(self.a.transaction(tx["id"]))
        self.assertEqual(len(self.a.get("/api/transactions").json()), 1)

    def test_edit_to_unknown_wallet_changes_nothing(self):
        tx = self.a.add(amount=100, wallet=self.main_id)
        response = self.a.put(f"/api/transactions/{tx['id']}", json=self.a.transaction_body(amount=999, payment_method="Neexistuje"))
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.a.transaction(tx["id"]).amount, 100)
        self.assert_balances({"Hlavní účet": 900, "Hotovost": 200})


class UnlinkedLegacyTransactionTest(unittest.TestCase):
    """A row the migration could not map is kept, and nothing guesses its wallet."""

    def setUp(self):
        self.a = Account()
        self.main_id = self.a.wallets["Hlavní účet"]
        self.a.set_balance(self.main_id, 1000)
        with SessionLocal() as db:
            row = Transaction(
                amount=100, kind="expense", note="legacy", payment_method="Revolut",
                date=date(2025, 1, 1), category_id=self.a.expense_category, user_id=self.a.id,
            )
            db.add(row)
            db.commit()
            self.tx_id = row.id

    def test_edit_and_delete_are_refused_until_reviewed(self):
        self.assertEqual(self.a.delete(f"/api/transactions/{self.tx_id}").status_code, 409)
        body = self.a.transaction_body(amount=5, payment_method="Hlavní účet")
        self.assertEqual(self.a.put(f"/api/transactions/{self.tx_id}", json=body).status_code, 409)
        self.assertEqual(self.a.balances()["Hlavní účet"], 1000)
        self.assertEqual(self.a.transaction(self.tx_id).amount, 100)

    def test_review_links_the_wallet_without_moving_money(self):
        response = self.a.put(f"/api/transactions/{self.tx_id}/wallet", json={"wallet_id": self.main_id})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["wallet_id"], self.main_id)
        self.assertEqual(response.json()["payment_method"], "Revolut")
        self.assertEqual(self.a.balances()["Hlavní účet"], 1000)
        # Linked once, it cannot be relinked; changes go through a normal edit
        again = self.a.put(f"/api/transactions/{self.tx_id}/wallet", json={"wallet_id": self.main_id})
        self.assertEqual(again.status_code, 409)
        self.assertEqual(self.a.delete(f"/api/transactions/{self.tx_id}").status_code, 204)
        self.assertEqual(self.a.balances()["Hlavní účet"], 1100)


class OwnershipTest(unittest.TestCase):
    def setUp(self):
        self.owner, self.intruder = Account(), Account()
        self.owner_wallet = self.owner.wallets["Hlavní účet"]
        self.owner.set_balance(self.owner_wallet, 1000)
        self.tx = self.owner.add(amount=100, wallet=self.owner_wallet)

    def assert_owner_untouched(self):
        self.assertEqual(self.owner.balances(), {"Hlavní účet": 900, "Hotovost": 0})
        self.assertEqual(self.owner.transaction(self.tx["id"]).amount, 100)

    def test_cannot_book_to_another_users_wallet(self):
        body = self.intruder.transaction_body(amount=50, wallet=self.owner_wallet)
        self.assertEqual(self.intruder.post("/api/transactions", json=body).status_code, 422)
        self.assert_owner_untouched()
        self.assertEqual(self.intruder.balances(), {"Hlavní účet": 0, "Hotovost": 0})

    def test_cannot_edit_or_delete_another_users_transaction(self):
        body = self.intruder.transaction_body(amount=1, payment_method="Hlavní účet")
        self.assertEqual(self.intruder.put(f"/api/transactions/{self.tx['id']}", json=body).status_code, 404)
        self.assertEqual(self.intruder.delete(f"/api/transactions/{self.tx['id']}").status_code, 404)
        link = self.intruder.put(f"/api/transactions/{self.tx['id']}/wallet", json={"wallet_id": self.owner_wallet})
        self.assertEqual(link.status_code, 404)
        self.assert_owner_untouched()

    def test_cannot_move_own_transaction_into_another_users_wallet(self):
        own = self.intruder.add(amount=10, wallet=self.intruder.wallets["Hotovost"])
        body = self.intruder.transaction_body(amount=10, wallet=self.owner_wallet)
        self.assertEqual(self.intruder.put(f"/api/transactions/{own['id']}", json=body).status_code, 422)
        self.assert_owner_untouched()
        self.assertEqual(self.intruder.balances()["Hotovost"], -10)

    def test_cannot_change_or_delete_another_users_wallet(self):
        update = {"name": "x", "balance": 0}
        self.assertEqual(self.intruder.put(f"/api/wallets/{self.owner_wallet}", json=update).status_code, 404)
        self.assertEqual(self.intruder.delete(f"/api/wallets/{self.owner_wallet}").status_code, 404)
        self.assert_owner_untouched()


class RecurringBillPaymentTest(unittest.TestCase):
    def setUp(self):
        self.a = Account()
        self.cash_id = self.a.wallets["Hotovost"]
        self.a.set_balance(self.cash_id, 1000)

    def create_bill(self, payment_method):
        response = self.a.post("/api/recurring-bills", json={
            "name": "Nájem", "amount": 300, "due_day": 1, "kind": "expense",
            "category_id": self.a.expense_category, "payment_method": payment_method,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def test_paying_and_unpaying_moves_only_the_bills_wallet(self):
        bill = self.create_bill("Hotovost")
        today = date.today().isoformat()
        self.assertEqual(self.a.patch(f"/api/recurring-bills/{bill}", json={"active": True, "last_paid": today}).status_code, 200)
        self.assertEqual(self.a.balances(), {"Hlavní účet": 0, "Hotovost": 700})
        with SessionLocal() as db:
            tx = db.query(Transaction).filter(Transaction.recurring_bill_id == bill).one()
            self.assertEqual(tx.wallet_id, self.cash_id)
        self.assertEqual(self.a.patch(f"/api/recurring-bills/{bill}", json={"active": True, "last_paid": None}).status_code, 200)
        self.assertEqual(self.a.balances(), {"Hlavní účet": 0, "Hotovost": 1000})
        self.a.assert_user_totals_match_wallets(self)

    def test_unpaying_keeps_earlier_months(self):
        bill = self.create_bill("Hotovost")
        with SessionLocal() as db:
            db.add(Transaction(
                amount=300, kind="expense", note="earlier", payment_method="Hotovost",
                date=date(2020, 1, 1), category_id=self.a.expense_category, user_id=self.a.id,
                recurring_bill_id=bill, wallet_id=self.cash_id,
            ))
            db.commit()
        today = date.today().isoformat()
        self.a.patch(f"/api/recurring-bills/{bill}", json={"active": True, "last_paid": today})
        self.a.patch(f"/api/recurring-bills/{bill}", json={"active": True, "last_paid": None})
        with SessionLocal() as db:
            remaining = db.query(Transaction).filter(Transaction.recurring_bill_id == bill).all()
        self.assertEqual([t.note for t in remaining], ["earlier"])
        self.assertEqual(self.a.balances()["Hotovost"], 1000)

    def test_bill_for_missing_wallet_is_refused_not_sent_to_default(self):
        bill = self.create_bill("Revolut")
        response = self.a.patch(f"/api/recurring-bills/{bill}", json={"active": True, "last_paid": date.today().isoformat()})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.a.balances(), {"Hlavní účet": 0, "Hotovost": 1000})


if __name__ == "__main__":
    unittest.main()
