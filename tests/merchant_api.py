"""商戶 API 測試。對 A 與 B 執行完全相同的內容，網址由環境變數 MERCHANT_URL 指定。

用法：MERCHANT_URL=http://127.0.0.1:8081 python3 tests/merchant_api.py
"""
import http.cookiejar
import json
import os
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid

URL = os.environ["MERCHANT_URL"]
PROFILE = {"name": "測試<b>者</b>", "phone": "0000-111-222", "address": "虛擬市測試區範例街1號"}
RECIPIENT = {"name": "收件人", "phone": "0000-333-444", "address": "虛擬市測試區虛構路2號"}


class Client:
    def __init__(self):
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))

    def call(self, method, path, body=None, content_type="application/json"):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(URL + path, data, {"Content-Type": content_type}, method=method)
        try:
            with self.opener.open(request, timeout=20) as r:
                text = r.read().decode()
                return r.status, json.loads(text) if text else None
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()


def new_member():
    client, username = Client(), "t_" + uuid.uuid4().hex[:12]
    status, created = client.call("POST", "/api/register",
                                  {"username": username, "password": "correct-horse", "profile": PROFILE})
    assert status == 201, (status, created)
    status, _ = client.call("POST", "/api/login", {"username": username, "password": "correct-horse"})
    assert status == 204, status
    return client, username, created["id"]


class MerchantApi(unittest.TestCase):
    def test_register_login_profile_logout(self):
        client, username, member_id = new_member()
        self.assertEqual((200, {"id": member_id, "username": username, "profile": PROFILE}), client.call("GET", "/api/me"))
        self.assertEqual(204, client.call("POST", "/api/logout")[0])
        self.assertEqual(401, client.call("GET", "/api/me")[0])

    def test_register_rejects_bad_input(self):
        ok = {"username": "t_" + uuid.uuid4().hex[:12], "password": "correct-horse", "profile": PROFILE}
        for change in ({"username": "a b"}, {"username": None}, {"password": "short"}, {"password": "密" * 25}, {"profile": None},
                       {"profile": {**PROFILE, "name": ""}}, {"profile": {**PROFILE, "address": "x" * 201}}):
            with self.subTest(change):
                self.assertEqual(400, Client().call("POST", "/api/register", {**ok, **change})[0])
        self.assertEqual(201, Client().call("POST", "/api/register", ok)[0])
        self.assertEqual(409, Client().call("POST", "/api/register", ok)[0])

    def test_wrong_password_and_unknown_user(self):
        _, username, _ = new_member()
        for name in (username, "nobody_here"):
            self.assertEqual(401, Client().call("POST", "/api/login", {"username": name, "password": "wrong"})[0])

    def test_login_only_accepts_json(self):
        self.assertEqual(415, Client().call("POST", "/api/login", {}, "text/plain")[0])

    def test_order_flow(self):
        client, _, _ = new_member()
        products = client.call("GET", "/api/products")[1]
        product = products[0]
        status, created = client.call("POST", "/api/orders",
                                      {"productId": product["id"], "quantity": 2, "recipient": RECIPIENT})
        self.assertEqual(201, status)
        client.call("POST", "/api/orders", {"productId": products[1]["id"], "quantity": 1, "recipient": RECIPIENT})

        self.assertEqual(2, len(client.call("GET", "/api/orders")[1]))
        found = client.call("GET", "/api/orders?keyword=" + urllib.parse.quote(product["name"][:2]))[1]
        self.assertEqual([created["id"]], [o["id"] for o in found])
        self.assertEqual({"id", "product", "quantity", "total", "status", "createdAt"}, set(found[0]))

        status, detail = client.call("GET", f"/api/orders/{created['id']}")
        self.assertEqual(200, status)
        self.assertEqual(RECIPIENT, detail["recipient"])
        self.assertEqual((product["name"], 2, product["price"] * 2), (detail["product"], detail["quantity"], detail["total"]))

    def test_order_rejects_bad_input(self):
        client, _, _ = new_member()
        ok = {"productId": 1, "quantity": 1, "recipient": RECIPIENT}
        for change in ({"productId": 999999}, {"quantity": 0}, {"quantity": 100}, {"recipient": None}):
            with self.subTest(change):
                self.assertEqual(400, client.call("POST", "/api/orders", {**ok, **change})[0])
        self.assertEqual(404, client.call("GET", "/api/orders/999999999")[0])

    def test_login_required(self):
        for method, path in (("GET", "/api/me"), ("GET", "/api/orders"), ("GET", "/api/orders/1"), ("POST", "/api/orders"),
                             ("POST", "/api/logout"), ("GET", "/api/admin/members"), ("GET", "/api/admin/orders")):
            with self.subTest(path):
                self.assertEqual(401, Client().call(method, path)[0])

    def test_admin_sees_members_and_member_is_rejected(self):
        client, username, member_id = new_member()
        order = client.call("POST", "/api/orders", {"productId": 1, "quantity": 1, "recipient": RECIPIENT})[1]["id"]
        for path in ("/api/admin/members", "/api/admin/orders"):
            self.assertEqual(403, client.call("GET", path)[0])
        self.assertEqual(401, Client().call("POST", "/api/admin/login", {"username": username, "password": "correct-horse"})[0])

        admin = Client()
        self.assertEqual(204, admin.call("POST", "/api/admin/login",
                                         {"username": os.environ["ADMIN_USER"], "password": os.environ["ADMIN_PASSWORD"]})[0])
        members = admin.call("GET", "/api/admin/members")[1]
        self.assertIn({"id": member_id, "username": username, "profile": PROFILE}, members)
        orders = admin.call("GET", "/api/admin/orders")[1]
        self.assertEqual([RECIPIENT], [o["recipient"] for o in orders if o["id"] == order])
        self.assertEqual(403, admin.call("GET", "/api/me")[0])


if __name__ == "__main__":
    unittest.main()
