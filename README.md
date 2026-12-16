# omarchy-switchbot-widget

Omarchyのバーから開くSwitchBot操作パネル。既存の `windows-swtichbot-controller` のAPI認証・機器一覧・電源操作・手動シーン実行を参考に、Python + GTK4で実装しています。WebサーバーやNode.js、ビルドは不要です。

## できること

- 機器・赤外線リモコン一覧の取得とON/OFF
- 手動シーンの取得・実行（スマホ側で作成したグループの操作にも利用できます）
- 名前・機種による検索
- 一覧のローカルキャッシュと手動更新
- Token / Secretの設定・削除
- 単一インスタンスでの起動、Escapeで閉じる
- API通信なしのデモ表示

## インストール（Omarchy側）

このリポジトリをOmarchyのPCにコピーまたはcloneして実行します。Python 3.10以降が必要です。

```bash
sudo pacman -S --needed python python-gobject gtk4
bash install.sh
~/.local/bin/omarchy-switchbot
```

設定タブでSwitchBotのToken / Secretを保存し、「更新」で機器とシーンを取得してください。認証情報はチャットやリポジトリに書かず、パネル内で入力してください。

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

インストール直後に「not a known widget」と出た場合は、シェルがプラグインを読み込むまで数秒待ってからもう一度実行してください。アイコンをクリックするとパネルが開きます。すでに開いている場合はそのウィンドウが前面に出ます。外すときは `~/.config/omarchy/shell.json` の `bar.layout` から `switchbot.panel` を削除するか、`omarchy plugin disable switchbot.panel` を実行します。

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

## フローティング表示（任意）

通常はHyprlandのウィンドウとして開きます。`integrations/hyprland.conf` のルールを `~/.config/hypr/hyprland.conf` に追加すると右上にフローティング表示できます。付属ルールはHyprland 0.53以降の構文です。古い版では次のルールを使います。

```ini
windowrulev2 = float, class:^(org\.omarchy\.SwitchBotWidget(\.Demo)?)$
windowrulev2 = size 460 540, class:^(org\.omarchy\.SwitchBotWidget(\.Demo)?)$
windowrulev2 = move 100%-480 45, class:^(org\.omarchy\.SwitchBotWidget(\.Demo)?)$
```

ルール追加後は `hyprctl reload`。アプリIDが合わない場合は `hyprctl clients` でclassを確認してください。[Hyprland公式ウィンドウルール](https://wiki.hypr.land/Configuring/Window-Rules/)

## 保存先と認証

- 設定：`~/.config/switchbot-widget/credentials.json`
- 一覧：`~/.cache/switchbot-widget/catalog.json`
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
