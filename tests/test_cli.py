from argparse import Namespace
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from switchbot_widget.cli import MAX_ITEMS, MAX_TEXT, items, run
from switchbot_widget.core import Store, SwitchBotError


def args(**values):
    base = {"list": False, "refresh": False, "power": None, "scene": None, "demo": False}
    base.update(values)
    return Namespace(**base)


class FakeClient:
    def __init__(self, error=None):
        self.calls, self.error = [], error

    def catalog(self):
        return {"devices": [{"deviceId": "d1", "deviceName": "Plug", "deviceType": "Plug"}],
                "remotes": [], "scenes": [{"sceneId": "s1", "sceneName": "Night"}], "cachedAt": "now"}

    def power(self, device_id, on):
        if self.error:
            raise self.error
        self.calls.append(("power", device_id, on))

    def scene(self, scene_id):
        self.calls.append(("scene", scene_id))


@patch.dict(os.environ, {"SWITCHBOT_TOKEN": "", "SWITCHBOT_SECRET": ""})
class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.store = Store(root / "config", root / "cache")

    def test_items_flatten_and_bound(self):
        rows = items({"devices": [{"deviceId": "d", "deviceName": "x" * 500, "deviceType": "Meter"}],
                      "remotes": [{"deviceId": "r", "remoteType": "TV"}],
                      "scenes": [{"sceneId": "s", "sceneName": "Night"}, {"sceneName": "no id"}]})
        self.assertEqual([row["kind"] for row in rows], ["device", "device", "scene"])
        self.assertEqual(len(rows[0]["name"]), MAX_TEXT)
        self.assertFalse(rows[0]["power"])
        self.assertTrue(rows[1]["power"])
        self.assertEqual(rows[1]["detail"], "IR · TV")
        many = items({"scenes": [{"sceneId": str(i)} for i in range(MAX_ITEMS + 5)]})
        self.assertEqual(len(many), MAX_ITEMS)

    def test_list_without_credentials_is_offline(self):
        result = run(args(list=True), self.store)
        self.assertEqual(result, {"ok": True, "configured": False, "cachedAt": "", "items": []})

    def test_refresh_saves_catalog(self):
        self.store.save_credentials("t", "s")
        result = run(args(refresh=True), self.store, FakeClient())
        self.assertTrue(result["configured"])
        self.assertEqual([row["id"] for row in result["items"]], ["d1", "s1"])
        self.assertEqual(self.store.load_catalog()["cachedAt"], "now")

    def test_power_scene_and_errors(self):
        client = FakeClient()
        self.assertTrue(run(args(power=["d1", "on"]), self.store, client)["ok"])
        self.assertTrue(run(args(scene="s1"), self.store, client)["ok"])
        self.assertEqual(client.calls, [("power", "d1", True), ("scene", "s1")])
        self.assertFalse(run(args(power=["d1", "maybe"]), self.store, client)["ok"])
        failed = run(args(power=["d1", "off"]), self.store, FakeClient(SwitchBotError("API エラー")))
        self.assertEqual(failed, {"ok": False, "error": "API エラー"})
        hidden = run(args(scene=None, power=["d1", "off"]), self.store, FakeClient(RuntimeError("secret")))
        self.assertNotIn("secret", hidden["error"])

    def test_missing_credentials_reported(self):
        result = run(args(power=["d1", "on"]), self.store)
        self.assertFalse(result["ok"])

    def test_demo_never_needs_credentials(self):
        self.assertTrue(run(args(scene="demo-night", demo=True), self.store)["ok"])
        self.assertTrue(run(args(list=True, demo=True), self.store)["items"])
