"""JSON commands for the Omarchy bar popup (no GTK dependency).

Every command prints exactly one JSON object on stdout:
{"ok": true, ...} on success or {"ok": false, "error": "..."} on failure.
"""

import json

from .core import Client, Store, SwitchBotError, atomic_json, can_power


DEMO = {
    "devices": [
        {"deviceId": "demo-light", "deviceName": "リビングの照明", "deviceType": "Color Bulb"},
        {"deviceId": "demo-plug", "deviceName": "デスクの電源", "deviceType": "Plug Mini (JP)"},
        {"deviceId": "demo-meter", "deviceName": "温湿度計", "deviceType": "Meter"}],
    "remotes": [{"deviceId": "demo-tv", "deviceName": "テレビ", "remoteType": "TV"}],
    "scenes": [{"sceneId": "demo-night", "sceneName": "おやすみ"},
               {"sceneId": "demo-home", "sceneName": "ただいま"}],
    "cachedAt": "デモデータ"}

MAX_ITEMS = 300
MAX_TEXT = 120


def _text(value, fallback):
    text = str(value).strip() if value is not None else ""
    return (text or fallback)[:MAX_TEXT]


def items(catalog):
    """Flatten a catalog into the rows the popup draws, bounded in size."""
    catalog = catalog or {}
    rows = []
    for device in catalog.get("devices", []):
        rows.append({"kind": "device", "id": _text(device.get("deviceId"), ""),
                     "name": _text(device.get("deviceName"), "名前なし"),
                     "detail": _text(device.get("deviceType"), "不明"),
                     "power": can_power(device)})
    for remote in catalog.get("remotes", []):
        rows.append({"kind": "device", "id": _text(remote.get("deviceId"), ""),
                     "name": _text(remote.get("deviceName"), "名前なし"),
                     "detail": "IR · " + _text(remote.get("remoteType"), "不明"),
                     "power": can_power(remote, remote=True)})
    for scene in catalog.get("scenes", []):
        rows.append({"kind": "scene", "id": _text(scene.get("sceneId"), ""),
                     "name": _text(scene.get("sceneName"), "名前なし"),
                     "detail": "手動シーン", "power": False})
    return [row for row in rows if row["id"]][:MAX_ITEMS]


def popup_items(catalog, pins):
    """Rows for the popup: operable only, pinned first in pin order.

    Returns (rows, hidden) where hidden counts devices without power control.
    """
    rows = items(catalog)
    operable = [row for row in rows if row["kind"] == "scene" or row["power"]]
    order = {pin: index for index, pin in enumerate(pins)}
    for row in operable:
        row["pinned"] = row["id"] in order
    pinned = sorted((row for row in operable if row["pinned"]), key=lambda row: order[row["id"]])
    rest = [row for row in operable if not row["pinned"]]
    return pinned + rest, len(rows) - len(operable)


def listing(store, catalog):
    try:
        store.credentials()
        configured = True
    except SwitchBotError:
        configured = False
    rows, hidden = popup_items(catalog, store.load_pins())
    return {"ok": True, "configured": configured,
            "cachedAt": _text((catalog or {}).get("cachedAt"), "") if catalog else "",
            "items": rows, "hidden": hidden}


def run(args, store=None, client=None):
    """Execute one popup command and return the JSON-able result."""
    store = store or Store()
    try:
        if args.list:
            return listing(store, DEMO if args.demo else store.load_catalog())
        if args.pin or args.unpin:
            if args.demo:
                return {"ok": False, "error": "デモではピン留めを保存しません。"}
            store.set_pinned(args.pin or args.unpin, bool(args.pin))
            return listing(store, store.load_catalog())
        if args.demo:
            if args.refresh:
                return listing(store, DEMO)
            return {"ok": True, "message": "デモ: 送信は行いません"}
        client = client or Client(*store.credentials())
        if args.refresh:
            catalog = client.catalog()
            atomic_json(store.cache / "catalog.json", catalog)
            return listing(store, catalog)
        if args.power:
            device_id, state = args.power
            if state not in ("on", "off"):
                raise SwitchBotError("on または off を指定してください。")
            client.power(device_id, state == "on")
            return {"ok": True, "message": "ON を送信しました" if state == "on" else "OFF を送信しました"}
        if args.scene:
            client.scene(args.scene)
            return {"ok": True, "message": "シーンを実行しました"}
    except SwitchBotError as error:
        return {"ok": False, "error": str(error)}
    except Exception:
        return {"ok": False, "error": "予期しないエラーが発生しました。"}
    return {"ok": False, "error": "コマンドが指定されていません。"}


def main(args):
    result = run(args)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1
