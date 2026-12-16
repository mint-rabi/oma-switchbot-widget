"""GTK4 panel. All network calls run outside the GTK main loop."""
import threading

import gi
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gdk, Gtk, Pango

from .core import Client, Store, atomic_json, can_power


DEMO = {
    "devices": [
        {"deviceId": "demo-light", "deviceName": "リビングの照明", "deviceType": "Color Bulb"},
        {"deviceId": "demo-plug", "deviceName": "デスクの電源", "deviceType": "Plug Mini (JP)"},
        {"deviceId": "demo-meter", "deviceName": "温湿度計", "deviceType": "Meter"}],
    "remotes": [{"deviceId": "demo-tv", "deviceName": "テレビ", "remoteType": "TV"}],
    "scenes": [{"sceneId": "demo-night", "sceneName": "おやすみ"},
               {"sceneId": "demo-home", "sceneName": "ただいま"}],
    "cachedAt": "デモデータ"}


class Panel(Gtk.ApplicationWindow):
    def __init__(self, app, demo):
        super().__init__(application=app, title="SwitchBot")
        self.demo, self.store, self.busy = demo, Store(), False
        self.catalog = DEMO if demo else self.store.load_catalog()
        self.set_default_size(460, 540)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key_press)
        self.add_controller(keys)
        outer = vbox(12, 18)
        self.set_child(outer)
        header = Gtk.Box(spacing=8)
        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>SwitchBot</span>")
        header.append(title)
        self.spinner = Gtk.Spinner()
        header.append(self.spinner)
        self.refresh_button = Gtk.Button(label="更新", hexpand=True, halign=Gtk.Align.END)
        self.refresh_button.connect("clicked", lambda _: self.refresh())
        header.append(self.refresh_button)
        outer.append(header)
        self.search = Gtk.SearchEntry(placeholder_text="機器・シーンを検索")
        self.search.connect("search-changed", lambda _: self.render())
        outer.append(self.search)
        self.notebook = Gtk.Notebook(vexpand=True)
        self.lists = {}
        for key, label in (("devices", "機器"), ("scenes", "シーン")):
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            box = vbox(8, 10)
            scroll.set_child(box)
            self.lists[key] = box
            self.notebook.append_page(scroll, Gtk.Label(label=label))
        self.settings = vbox(12, 14)
        help_label = Gtk.Label(label=("SwitchBotアプリの開発者向けオプションで取得した\nTokenとSecretを入力してください。\nこのPCの設定ファイルに所有者のみ読み書き可能で保存します。"),
                               wrap=True, xalign=0)
        self.settings.append(help_label)
        self.token = Gtk.PasswordEntry(placeholder_text="Token", show_peek_icon=True)
        self.secret = Gtk.PasswordEntry(placeholder_text="Secret", show_peek_icon=True)
        for entry in (self.token, self.secret):
            self.settings.append(entry)
        save = Gtk.Button(label="認証情報を保存")
        save.connect("clicked", self.save)
        self.settings.append(save)
        clear = Gtk.Button(label="保存した認証情報を削除")
        clear.connect("clicked", self.clear)
        self.settings.append(clear)
        self.notebook.append_page(self.settings, Gtk.Label(label="設定"))
        outer.append(self.notebook)
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)
        outer.append(self.status)
        self.render()
        if demo:
            self.settings.set_sensitive(False)
            self.status.set_text("デモモード · 実機への通信は行いません")
        else:
            try:
                self.store.credentials()
                self.status.set_text(self.cache_message())
            except Exception as error:
                self.notebook.set_current_page(2)
                self.status.set_text(str(error))
        self.present()

    def key_press(self, _controller, keyval, _keycode, _state):
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def cache_message(self):
        if self.catalog:
            return f"一覧の保存日時: {self.catalog.get('cachedAt', '不明')} · 現在の電源状態ではありません"
        return "「更新」で機器・シーンを取得してください。"

    def work(self, operation, done):
        if self.busy:
            return
        self.busy = True
        self.notebook.set_sensitive(False)
        self.refresh_button.set_sensitive(False)
        self.spinner.start()
        self.status.set_text("処理中…")

        def worker():
            try:
                result, error = operation(), None
            except Exception as failure:
                result, error = None, failure
            GLib.idle_add(finish, result, error)

        def finish(result, error):
            self.busy = False
            self.notebook.set_sensitive(True)
            self.refresh_button.set_sensitive(True)
            self.spinner.stop()
            if self.demo:
                self.settings.set_sensitive(False)
            if error:
                self.status.set_text(str(error))
            else:
                done(result)
            return GLib.SOURCE_REMOVE

        threading.Thread(target=worker, daemon=True).start()

    def client(self):
        return Client(*self.store.credentials())

    def refresh(self):
        def fetch():
            if self.demo:
                return DEMO
            catalog = self.client().catalog()
            atomic_json(self.store.cache / "catalog.json", catalog)
            return catalog

        def done(catalog):
            self.catalog = catalog
            self.render()
            self.status.set_text(self.cache_message())
        self.work(fetch, done)

    def save(self, _button):
        try:
            self.store.save_credentials(self.token.get_text(), self.secret.get_text())
            self.token.set_text("")
            self.secret.set_text("")
            self.catalog = None
            self.render()
            self.status.set_text("認証情報を保存しました。「更新」で一覧を取得してください。")
        except Exception as error:
            self.status.set_text(str(error))

    def clear(self, _button):
        try:
            self.store.clear_credentials()
            self.catalog = None
            self.token.set_text("")
            self.secret.set_text("")
            self.render()
            self.status.set_text("保存した認証情報と一覧を削除しました。環境変数の設定は維持されます。")
        except Exception as error:
            self.status.set_text(str(error))

    def command(self, row, action, scene=False):
        name = row.get("sceneName" if scene else "deviceName", "SwitchBot")
        def execute():
            if self.demo:
                return
            client = self.client()
            if scene:
                client.scene(row.get("sceneId"))
            else:
                client.power(row.get("deviceId"), action == "ON")
        prefix = "デモ: " if self.demo else ""
        self.work(execute, lambda _: self.status.set_text(
            f"{prefix}{name} · {action}の送信に成功しました"))

    def render(self):
        query = self.search.get_text().casefold()
        for key, box in self.lists.items():
            while child := box.get_first_child():
                box.remove(child)
            catalog = self.catalog or {}
            rows = [(row, False) for row in catalog.get(key, [])]
            if key == "devices":
                rows += [(row, True) for row in catalog.get("remotes", [])]
            count = 0
            for row, remote in rows:
                scene = key == "scenes"
                name = str(row.get("sceneName" if scene else "deviceName") or "名前なし")
                kind = "手動シーン" if scene else str(row.get("remoteType" if remote else "deviceType", "不明"))
                if query not in (name + " " + kind).casefold():
                    continue
                count += 1
                line = Gtk.Box(spacing=8, margin_top=4, margin_bottom=4)
                labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
                labels.append(Gtk.Label(label=name, xalign=0, ellipsize=Pango.EllipsizeMode.END))
                detail = Gtk.Label(label=("IR · " if remote else "") + kind, xalign=0)
                detail.add_css_class("dim-label")
                labels.append(detail)
                line.append(labels)
                if scene or can_power(row, remote):
                    for action in (["実行"] if scene else ["ON", "OFF"]):
                        button = Gtk.Button(label=action, valign=Gtk.Align.CENTER)
                        button.connect("clicked", lambda _, r=row, a=action, s=scene: self.command(r, a, s))
                        line.append(button)
                else:
                    label = Gtk.Label(label="電源操作対象外")
                    label.add_css_class("dim-label")
                    line.append(label)
                box.append(line)
            if not count:
                box.append(Gtk.Label(label="該当する項目がありません" if query else "「更新」で一覧を取得",
                                     margin_top=18, margin_bottom=18))


def vbox(spacing, margin):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, margin_top=margin,
                   margin_bottom=margin, margin_start=margin, margin_end=margin)


def run(demo=False):
    app = Gtk.Application(application_id="org.omarchy.SwitchBotWidget.Demo" if demo else "org.omarchy.SwitchBotWidget",
                          flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    def activate(application):
        window = application.get_active_window()
        if window:
            window.present()
        else:
            Panel(application, demo)
    app.connect("activate", activate)
    return app.run([])
