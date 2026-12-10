import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).parent / "crm.db"


def query(sql: str, params: tuple = ()) -> list[dict]:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def init_db() -> None:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY, name TEXT, email TEXT, plan TEXT, city TEXT);
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY, customer_id INTEGER, item TEXT, status TEXT, eta TEXT);
            """
        )
        if conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO customers VALUES (?,?,?,?,?)",
                [
                    (1, "Rahul Sharma", "rahul@example.com", "Gold", "Chennai"),
                    (2, "Priya Nair", "priya@example.com", "Silver", "Kochi"),
                    (3, "Amit Verma", "amit@example.com", "Basic", "Delhi"),
                ],
            )
            conn.executemany(
                "INSERT INTO orders VALUES (?,?,?,?,?)",
                [
                    (1001, 1, "Wireless Earbuds", "Shipped", "2026-12-12"),
                    (1002, 1, "Phone Case", "Delivered", "2026-12-01"),
                    (2002, 2, "Smart Watch", "Refund Approved", None),
                    (3003, 3, "Laptop Stand", "Processing", "2026-12-15"),
                ],
            )
        conn.commit()