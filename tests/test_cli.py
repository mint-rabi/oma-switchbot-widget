from argparse import Namespace
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from switchbot_widget.cli import MAX_ITEMS, MAX_TEXT, items, popup_items, run
from switchbot_widget.core import MAX_PINS, Store, SwitchBotError, atomic_json


def args(**values):
    base = {"list": False, "refresh": False, "power": None, "scene": None,
            "pin": None, "unpin": None, "demo": False}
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
        self.assertEqual(result, {"ok": True, "configured": False, "cachedAt": "", "items": [], "hidden": 0})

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


CATALOG = {"devices": [{"deviceId": "plug", "deviceName": "Plug", "deviceType": "Plug"},
                       {"deviceId": "meter", "deviceName": "Meter", "deviceType": "Meter"},
                       {"deviceId": "bulb", "deviceName": "Bulb", "deviceType": "Color Bulb"}],
           "remotes": [{"deviceId": "fan", "deviceName": "Fan", "remoteType": "DIY Fan"},
                       {"deviceId": "tv", "deviceName": "TV", "remoteType": "TV"},
                       {"deviceId": "other", "deviceName": "Other", "remoteType": "Others"}],
           "scenes": [{"sceneId": "night", "sceneName": "Night"}], "cachedAt": "now"}


@patch.dict(os.environ, {"SWITCHBOT_TOKEN": "", "SWITCHBOT_SECRET": ""})
class PinTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.store = Store(root / "config", root / "cache")
        atomic_json(self.store.cache / "catalog.json", CATALOG)

    def ids(self, result):
        return [row["id"] for row in result["items"]]

    def test_popup_hides_unoperable_devices(self):
        rows, hidden = popup_items(CATALOG, [])
        self.assertEqual([row["id"] for row in rows], ["plug", "bulb", "fan", "tv", "night"])
        self.assertEqual(hidden, 2)
        self.assertFalse(any(row["pinned"] for row in rows))

    def test_pins_come_first_in_pin_order(self):
        run(args(pin="night"), self.store)
        result = run(args(pin="tv"), self.store)
        self.assertEqual(self.ids(result), ["night", "tv", "plug", "bulb", "fan"])
        self.assertEqual([row["pinned"] for row in result["items"]], [True, True, False, False, False])
        self.assertEqual(self.ids(run(args(unpin="night"), self.store)), ["tv", "plug", "bulb", "fan", "night"])
        self.assertEqual(self.ids(run(args(list=True), self.store)), ["tv", "plug", "bulb", "fan", "night"])

    def test_pinning_hidden_or_unknown_id_does_not_show_it(self):
        result = run(args(pin="meter"), self.store)
        self.assertNotIn("meter", self.ids(result))
        self.assertEqual(result["hidden"], 2)

    def test_pin_storage_is_bounded_and_validated(self):
        self.assertFalse(run(args(pin=" "), self.store)["ok"])
        self.assertFalse(run(args(pin="x" * 500), self.store)["ok"])
        for index in range(MAX_PINS):
            self.store.set_pinned(f"id{index}", True)
        self.assertFalse(run(args(pin="one-more"), self.store)["ok"])
        self.store.set_pinned("id0", True)  # re-pinning moves it to the end, still allowed
        self.assertEqual(self.store.load_pins()[-1], "id0")

    def test_corrupt_pins_file_is_ignored(self):
        self.store.config.mkdir(parents=True)
        (self.store.config / "pins.json").write_text('{"not": "a list"}')
        self.assertEqual(self.store.load_pins(), [])
        (self.store.config / "pins.json").write_text('["tv", 3, "tv", ""]')
        self.assertEqual(self.store.load_pins(), ["tv"])

    def test_demo_does_not_write_pins(self):
        self.assertFalse(run(args(pin="demo-tv", demo=True), self.store)["ok"])
        self.assertFalse((self.store.config / "pins.json").exists())

    def test_clearing_credentials_clears_pins(self):
        self.store.save_credentials("t", "s")
        self.store.set_pinned("tv", True)
        self.store.save_credentials("t", "s")
        self.assertEqual(self.store.load_pins(), ["tv"])
        self.store.clear_credentials()
        self.assertEqual(self.store.load_pins(), [])
