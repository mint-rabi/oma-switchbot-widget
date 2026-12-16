# oma-switchbot-widget

Omarchyのバーから開くSwitchBot操作パネルです。Omarchyシェルのプラグイン（`mint-rabi.switchbot`）として動き、バーのアイコンをクリックするとポップアップで機器のON/OFFや手動シーンの実行ができます。

API通信と認証情報の設定ウィンドウはPythonで実装しています（設定ウィンドウはGTK4）。このPythonコードはプラグインのフォルダーに同梱されています。そのため、インストール・更新・削除はすべて `omarchy plugin` コマンドで行えます。既存の `windows-swtichbot-controller` のAPI認証・機器一覧・電源操作・手動シーン実行を参考にしています。

## できること

- バーのアイコンから開くポップアップで、機器・赤外線リモコンのON/OFFと手動シーンの実行（外側をクリックすると閉じます）
- 手動シーンはスマホ側で作成したグループの操作にも利用できます
- よく使う機器・シーンのピン留め（ポップアップ上部の「ピン留め」欄に表示）
- 電源操作できない機器（センサー、ハブ、ロックなど）はポップアップに表示しません。非表示の件数はポップアップ下部に表示します
- 一覧のローカルキャッシュと手動更新
- Token / Secretの設定・削除（設定ウィンドウ）
- API通信なしのデモ表示

## 必要なもの

- Omarchy（4.6.1で確認）。バーがOmarchyシェル（Quickshell）の版が対象です
- `python3`（3.10以降）。設定ウィンドウには `python-gobject` と `gtk4` も必要です。Omarchyに入っていない場合は次で追加します

```bash
omarchy pkg add python python-gobject gtk4
```

## インストール

```bash
omarchy plugin add https://github.com/mint-rabi/oma-switchbot-widget.git --enable
```

リポジトリが `~/.config/omarchy/plugins/mint-rabi.switchbot/` にcloneされ、バーの右側にアイコンが置かれます。途中で確認を求められます。`--yes` を付けると確認を省略します（場所の選択も省略され、右側に置かれます）。インストール時に実行されるスクリプトはありません。

場所を変えるときは `omarchy bar move mint-rabi.switchbot --section left` のように実行します。

### 初期設定

1. バーのアイコンを右クリック（またはポップアップの歯車ボタン）で設定ウィンドウを開きます
2. 「設定」タブでSwitchBotのToken / Secretを保存します
3. ポップアップの更新ボタンで機器とシーンを取得します

Token / SecretはSwitchBotアプリの開発者向けオプションで取得できます。アプリV9以降は「プロフィール → 設定 → アプリについて」でバージョンを10回タップし、「開発者向けオプション → トークンを取得」を開きます。[公式API手順](https://github.com/OpenWonderLabs/SwitchBotAPI#getting-started)。認証情報はチャットやリポジトリに書かず、設定ウィンドウで入力してください。

## 更新

```bash
omarchy plugin update mint-rabi.switchbot
```

差分を表示してから取り込みます。プラグインのフォルダーを手で編集していると更新は拒否されます。保存すると自動で読み込み直されますが、動作が変わらない場合は `omarchy restart shell` を実行します。

## アンインストール

```bash
omarchy plugin remove mint-rabi.switchbot
```

バーから外し、プラグインのフォルダーを削除します。認証情報・一覧・ピン留めは残るので、不要なら削除します（先に設定ウィンドウで「保存した認証情報を削除」を押しても同じです）。

```bash
rm -r -- "${XDG_CONFIG_HOME:-$HOME/.config}/switchbot-widget" "${XDG_CACHE_HOME:-$HOME/.cache}/switchbot-widget"
```

設定ウィンドウ用のHyprlandのルールを追加していた場合は、`~/.config/hypr/hyprland.lua` から手で消してください。

## 操作

- 左クリック：ポップアップを開閉します。開いたときは保存済みの一覧を表示するだけで、APIには通信しません
- 更新ボタン（󰑐）：SwitchBot APIから一覧を取得し直します
- ピンボタン（󰤱 / 󰐃）：その機器・シーンを上部の「ピン留め」欄に固定します。もう一度押すと外れます。ピン留めした順に並び、APIには通信しません
- 歯車ボタン（󰒓）または右クリック：Token / Secretの設定ウィンドウを開きます

キーボードショートカットから開く場合は、`~/.config/hypr/bindings.lua` に `omarchy-shell mint-rabi.switchbot toggle` を実行するバインドを追加します。

画面だけ試す場合は、プラグインのフォルダーで次を実行します。

```bash
cd ~/.config/omarchy/plugins/mint-rabi.switchbot
python3 -B bin/omarchy-switchbot --demo --settings
```

### ポップアップが使うコマンド

ポップアップは同梱の `bin/omarchy-switchbot` を `python3 -I -B` で、引数の配列として直接起動します（シェルは経由しません）。結果は1行のJSONで受け取ります。`-B` はcloneしたフォルダーに `__pycache__` を作らないためです。

```bash
bin/omarchy-switchbot --list                 # 保存済みの一覧（API通信なし）
bin/omarchy-switchbot --refresh              # 一覧を取得し直す
bin/omarchy-switchbot --power <機器ID> on|off
bin/omarchy-switchbot --scene <シーンID>
bin/omarchy-switchbot --pin <ID> / --unpin <ID>   # ピン留め（API通信なし）
bin/omarchy-switchbot --settings             # 設定ウィンドウ
```

## 設定ウィンドウのフローティング表示（任意）

`integrations/hyprland.lua` のルールを `~/.config/hypr/hyprland.lua` の末尾に追加すると、設定ウィンドウが画面中央にフローティング表示されます（Omarchyの `o.window` ヘルパーを使っています）。

```lua
o.window("^org\\.omarchy\\.SwitchBotWidget(\\.Demo)?$", { float = true, center = true, size = { 460, 540 } })
```

追加後は `hyprctl reload` と `hyprctl configerrors` で確認します。[Hyprland公式ウィンドウルール](https://wiki.hypr.land/Configuring/Basics/Window-Rules/)

## 保存先と認証

- プラグイン：`~/.config/omarchy/plugins/mint-rabi.switchbot/`（`omarchy plugin` が管理）
- 認証情報：`~/.config/switchbot-widget/credentials.json`
- 一覧：`~/.cache/switchbot-widget/catalog.json`
- ピン留め：`~/.config/switchbot-widget/pins.json`（最大50件。認証情報を削除すると一緒に消えます）

`XDG_CONFIG_HOME` / `XDG_CACHE_HOME` に対応しています。Linuxでは認証情報をパーミッション `0600`、新規設定フォルダーを `0700` で作成します。Windows版のDPAPI暗号化ファイルは移行できません。この版の保存形式は平文なので、ディスク暗号化等はOSの設定に従います。

`SWITCHBOT_TOKEN` と `SWITCHBOT_SECRET` の両環境変数がある場合は、保存済み設定より優先されます。画面での保存・削除は環境変数を変更しません。別アカウントの環境変数に切り替えたら「更新」で一覧を取り直してください。

## 操作上の制限

OpenAPI v1.1を利用します。BLE直結には対応していません。必要な機器ではSwitchBotアプリからクラウドサービスを有効にしてください。

ON/OFFボタンはBot、Plug / Plug Mini、Color Bulb、Strip Light、Ceiling Light / Pro、Humidifier、Smart Fan、Air Purifier（VOC / PM2.5、Table含む）および既知の赤外線リモコン種別（学習リモコンの「DIY 〜」も含む）に表示します。センサー、ロック、未対応機種、クラウドサービス無効の機器には表示しません。Botの押下モードやエアコンの詳細設定など、汎用ON/OFFで扱えない操作は手動シーンに登録して実行してください。

一覧は電源状態ではありません。操作成功の表示はAPIへの送信成功を表し、実際の通電や赤外線の到達を検知するものではありません。自動ポーリングはせず「更新」時だけ一覧を取得します。通信失敗時は保存済み一覧を維持します。グループがAPI一覧に出ない場合は手動シーンを利用してください。

## 開発

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
omarchy agent look plugin .
```

APIテストは通信をモック化しており実機を操作しません。手元の変更をバーで試すときは、作業ブランチにコミットしてから、ローカルのパスで入れ直します（`omarchy plugin add` はcloneしたときに作業ブランチを取り込みます）。

```bash
omarchy plugin remove mint-rabi.switchbot --yes
omarchy plugin add "$PWD" --enable --yes
```
