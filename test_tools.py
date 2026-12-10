import unittest
from unittest.mock import patch

import tools

CUSTOMER = {"id": 1, "name": "Rahul Sharma", "email": "rahul@example.com", "plan": "Gold", "city": "Chennai"}
ORDER = {"order_id": 1001, "customer_id": 1, "item": "Wireless Earbuds", "status": "Shipped", "eta": "2026-12-12"}


class TestCRMTool(unittest.TestCase):
    @patch("tools.query")
    def test_customer_found(self, q):
        q.return_value = [CUSTOMER]
        r = tools.get_customer("Rahul")
        self.assertEqual(r["email"], "rahul@example.com")
        q.assert_called_once()

    @patch("tools.query")
    def test_customer_not_found(self, q):
        q.return_value = []
        self.assertIn("error", tools.get_customer("Nobody"))

    @patch("tools.query")
    def test_name_is_passed_as_parameter_not_in_sql(self, q):
        q.return_value = []
        tools.get_customer("x'; DROP TABLE customers;--")
        sql, params = q.call_args[0]
        self.assertNotIn("DROP", sql)
        self.assertIn("DROP", params[0])


class TestOrderTool(unittest.TestCase):
    @patch("tools.query")
    def test_order_found(self, q):
        q.return_value = [ORDER]
        r = tools.get_order_status(1001)
        self.assertEqual(r["status"], "Shipped")

    @patch("tools.query")
    def test_order_not_found(self, q):
        q.return_value = []
        self.assertIn("error", tools.get_order_status(9999))

    @patch("tools.query")
    def test_invalid_order_id_never_hits_db(self, q):
        self.assertIn("error", tools.get_order_status("abc"))
        q.assert_not_called()


class TestRunTool(unittest.TestCase):
    def test_unknown_tool(self):
        self.assertIn("error", tools.run_tool("delete_everything", "{}"))

    def test_bad_arguments(self):
        self.assertIn("error", tools.run_tool("get_customer", "not json"))
        self.assertIn("error", tools.run_tool("get_customer", '{"wrong": 1}'))

    @patch("tools.query")
    def test_dispatch_with_json_arguments(self, q):
        q.return_value = [ORDER]
        r = tools.run_tool("get_order_status", '{"order_id": 1001}')
        self.assertEqual(r["item"], "Wireless Earbuds")


if __name__ == "__main__":
    unittest.main()