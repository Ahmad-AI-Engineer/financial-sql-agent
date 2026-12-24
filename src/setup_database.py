"""Create demo data when needed and export the PostgreSQL schema."""

import argparse
import random
from datetime import date, timedelta

import yaml

from src.config import SCHEMA_PATH
from src.db import get_connection


random.seed(42)

COUNTRIES = ["USA", "UK", "Germany", "Pakistan", "India", "Canada", "UAE"]
ACCOUNT_TYPES = ["Checking", "Savings", "Revenue", "Expense"]
CURRENCIES = ["USD", "EUR", "GBP", "PKR"]
INVOICE_STATUSES = ["paid", "unpaid", "overdue", "cancelled"]
TRANSACTION_TYPES = ["credit", "debit"]
CATEGORIES = ["software", "consulting", "hardware", "salary", "marketing", "travel", "tax"]
EXPECTED_TABLES = {"customers", "accounts", "invoices", "transactions"}

CREATE_SQL = """
DROP TABLE IF EXISTS transactions CASCADE;
DROP TABLE IF EXISTS invoices CASCADE;
DROP TABLE IF EXISTS accounts CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE,
    country VARCHAR(50),
    created_at DATE NOT NULL
);

CREATE TABLE accounts (
    account_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    type VARCHAR(20) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    balance NUMERIC(14,2) NOT NULL DEFAULT 0
);

CREATE TABLE invoices (
    invoice_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    issue_date DATE NOT NULL,
    due_date DATE NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE transactions (
    txn_id SERIAL PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    customer_id INTEGER REFERENCES customers(customer_id),
    txn_date DATE NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    type VARCHAR(10) NOT NULL,
    category VARCHAR(30),
    description VARCHAR(200)
);
"""

COLUMNS_SQL = """
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
"""

FOREIGN_KEYS_SQL = """
SELECT
    tc.table_name AS from_table,
    kcu.column_name AS from_column,
    ccu.table_name AS to_table,
    ccu.column_name AS to_column
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
    ON tc.constraint_name = kcu.constraint_name
   AND tc.table_schema = kcu.table_schema
JOIN information_schema.constraint_column_usage ccu
    ON ccu.constraint_name = tc.constraint_name
   AND ccu.table_schema = tc.table_schema
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.table_schema = 'public';
"""


def random_date(start_days_ago: int, end_days_ago: int) -> date:
    return date.today() - timedelta(days=random.randint(end_days_ago, start_days_ago))


def seed_database(force: bool = False) -> None:
    """Create the demo tables and rows unless a complete schema already exists."""
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name IN ('customers', 'accounts', 'invoices', 'transactions')
                """
            )
            existing_tables = {row["table_name"] for row in cursor.fetchall()}

            if existing_tables == EXPECTED_TABLES and not force:
                print("Database is already initialized; seed step skipped.")
                return
            if existing_tables and not force:
                raise RuntimeError(
                    "The database has a partial financial schema. "
                    "Run `python -m src.setup_database --force` to rebuild it."
                )

            cursor.execute(CREATE_SQL)

            customer_ids = []
            for number in range(1, 26):
                cursor.execute(
                    """
                    INSERT INTO customers (name, email, country, created_at)
                    VALUES (%s, %s, %s, %s) RETURNING customer_id
                    """,
                    (
                        f"Customer {number}",
                        f"customer{number}@example.com",
                        random.choice(COUNTRIES),
                        random_date(700, 30),
                    ),
                )
                customer_ids.append(cursor.fetchone()["customer_id"])

            account_ids = []
            for number in range(1, 7):
                cursor.execute(
                    """
                    INSERT INTO accounts (name, type, currency, balance)
                    VALUES (%s, %s, %s, %s) RETURNING account_id
                    """,
                    (
                        f"{random.choice(ACCOUNT_TYPES)} Account {number}",
                        random.choice(ACCOUNT_TYPES),
                        random.choice(CURRENCIES),
                        round(random.uniform(1000, 500000), 2),
                    ),
                )
                account_ids.append(cursor.fetchone()["account_id"])

            for _ in range(80):
                issue_date = random_date(365, 5)
                cursor.execute(
                    """
                    INSERT INTO invoices
                        (customer_id, issue_date, due_date, amount, status)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        random.choice(customer_ids),
                        issue_date,
                        issue_date + timedelta(days=random.choice([15, 30, 45, 60])),
                        round(random.uniform(50, 20000), 2),
                        random.choice(INVOICE_STATUSES),
                    ),
                )

            for _ in range(300):
                transaction_type = random.choice(TRANSACTION_TYPES)
                category = random.choice(CATEGORIES)
                cursor.execute(
                    """
                    INSERT INTO transactions
                        (account_id, customer_id, txn_date, amount, type, category, description)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        random.choice(account_ids),
                        random.choice(customer_ids + [None]),
                        random_date(365, 0),
                        round(random.uniform(10, 15000), 2),
                        transaction_type,
                        category,
                        f"{category} {transaction_type} payment",
                    ),
                )
        conn.commit()
    print("Demo financial data is ready.")


def export_schema() -> None:
    """Write table, column, and foreign-key metadata to the schema YAML file."""
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(COLUMNS_SQL)
            columns = cursor.fetchall()
            cursor.execute(FOREIGN_KEYS_SQL)
            foreign_keys = cursor.fetchall()

    schema: dict = {}
    for row in columns:
        table = schema.setdefault(
            row["table_name"], {"columns": [], "foreign_keys": []}
        )
        table["columns"].append(
            {
                "name": row["column_name"],
                "type": row["data_type"],
                "nullable": row["is_nullable"] == "YES",
            }
        )

    for row in foreign_keys:
        table = schema.setdefault(
            row["from_table"], {"columns": [], "foreign_keys": []}
        )
        table["foreign_keys"].append(
            f'{row["from_column"]} -> {row["to_table"]}.{row["to_column"]}'
        )

    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SCHEMA_PATH.open("w", encoding="utf-8") as schema_file:
        yaml.safe_dump(
            {"tables": schema}, schema_file, sort_keys=True, default_flow_style=False
        )
    print(f"Schema written to {SCHEMA_PATH}")


def setup_database(force: bool = False) -> None:
    seed_database(force=force)
    export_schema()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare the demo database and schema.")
    parser.add_argument(
        "--force", action="store_true", help="drop and rebuild the demo tables"
    )
    setup_database(force=parser.parse_args().force)
