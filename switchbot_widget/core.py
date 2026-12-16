"""SwitchBot OpenAPI v1.1 client and XDG storage (no GTK dependency)."""

import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
import uuid


MAX_PINS = 50
MAX_ID = 120


class SwitchBotError(Exception):
    pass


def signature(token, secret, timestamp, nonce):
    return base64.b64encode(hmac.new(
        secret.encode(), (token + timestamp + nonce).encode(), hashlib.sha256
    ).digest()).decode()


def atomic_json(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".switchbot-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Store:
    def __init__(self, config=None, cache=None):
        self.config = Path(config) if config else Path(os.environ.get(
            "XDG_CONFIG_HOME", Path.home() / ".config")) / "switchbot-widget"
        self.cache = Path(cache) if cache else Path(os.environ.get(
            "XDG_CACHE_HOME", Path.home() / ".cache")) / "switchbot-widget"

    def credentials(self):
        token = os.environ.get("SWITCHBOT_TOKEN", "").strip()
        secret = os.environ.get("SWITCHBOT_SECRET", "").strip()
        if token and secret:
            return token, secret
        try:
            data = json.loads((self.config / "credentials.json").read_text(encoding="utf-8"))
            token, secret = data["token"].strip(), data["secret"].strip()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise SwitchBotError("設定画面でTokenとSecretを保存してください。") from None
        if not token or not secret:
            raise SwitchBotError("TokenとSecretの両方が必要です。")
        return token, secret

    def save_credentials(self, token, secret):
        if not token.strip() or not secret.strip():
            raise SwitchBotError("TokenとSecretの両方が必要です。")
        atomic_json(self.config / "credentials.json", {
            "token": token.strip(), "secret": secret.strip()})
        # A different account must never inherit the previous account's list.
        (self.cache / "catalog.json").unlink(missing_ok=True)

    def clear_credentials(self):
        (self.config / "credentials.json").unlink(missing_ok=True)
        (self.config / "pins.json").unlink(missing_ok=True)
        (self.cache / "catalog.json").unlink(missing_ok=True)

    def load_pins(self):
        """Pinned device/scene ids, in the order they were pinned."""
        try:
            data = json.loads((self.config / "pins.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(data, list):
            return []
        pins = []
        for item in data:
            if isinstance(item, str) and item and item not in pins:
                pins.append(item[:MAX_ID])
        return pins[:MAX_PINS]

    def set_pinned(self, item_id, pinned):
        item_id = str(item_id or "").strip()
        if not item_id or len(item_id) > MAX_ID:
            raise SwitchBotError("ピン留めするIDが不正です。")
        pins = [pin for pin in self.load_pins() if pin != item_id]
        if pinned:
            if len(pins) >= MAX_PINS:
                raise SwitchBotError(f"ピン留めは{MAX_PINS}件までです。")
            pins.append(item_id)
        atomic_json(self.config / "pins.json", pins)
        return pins

    def load_catalog(self):
        try:
            data = json.loads((self.cache / "catalog.json").read_text(encoding="utf-8"))
            if not isinstance(data, dict) or any(
                not isinstance(data.get(key), list) or
                any(not isinstance(item, dict) for item in data[key])
                for key in ("devices", "remotes", "scenes")
            ):
                return None
            return data
        except (OSError, ValueError):
            return None


class Client:
    base = "https://api.switch-bot.com/v1.1"

    def __init__(self, token, secret, opener=urlopen):
        self.token, self.secret, self.opener = token, secret, opener

    def request(self, method, path, body=None):
        timestamp, nonce = str(int(time.time() * 1000)), str(uuid.uuid4())
        request = Request(self.base + path, method=method,
                          data=json.dumps(body).encode() if body is not None else None,
                          headers={"Authorization": self.token,
                                   "sign": signature(self.token, self.secret, timestamp, nonce),
                                   "t": timestamp, "nonce": nonce,
                                   "Content-Type": "application/json; charset=utf-8"})
        try:
            with self.opener(request, timeout=15) as response:
                raw = response.read(1048577)
            if len(raw) > 1048576:
                raise SwitchBotError("API応答が大きすぎます。")
            data = json.loads(raw)
        except HTTPError as error:
            raise SwitchBotError(f"SwitchBot HTTP {error.code}。認証情報や接続を確認してください。") from None
        except (URLError, TimeoutError, OSError):
            raise SwitchBotError("SwitchBotに接続できません。ネットワークを確認してください。") from None
        except (ValueError, UnicodeError):
            raise SwitchBotError("SwitchBotの応答を読み取れませんでした。") from None
        if not isinstance(data, dict):
            raise SwitchBotError("SwitchBotの応答形式が不正です。")
        if data.get("statusCode") != 100:
            raise SwitchBotError(f"SwitchBot API エラー {data.get('statusCode', '?')}")
        # Some command responses report device failures inside a successful envelope.
        nested = data.get("body")
        if isinstance(nested, dict):
            for item in nested.get("items", []) or []:
                if isinstance(item, dict) and item.get("code", 100) not in (100, 200):
                    raise SwitchBotError(f"機器コマンド エラー {item['code']}")
        return data.get("body")

    def catalog(self):
        devices = self.request("GET", "/devices")
        scenes = self.request("GET", "/scenes")
        if not isinstance(devices, dict) or not isinstance(scenes, list):
            raise SwitchBotError("一覧の応答形式が不正です。")
        catalog = {"devices": devices.get("deviceList", []),
                   "remotes": devices.get("infraredRemoteList", []),
                   "scenes": scenes, "cachedAt": time.strftime("%Y-%m-%d %H:%M:%S")}
        for key in ("devices", "remotes", "scenes"):
            if not isinstance(catalog[key], list) or any(
                not isinstance(item, dict) for item in catalog[key]
            ):
                raise SwitchBotError("一覧の応答形式が不正です。")
        return catalog

    def power(self, device_id, on):
        if not device_id:
            raise SwitchBotError("機器IDがありません。")
        self.request("POST", f"/devices/{quote(device_id, safe='')}/commands", {
            "command": "turnOn" if on else "turnOff",
            "parameter": "default", "commandType": "command"})

    def scene(self, scene_id):
        if not scene_id:
            raise SwitchBotError("シーンIDがありません。")
        self.request("POST", f"/scenes/{quote(scene_id, safe='')}/execute")


# Explicit capabilities: sensors/locks/cameras/unknown models get no power buttons.
POWER_TYPES = {"Bot", "Plug", "Plug Mini (JP)", "Plug Mini (US)", "Plug Mini (EU)",
               "Plug Mini (IT)", "Color Bulb", "Strip Light", "Ceiling Light",
               "Ceiling Light Pro", "Humidifier", "Smart Fan",
               "Air Purifier VOC", "Air Purifier Table VOC",
               "Air Purifier PM2.5", "Air Purifier Table PM2.5"}
REMOTE_POWER_TYPES = {"TV", "Light", "Streamer", "Set Top Box", "DVD Player",
                      "Fan", "Projector", "Air Purifier", "Speaker", "Water Heater",
                      "Robot Vacuum Cleaner", "Camera", "Air Conditioner"}


def can_power(device, remote=False):
    if remote:
        # Learned ("DIY") remotes report e.g. "DIY Fan"; their power buttons
        # still answer the standard turnOn/turnOff commands.
        kind = str(device.get("remoteType") or "")
        if kind.startswith("DIY "):
            kind = kind[4:]
        return kind in REMOTE_POWER_TYPES
    return (device.get("deviceType") in POWER_TYPES and
            device.get("enableCloudService") is not False)
