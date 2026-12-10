import json

from db import query


def get_customer(name: str) -> dict:
    rows = query(
        "SELECT id, name, email, plan, city FROM customers WHERE LOWER(name) LIKE ?",
        (f"%{str(name).lower().strip()}%",),
    )
    return rows[0] if rows else {"error": f"Customer '{name}' not found"}


def get_order_status(order_id) -> dict:
    try:
        oid = int(order_id)
    except (TypeError, ValueError):
        return {"error": f"Invalid order id '{order_id}'"}
    rows = query("SELECT order_id, customer_id, item, status, eta FROM orders WHERE order_id = ?", (oid,))
    return rows[0] if rows else {"error": f"Order {oid} not found"}


REGISTRY = {"get_customer": get_customer, "get_order_status": get_order_status}

TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "get_customer",
        "description": "Look up a customer in the CRM by name. Returns email, plan and city.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
    }},
    {"type": "function", "function": {
        "name": "get_order_status",
        "description": "Get the status, item and ETA of an order by its numeric order id.",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "integer"}}, "required": ["order_id"]},
    }},
]


def run_tool(name: str, arguments: str) -> dict:
    fn = REGISTRY.get(name)
    if not fn:
        return {"error": f"Unknown tool '{name}'"}
    try:
        return fn(**json.loads(arguments or "{}"))
    except (TypeError, ValueError):
        return {"error": "Invalid tool arguments"}