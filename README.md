# omarchy-switchbot-widget

Omarchyのバーから開くSwitchBot操作パネル。既存の `windows-swtichbot-controller` のAPI認証・機器一覧・電源操作・手動シーン実行を参考にしています。バーのポップアップはOmarchyシェル（Quickshell）のQMLプラグイン、API通信と設定画面はPython（設定画面はGTK4）で実装しています。WebサーバーやNode.js、ビルドは不要です。

## できること

- バーのアイコンから開くポップアップで、機器・赤外線リモコンのON/OFFと手動シーンの実行（外側をクリックすると閉じます）
- 手動シーンはスマホ側で作成したグループの操作にも利用できます
- よく使う機器・シーンのピン留め（ポップアップ上部の「ピン留め」欄に表示）
- 電源操作できない機器（センサー、ハブ、ロックなど）はポップアップに表示しません。非表示の件数はポップアップ下部に表示します
- 一覧のローカルキャッシュと手動更新
- Token / Secretの設定・削除（設定ウィンドウ）
- 名前・機種による検索（設定ウィンドウ側の一覧）
- API通信なしのデモ表示

## インストール（Omarchy側）

このリポジトリをOmarchyのPCにコピーまたはcloneして実行します。Python 3.10以降が必要です。

```bash
sudo pacman -S --needed python python-gobject gtk4
bash install.sh
~/.local/bin/omarchy-switchbot
```

設定ウィンドウの「設定」タブでSwitchBotのToken / Secretを保存し、バーのポップアップの更新ボタンで機器とシーンを取得してください。設定ウィンドウは `~/.local/bin/omarchy-switchbot --settings`、ポップアップの歯車ボタン、またはバーのアイコンの右クリックで開きます。認証情報はチャットやリポジトリに書かず、パネル内で入力してください。

Token / SecretはSwitchBotアプリの開発者向けオプションで取得できます。アプリV9以降は「プロフィール → 設定 → アプリについて」でバージョンを10回タップし、「開発者向けオプション → トークンを取得」を開きます。[公式API手順](https://github.com/OpenWonderLabs/SwitchBotAPI#getting-started)

画面だけ試す場合：

```bash
~/.local/bin/omarchy-switchbot --demo
# インストール前でも実行可能
python3 -m switchbot_widget --demo
```

## バーに追加

現在のOmarchy（4.6.1で確認）のバーはWaybarではなくOmarchyシェル（Quickshell）です。`install.sh` が `~/.config/omarchy/plugins/switchbot-panel/` にバー用プラグイン（`integrations/omarchy-plugin/`）をコピーするので、次のコマンドでバーに置きます。

```bash
omarchy bar put switchbot.panel --section right
```

インストール直後に「not a known widget」と出た場合は、シェルがプラグインを読み込むまで数秒待ってからもう一度実行してください。プラグインを更新したあと動作が変わらない場合は `omarchy restart shell` を実行します。

- 左クリック：ポップアップを開閉します。開いたときは保存済みの一覧を表示するだけで、APIには通信しません
- 更新ボタン（󰑐）：SwitchBot APIから一覧を取得し直します
- ピンボタン（󰤱 / 󰐃）：その機器・シーンを上部の「ピン留め」欄に固定します。もう一度押すと外れます。ピン留めした順に並び、APIには通信しません
- 歯車ボタン（󰒓）または右クリック：Token / Secretの設定ウィンドウを開きます

キーボードショートカットから開く場合は、`~/.config/hypr/bindings.lua` に `omarchy-shell switchbot.panel toggle` を実行するバインドを追加します。外すときは `~/.config/omarchy/shell.json` の `bar.layout` から `switchbot.panel` を削除するか、`omarchy plugin disable switchbot.panel` を実行します。

ポップアップは `omarchy-switchbot` の次のコマンドを引数の配列で直接起動し（シェルは経由しません）、1行のJSONを受け取ります。

```bash
omarchy-switchbot --list                 # 保存済みの一覧（API通信なし）
omarchy-switchbot --refresh              # 一覧を取得し直す
omarchy-switchbot --power <機器ID> on|off
omarchy-switchbot --scene <シーンID>
omarchy-switchbot --pin <ID> / --unpin <ID>   # ピン留め（API通信なし）
```

### Waybarを使っている場合

Waybarが入っている環境では、`~/.config/waybar/config.jsonc` のトップレベルに `integrations/waybar.jsonc` の `custom/switchbot` 設定を追加し（隣接する項目との間にカンマが必要です）、`modules-right` に `"custom/switchbot"` を追加します。

```jsonc
"custom/switchbot": {
  "exec": "$HOME/.local/bin/omarchy-switchbot --waybar",
  "return-type": "json",
  "interval": "once",
  "on-click": "$HOME/.local/bin/omarchy-switchbot",
  "tooltip": true
},
```

反映は `pkill -SIGUSR2 waybar` で行います。`omarchy-refresh-waybar` は設定を初期状態に戻すコマンドなので使わないでください。

## 設定ウィンドウのフローティング表示（任意）

`integrations/hyprland.lua` のルールを `~/.config/hypr/hyprland.lua` の末尾に追加すると、設定ウィンドウが画面中央にフローティング表示されます（Omarchyの `o.window` ヘルパーを使っています）。

```lua
o.window("^org\\.omarchy\\.SwitchBotWidget(\\.Demo)?$", { float = true, center = true, size = { 460, 540 } })
```

追加後は `hyprctl reload` と `hyprctl configerrors` で確認します。アプリIDが合わない場合は `hyprctl clients` でclassを確認してください。[Hyprland公式ウィンドウルール](https://wiki.hypr.land/Configuring/Basics/Window-Rules/)

## 保存先と認証

- 設定：`~/.config/switchbot-widget/credentials.json`
- 一覧：`~/.cache/switchbot-widget/catalog.json`
- ピン留め：`~/.config/switchbot-widget/pins.json`（最大50件。認証情報を削除すると一緒に消えます）
- アプリ：`~/.local/share/omarchy-switchbot-widget/`
- 起動コマンド：`~/.local/bin/omarchy-switchbot`

`XDG_CONFIG_HOME` / `XDG_CACHE_HOME` / `XDG_DATA_HOME` に対応しています。Linuxでは認証情報をパーミッション `0600`、新規設定フォルダーを `0700` で作成します。Windows版のDPAPI暗号化ファイルは移行できません。この版の保存形式は平文なので、ディスク暗号化等はOSの設定に従います。

`SWITCHBOT_TOKEN` と `SWITCHBOT_SECRET` の両環境変数がある場合は、保存済み設定より優先されます。画面での保存・削除は環境変数を変更しません。別アカウントの環境変数に切り替えたら「更新」で一覧を取り直してください。

## 操作上の制限

OpenAPI v1.1を利用します。BLE直結には対応していません。必要な機器ではSwitchBotアプリからクラウドサービスを有効にしてください。

ON/OFFボタンはBot、Plug / Plug Mini、Color Bulb、Strip Light、Ceiling Light / Pro、Humidifier、Smart Fanおよび既知の赤外線リモコン種別に表示します。センサー、ロック、未対応機種、クラウドサービス無効の機器には表示しません。Botの押下モードやエアコンの詳細設定など、汎用ON/OFFで扱えない操作は手動シーンに登録して実行してください。

一覧は電源状態ではありません。操作成功の表示はAPIへの送信成功を表し、実際の通電や赤外線の到達を検知するものではありません。自動ポーリングはせず「更新」時だけ一覧を取得します。通信失敗時は保存済み一覧を維持します。グループがAPI一覧に出ない場合は手動シーンを利用してください。

## 検証

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q switchbot_widget
python3 -m switchbot_widget --waybar
```

APIテストは通信をモック化しており実機を操作しません。GTK画面とHyprland / バー連携はOmarchy上で `--demo` を使って確認してください。

## アンインストール

```bash
rm -r -- "${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-switchbot-widget"
rm -- "$HOME/.local/bin/omarchy-switchbot"
rm -- "${XDG_DATA_HOME:-$HOME/.local/share}/applications/omarchy-switchbot.desktop"
rm -r -- "${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/switchbot-panel"
```

バー（`shell.json` の `switchbot.panel`）/ Waybar / Hyprlandに追加した設定は手動で戻してください。認証情報は設定画面から削除できます。
