import argparse
import json
import sys


def main():
    parser = argparse.ArgumentParser(description="Omarchy SwitchBot操作パネル")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--waybar", action="store_true", help="Waybar用のJSONを出力（API通信なし）")
    group.add_argument("--list", action="store_true", help="保存済みの一覧をJSONで出力（API通信なし）")
    group.add_argument("--refresh", action="store_true", help="一覧を取得し直してJSONで出力")
    group.add_argument("--power", nargs=2, metavar=("DEVICE_ID", "on|off"), help="機器の電源をON/OFFしてJSONで結果を出力")
    group.add_argument("--scene", metavar="SCENE_ID", help="手動シーンを実行してJSONで結果を出力")
    group.add_argument("--pin", metavar="ID", help="機器・シーンをポップアップ上部にピン留め（API通信なし）")
    group.add_argument("--unpin", metavar="ID", help="ピン留めを外す（API通信なし）")
    group.add_argument("--settings", action="store_true", help="認証情報の設定画面を開く")
    parser.add_argument("--demo", action="store_true", help="通信せずサンプルデータを使う")
    args = parser.parse_args()
    if args.waybar:
        print(json.dumps({"text": "󰟑", "tooltip": "SwitchBot 操作パネル", "class": "switchbot"}))
        return
    if args.list or args.refresh or args.power or args.scene or args.pin or args.unpin:
        from .cli import main as cli_main
        sys.exit(cli_main(args))
    try:
        from .ui import run
    except (ImportError, ValueError) as error:
        print(f"GTK4を読み込めません: {error}", file=sys.stderr)
        print("未インストールの場合: sudo pacman -S python-gobject gtk4", file=sys.stderr)
        sys.exit(1)
    sys.exit(run(args.demo, args.settings))


if __name__ == "__main__":
    main()
