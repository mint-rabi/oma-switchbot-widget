"""GTK panel. All network calls run outside the GTK main loop."""
import threading

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gdk, Gtk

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
        self.set_role("switchbot-widget")
        self.connect("key-press-event", self.key_press)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=18)
        self.add(outer)
        header = Gtk.Box(spacing=8)
        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>SwitchBot</span>")
        header.pack_start(title, False, False, 0)
        self.spinner = Gtk.Spinner()
        header.pack_start(self.spinner, False, False, 0)
        self.refresh_button = Gtk.Button(label="更新")
        self.refresh_button.connect("clicked", lambda _: self.refresh())
        header.pack_end(self.refresh_button, False, False, 0)
        outer.pack_start(header, False, False, 0)
        self.search = Gtk.SearchEntry(placeholder_text="機器・シーンを検索")
        self.search.connect("search-changed", lambda _: self.render())
        outer.pack_start(self.search, False, False, 0)
        self.notebook = Gtk.Notebook()
        self.lists = {}
        for key, label in (("devices", "機器"), ("scenes", "シーン")):
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
            scroll.add(box)
            self.lists[key] = box
            self.notebook.append_page(scroll, Gtk.Label(label=label))
        self.settings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=14)
        help_label = Gtk.Label(label=("SwitchBotアプリの開発者向けオプションで取得した\nTokenとSecretを入力してください。\nこのPCの設定ファイルに所有者のみ読み書き可能で保存します。"))
        help_label.set_line_wrap(True)
        help_label.set_xalign(0)
        self.settings.pack_start(help_label, False, False, 0)
        self.token = Gtk.Entry(placeholder_text="Token", visibility=False)
        self.secret = Gtk.Entry(placeholder_text="Secret", visibility=False)
        for entry in (self.token, self.secret):
            entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            self.settings.pack_start(entry, False, False, 0)
        save = Gtk.Button(label="認証情報を保存")
        save.connect("clicked", self.save)
        self.settings.pack_start(save, False, False, 0)
        clear = Gtk.Button(label="保存した認証情報を削除")
        clear.connect("clicked", self.clear)
        self.settings.pack_start(clear, False, False, 0)
        self.notebook.append_page(self.settings, Gtk.Label(label="設定"))
        outer.pack_start(self.notebook, True, True, 0)
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)
        outer.pack_start(self.status, False, False, 0)
        self.render()
        self.show_all()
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

    def key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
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
            for child in box.get_children():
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
                line = Gtk.Box(spacing=8)
                labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                label = Gtk.Label(label=name, xalign=0)
                label.set_ellipsize(3)
                labels.pack_start(label, False, False, 0)
                detail = Gtk.Label(label=("IR · " if remote else "") + kind, xalign=0)
                detail.get_style_context().add_class("dim-label")
                labels.pack_start(detail, False, False, 0)
                line.pack_start(labels, True, True, 0)
                if scene or can_power(row, remote):
                    for action in (["実行"] if scene else ["ON", "OFF"]):
                        button = Gtk.Button(label=action)
                        button.connect("clicked", lambda _, r=row, a=action, s=scene: self.command(r, a, s))
                        line.pack_start(button, False, False, 0)
                else:
                    label = Gtk.Label(label="電源操作対象外")
                    label.get_style_context().add_class("dim-label")
                    line.pack_start(label, False, False, 0)
                box.pack_start(line, False, False, 4)
            if not count:
                box.pack_start(Gtk.Label(label="該当する項目がありません" if query else "「更新」で一覧を取得"), False, False, 18)
            box.show_all()


def run(demo=False):
    app = Gtk.Application(application_id="org.omarchy.SwitchBotWidget.Demo" if demo else "org.omarchy.SwitchBotWidget",
                          flags=Gio.ApplicationFlags.FLAGS_NONE)
    def activate(application):
        window = application.get_active_window()
        if window:
            window.present()
        else:
            Panel(application, demo)
    app.connect("activate", activate)
    return app.run([])
