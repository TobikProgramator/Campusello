"""Stable links between transactions and wallets.

Transactions used to name their wallet only in the free-text payment_method. These helpers map
such a name to exactly one of the user's wallets, and never guess: an unknown or ambiguous name
maps to nothing.
"""
from typing import Iterable, Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection

# Names the app has used for its two built-in wallets.
ALIAS_GROUPS = (
    frozenset({"karta", "hlavní účet", "hlavni ucet", "card"}),
    frozenset({"hotovost", "cash"}),
)


def _normalize(name: Optional[str]) -> str:
    return (name or "").strip().lower()


def match_wallet_id(name: Optional[str], wallets: Iterable[tuple[int, str]]) -> Optional[int]:
    """The id of the one wallet `name` refers to, or None when there is none or more than one.

    An exact (case-insensitive) name wins. Only without one does a legacy alias, such as Karta
    for Hlavní účet, count, and only when a single wallet of the user carries a name of that group.
    """
    key = _normalize(name)
    if not key:
        return None
    wallets = list(wallets)
    exact = [wallet_id for wallet_id, wallet_name in wallets if _normalize(wallet_name) == key]
    if exact:
        return exact[0] if len(exact) == 1 else None
    for group in ALIAS_GROUPS:
        if key in group:
            candidates = [wallet_id for wallet_id, wallet_name in wallets if _normalize(wallet_name) in group]
            return candidates[0] if len(candidates) == 1 else None
    return None


def link_transactions_to_wallets(connection: Connection) -> tuple[int, int]:
    """Fill wallet_id where a row's payment_method maps to exactly one wallet of its owner.

    Touches nothing else: no balance, no payment_method text. Rows that cannot be mapped keep
    wallet_id NULL for the user to review. Returns (linked, left for review).
    """
    wallets_by_user: dict[int, list[tuple[int, str]]] = {}
    for wallet_id, user_id, name in connection.execute(text("SELECT id, user_id, name FROM wallets")):
        wallets_by_user.setdefault(user_id, []).append((wallet_id, name))
    linked = unresolved = 0
    rows = connection.execute(
        text("SELECT id, user_id, payment_method FROM transactions WHERE wallet_id IS NULL")
    ).fetchall()
    for transaction_id, user_id, payment_method in rows:
        wallet_id = match_wallet_id(payment_method, wallets_by_user.get(user_id, []))
        if wallet_id is None:
            unresolved += 1
            continue
        connection.execute(
            text("UPDATE transactions SET wallet_id = :wallet_id WHERE id = :id"),
            {"wallet_id": wallet_id, "id": transaction_id},
        )
        linked += 1
    return linked, unresolved
