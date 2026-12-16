import base64
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from switchbot_widget.core import Client, Store, SwitchBotError, atomic_json, can_power, signature


class ClientTests(unittest.TestCase):
    def client(self, response):
        self.requests = []
        def opener(request, timeout):
            self.requests.append(request)
            self.assertEqual(timeout, 15)
            return io.BytesIO(json.dumps(response).encode())
        return Client("test-token", "test-secret", opener)

    def test_signing_and_power_payload(self):
        client = self.client({"statusCode": 100, "body": {}})
        client.power("device/1", True)
        request = self.requests[0]
        self.assertEqual(request.full_url, "https://api.switch-bot.com/v1.1/devices/device%2F1/commands")
        self.assertEqual(request.method, "POST")
        self.assertEqual(json.loads(request.data), {
            "command": "turnOn", "parameter": "default", "commandType": "command"})
        headers = {key.lower(): value for key, value in request.header_items()}
        expected = base64.b64encode(hmac.new(b"test-secret", (
            "test-token" + headers["t"] + headers["nonce"]).encode(), hashlib.sha256).digest()).decode()
        self.assertEqual(headers["sign"], expected)
        self.assertEqual(headers["authorization"], "test-token")

    def test_scene_and_off(self):
        client = self.client({"statusCode": 100})
        client.scene("scene 1")
        client.power("device", False)
        self.assertTrue(self.requests[0].full_url.endswith("/scenes/scene%201/execute"))
        self.assertEqual(self.requests[0].method, "POST")
        self.assertEqual(json.loads(self.requests[1].data)["command"], "turnOff")

    def test_api_error_and_nested_error(self):
        for response in ({"statusCode": 190}, {"statusCode": 100, "body": {"items": [{"code": 161}]}}):
            with self.assertRaises(SwitchBotError):
                self.client(response).power("device", True)

    def test_connection_http_and_invalid_json(self):
        for error in (URLError("secret should not leak"),
                      HTTPError("url", 401, "secret should not leak", {}, None)):
            def opener(*args, **kwargs):
                raise error
            with self.assertRaises(SwitchBotError) as caught:
                Client("token", "secret", opener).request("GET", "/devices")
            self.assertNotIn("secret", str(caught.exception))
        with self.assertRaises(SwitchBotError):
            Client("t", "s", lambda *a, **k: io.BytesIO(b"not json")).request("GET", "/devices")

    def test_catalog(self):
        bodies = iter([{"deviceList": [{"deviceId": "1"}], "infraredRemoteList": []},
                       [{"sceneId": "s1"}]])
        client = Client("t", "s", lambda *a, **k: io.BytesIO(json.dumps(
            {"statusCode": 100, "body": next(bodies)}).encode()))
        catalog = client.catalog()
        self.assertEqual(catalog["devices"][0]["deviceId"], "1")
        self.assertEqual(catalog["scenes"][0]["sceneId"], "s1")
        self.assertEqual(catalog["remotes"], [])

    def test_missing_ids_and_malformed_catalog(self):
        with self.assertRaises(SwitchBotError):
            self.client({}).scene("")
        with self.assertRaises(SwitchBotError):
            self.client({}).power(None, True)
        with self.assertRaises(SwitchBotError):
            self.client({"statusCode": 100, "body": None}).catalog()


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.store = Store(root / "config", root / "cache")

    @patch.dict(os.environ, {"SWITCHBOT_TOKEN": "", "SWITCHBOT_SECRET": ""})
    def test_credentials_cache_and_clear(self):
        self.store.save_credentials(" token ", " secret ")
        self.assertEqual(self.store.credentials(), ("token", "secret"))
        catalog = {"devices": [], "remotes": [], "scenes": [], "cachedAt": "now"}
        atomic_json(self.store.cache / "catalog.json", catalog)
        self.assertEqual(self.store.load_catalog(), catalog)
        self.store.save_credentials("next", "account")
        self.assertIsNone(self.store.load_catalog())
        self.store.clear_credentials()
        with self.assertRaises(SwitchBotError):
            self.store.credentials()

    @patch.dict(os.environ, {"SWITCHBOT_TOKEN": "env-token", "SWITCHBOT_SECRET": "env-secret"})
    def test_environment(self):
        self.assertEqual(self.store.credentials(), ("env-token", "env-secret"))

    def test_invalid_cache_and_credentials(self):
        atomic_json(self.store.cache / "catalog.json", {"devices": "invalid"})
        self.assertIsNone(self.store.load_catalog())
        with self.assertRaises(SwitchBotError):
            self.store.save_credentials("", "secret")

    @unittest.skipIf(os.name == "nt", "POSIX permissions")
    def test_private_permissions(self):
        self.store.save_credentials("t", "s")
        self.assertEqual((self.store.config / "credentials.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.store.config.stat().st_mode & 0o777, 0o700)

    def test_capability_filter(self):
        self.assertTrue(can_power({"deviceType": "Plug Mini (JP)"}))
        self.assertTrue(can_power({"deviceType": "Air Purifier Table VOC"}))
        self.assertFalse(can_power({"deviceType": "Plug", "enableCloudService": False}))
        for kind in ("Meter", "Lock", "Hub 2", "Unknown", "Indoor Cam"):
            self.assertFalse(can_power({"deviceType": kind}))
        self.assertTrue(can_power({"remoteType": "TV"}, remote=True))
        self.assertFalse(can_power({"remoteType": "Others"}, remote=True))
        self.assertTrue(can_power({"remoteType": "DIY Fan"}, remote=True))
        self.assertFalse(can_power({"remoteType": "DIY Others"}, remote=True))


if __name__ == "__main__":
    unittest.main()
