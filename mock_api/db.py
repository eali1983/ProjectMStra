from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any


def get_db_path() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        db_dir = Path(local_app_data) / "CoreBank"
    else:
        db_dir = Path(__file__).resolve().parent.parent / "data"
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / "corebank.db"


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class BankDatabase:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or get_db_path()
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._seed_accounts()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    balance TEXT NOT NULL
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS transfers (
                    transfer_id TEXT PRIMARY KEY,
                    from_account TEXT NOT NULL,
                    to_account TEXT NOT NULL,
                    amount TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS idempotency_keys (
                    idempotency_key TEXT PRIMARY KEY,
                    status_code INTEGER NOT NULL,
                    response_json TEXT NOT NULL
                );
                """
            )
            self._conn.commit()

    def _seed_accounts(self) -> None:
        default_accounts = [
            ("CHK-1001", "alice_doe", "1500.00"),
            ("SAV-2001", "alice_doe", "500.00"),
            ("CHK-9999", "bob_smith", "5000.00"),
        ]
        with self._lock:
            cur = self._conn.cursor()
            for acc in default_accounts:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO accounts (account_id, owner, balance)
                    VALUES (?, ?, ?);
                    """,
                    acc,
                )
            self._conn.commit()

    def get_account(self, account_id: str) -> dict[str, str] | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT account_id, owner, balance
                FROM accounts
                WHERE account_id = ?;
                """,
                (account_id,),
            ).fetchone()
            if not row:
                return None
            return {
                "account_id": row["account_id"],
                "owner": row["owner"],
                "balance": f"{quantize_money(Decimal(row['balance'])):.2f}",
            }

    def get_idempotent_response(
        self, idempotency_key: str
    ) -> tuple[int, dict[str, Any]] | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT status_code, response_json
                FROM idempotency_keys
                WHERE idempotency_key = ?;
                """,
                (idempotency_key,),
            ).fetchone()
            if not row:
                return None
            return row["status_code"], json.loads(row["response_json"])

    def save_idempotent_response(
        self,
        idempotency_key: str,
        status_code: int,
        payload: dict[str, Any],
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO idempotency_keys
                    (idempotency_key, status_code, response_json)
                VALUES (?, ?, ?);
                """,
                (idempotency_key, status_code, json.dumps(payload)),
            )
            self._conn.commit()

    def execute_transfer(
        self,
        *,
        requester: str,
        from_account: str,
        to_account: str,
        amount_raw: str,
        currency: str,
        url: str,
    ) -> tuple[int, dict[str, Any]]:
        try:
            amount = Decimal(amount_raw).quantize(Decimal("0.01"))
        except InvalidOperation:
            return 422, {"detail": {"error_code": "INVALID_AMOUNT"}}

        if amount <= Decimal("0.00"):
            return 422, {"detail": {"error_code": "INVALID_AMOUNT"}}

        if from_account == to_account:
            return 400, {
                "detail": {
                    "error_code": "SAME_ACCOUNT_TRANSFER",
                    "message": "Source and destination accounts must differ",
                }
            }

        with self._lock:
            cur = self._conn.cursor()
            cur.execute("BEGIN IMMEDIATE;")
            try:
                source = cur.execute(
                    "SELECT account_id, owner, balance FROM accounts WHERE account_id = ?;",
                    (from_account,),
                ).fetchone()
                dest = cur.execute(
                    "SELECT account_id, owner, balance FROM accounts WHERE account_id = ?;",
                    (to_account,),
                ).fetchone()

                if not source or not dest:
                    self._conn.rollback()
                    return 404, {"detail": {"error_code": "ACCOUNT_NOT_FOUND"}}

                if source["owner"] != requester:
                    self._conn.rollback()
                    return 403, {"detail": {"error_code": "UNAUTHORIZED_ACCOUNT_ACCESS"}}

                source_bal = Decimal(source["balance"])
                dest_bal = Decimal(dest["balance"])

                if source_bal < amount:
                    self._conn.rollback()
                    return 422, {"detail": {"error_code": "INSUFFICIENT_FUNDS"}}

                new_source_bal = quantize_money(source_bal - amount)
                new_dest_bal = quantize_money(dest_bal + amount)
                transfer_id = f"txn-{uuid.uuid4().hex[:8]}"

                cur.execute(
                    "UPDATE accounts SET balance = ? WHERE account_id = ?;",
                    (f"{new_source_bal:.2f}", from_account),
                )
                cur.execute(
                    "UPDATE accounts SET balance = ? WHERE account_id = ?;",
                    (f"{new_dest_bal:.2f}", to_account),
                )
                cur.execute(
                    """
                    INSERT INTO transfers
                        (transfer_id, from_account, to_account, amount, currency)
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    (transfer_id, from_account, to_account, f"{amount:.2f}", currency),
                )

                result = {
                    "transfer_id": transfer_id,
                    "status": "COMPLETED",
                    "from_account": from_account,
                    "to_account": to_account,
                    "amount": f"{amount:.2f}",
                    "currency": currency,
                    "url": url,
                }
                self._conn.commit()
                return 201, result
            except Exception:
                self._conn.rollback()
                raise