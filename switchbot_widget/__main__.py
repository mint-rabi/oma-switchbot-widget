import argparse
import json
import sys


def main():
    parser = argparse.ArgumentParser(description="Omarchy SwitchBot操作パネル")
    parser.add_argument("--waybar", action="store_true", help="Waybar用のJSONを出力（API通信なし）")
    parser.add_argument("--demo", action="store_true", help="通信せずサンプル画面を表示")
    args = parser.parse_args()
    if args.waybar:
        print(json.dumps({"text": "󰠗", "tooltip": "SwitchBot 操作パネル", "class": "switchbot"}))
        return
    try:
        from .ui import run
    except (ImportError, ValueError) as error:
        print(f"GTK4を読み込めません: {error}", file=sys.stderr)
        print("未インストールの場合: sudo pacman -S python-gobject gtk4", file=sys.stderr)
        sys.exit(1)
    sys.exit(run(args.demo))


if __name__ == "__main__":
    main()
