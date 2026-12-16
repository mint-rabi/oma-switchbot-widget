import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// SwitchBot devices and scenes in a bar popup. All API work is done by the
// Python package shipped in this same plugin folder (the git checkout that
// `omarchy plugin add` made), run as an argv vector without a shell; it prints
// one JSON object per call. Opening the popup reads the cached list
// only; the API is called on 更新 / ON / OFF / 実行.
BarWidget {
  id: root
  moduleName: "mint-rabi.switchbot"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  // -I ignores PYTHON* variables and the working directory; -B keeps the
  // checkout free of __pycache__ so `omarchy plugin update` sees no changes.
  readonly property string entryScript: decodeURIComponent(
    Qt.resolvedUrl("bin/omarchy-switchbot").toString().replace(/^file:\/\//, ""))
  readonly property var python: ["python3", "-I", "-B", entryScript]
  readonly property color foreground: Commons.Color.popups.text
  readonly property color dim: Qt.darker(foreground, 1.4)
  readonly property string fontFamily: Style.font.family

  property bool demo: false
  property bool opened: false
  property bool busy: false
  property bool loaded: false
  property bool configured: true
  property string cachedAt: ""
  property string message: ""
  property bool messageIsError: false
  property var items: []
  property int hidden: 0
  // The CLI already drops devices without power control and puts pins first.
  readonly property var pinned: items.filter(function(row) { return row.pinned === true })
  readonly property var devices: items.filter(function(row) { return row.kind === "device" && row.pinned !== true })
  readonly property var scenes: items.filter(function(row) { return row.kind === "scene" && row.pinned !== true })

  Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function close() { root.opened = false }
  function open() {
    if (root.opened) return
    root.opened = true
    root.call(["--list"], "")
  }
  function toggle() { root.opened ? root.close() : root.open() }

  // `omarchy-shell mint-rabi.switchbot toggle` opens it from a keybinding.
  IpcHandler {
    target: "mint-rabi.switchbot"
    enabled: root.moduleName !== "preview"
    function open(): void { root.open() }
    function close(): void { root.close() }
    function toggle(): void { root.toggle() }
  }

  function call(args, pending) {
    if (root.busy) return
    root.busy = true
    root.messageIsError = false
    root.message = pending
    job.output = ""
    job.command = root.python.concat(args, root.demo ? ["--demo"] : [])
    job.running = true
  }

  function apply(text, code) {
    root.busy = false
    var result = null
    try { result = JSON.parse(text) } catch (error) { result = null }
    if (!result || typeof result !== "object") {
      root.messageIsError = true
      root.message = code === 0 ? strings.t("error.output") : strings.t("error.launch")
      return
    }
    if (Array.isArray(result.items)) {
      root.items = result.items.slice(0, 300)
      root.configured = result.configured !== false
      root.cachedAt = String(result.cachedAt || "").slice(0, 40)
      root.hidden = Math.max(0, Math.min(10000, Number(result.hidden) || 0))
      root.loaded = true
    }
    if (result.ok === false) {
      root.messageIsError = true
      root.message = String(result.error || strings.t("error.output")).slice(0, 200)
    } else {
      root.message = String(result.message || "").slice(0, 200)
    }
  }

  function openSettings() {
    root.close()
    Quickshell.execDetached(root.python.concat(["--settings"]))
  }

  Process {
    id: job
    property string output: ""
    stdout: SplitParser {
      onRead: function(line) {
        if (job.output.length < 1048576) job.output += line
      }
    }
    onExited: function(code) { root.apply(job.output, code) }
  }

  Connections {
    target: root.bar
    ignoreUnknownSignals: true
    function onActivePopoutChanged() {
      if (root.opened && root.bar && root.bar.activePopout !== root) root.opened = false
    }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "\u{F07D1}"
    tooltipText: root.opened ? "" : strings.t("tooltip")
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.LeftButton) root.toggle()
      else if (mouseButton === Qt.RightButton) root.openSettings()
    }
  }

  component PlainText: Text {
    textFormat: Text.PlainText
    color: root.foreground
    font.family: root.fontFamily
    font.pixelSize: Style.font.body
    elide: Text.ElideRight
  }

  component Row_: Item {
    id: line
    property var row: ({})
    width: parent ? parent.width : 0
    implicitHeight: Math.max(labels.implicitHeight, actions.implicitHeight) + Style.space(6)

    Column {
      id: labels
      anchors.left: parent.left
      anchors.right: actions.left
      anchors.rightMargin: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.space(2)
      PlainText { width: parent.width; text: line.row.name || "" }
      PlainText {
        width: parent.width
        text: line.row.detail || ""
        color: root.dim
        font.pixelSize: Style.font.bodySmall
      }
    }

    Row {
      id: actions
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.space(6)

      PanelActionButton {
        anchors.verticalCenter: parent.verticalCenter
        iconText: line.row.pinned ? "\u{F0403}" : "\u{F0931}"
        tooltipText: line.row.pinned ? strings.t("unpin") : strings.t("pin")
        foreground: line.row.pinned ? root.foreground : root.dim
        fontFamily: root.fontFamily
        enabled: !root.busy && !root.demo
        onClicked: root.call([line.row.pinned ? "--unpin" : "--pin", line.row.id], "")
      }

      Repeater {
        model: line.row.kind === "scene" ? ["run"] : ["on", "off"]
        Button {
          required property string modelData
          text: strings.t("action." + modelData)
          bordered: true
          enabled: !root.busy
          opacity: enabled ? 1 : 0.5
          onClicked: {
            var name = line.row.name || ""
            if (modelData === "run") root.call(["--scene", line.row.id], strings.t("sending").arg(name))
            else root.call(["--power", line.row.id, modelData], strings.t("sending").arg(name))
          }
        }
      }

    }
  }

  PopupCard {
    id: card
    anchorItem: button
    bar: root.bar
    owner: root
    open: root.opened
    contentWidth: card.fittedContentWidth(Style.space(360))
    contentHeight: card.fittedContentHeight(content.implicitHeight, Style.space(560))

    Flickable {
      id: flick
      anchors.fill: parent
      contentWidth: width
      contentHeight: content.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      interactive: contentHeight > height
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: content
        width: flick.width
        spacing: Style.space(10)

        PanelHero {
          width: parent.width
          title: "SwitchBot"
          meta: root.cachedAt !== "" ? strings.t("cachedAt").arg(root.cachedAt) : ""
          foreground: root.foreground
          fontFamily: root.fontFamily
          iconComponent: Component {
            Text {
              textFormat: Text.PlainText
              text: "\u{F07D1}"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.display
            }
          }
          trailingControl: Component {
            Row {
              spacing: Style.space(6)
              PanelActionButton {
                iconText: "\u{F0450}"
                tooltipText: strings.t("refresh")
                foreground: root.foreground
                fontFamily: root.fontFamily
                bordered: true
                enabled: !root.busy && root.configured
                onClicked: root.call(["--refresh"], strings.t("refreshing"))
              }
              PanelActionButton {
                iconText: "\u{F0493}"
                tooltipText: strings.t("settings")
                foreground: root.foreground
                fontFamily: root.fontFamily
                bordered: true
                onClicked: root.openSettings()
              }
            }
          }
        }

        PanelSeparator { foreground: root.foreground }

        PlainText {
          width: parent.width
          visible: root.loaded && (!root.configured || root.items.length === 0)
          wrapMode: Text.WordWrap
          elide: Text.ElideNone
          color: root.dim
          text: !root.configured ? strings.t("notConfigured")
            : (root.hidden > 0 ? strings.t("noOperable") : strings.t("empty"))
        }

        PanelSectionHeader {
          visible: root.pinned.length > 0
          text: strings.t("pinned")
          foreground: root.foreground
          fontFamily: root.fontFamily
        }
        Column {
          width: parent.width
          visible: root.pinned.length > 0
          Repeater {
            model: root.pinned
            Row_ { required property var modelData; row: modelData }
          }
        }

        PanelSectionHeader {
          visible: root.devices.length > 0
          text: strings.t("devices")
          foreground: root.foreground
          fontFamily: root.fontFamily
        }
        Column {
          width: parent.width
          visible: root.devices.length > 0
          Repeater {
            model: root.devices
            Row_ { required property var modelData; row: modelData }
          }
        }

        PanelSectionHeader {
          visible: root.scenes.length > 0
          text: strings.t("scenes")
          foreground: root.foreground
          fontFamily: root.fontFamily
        }
        Column {
          width: parent.width
          visible: root.scenes.length > 0
          Repeater {
            model: root.scenes
            Row_ { required property var modelData; row: modelData }
          }
        }

        PlainText {
          width: parent.width
          visible: root.message !== ""
          wrapMode: Text.WordWrap
          elide: Text.ElideNone
          color: root.messageIsError ? Commons.Color.urgent : root.dim
          font.pixelSize: Style.font.bodySmall
          text: root.message
        }

        PlainText {
          width: parent.width
          visible: root.message === "" && root.items.length > 0
          wrapMode: Text.WordWrap
          elide: Text.ElideNone
          color: root.dim
          font.pixelSize: Style.font.bodySmall
          text: strings.t("stale")
        }

        PlainText {
          width: parent.width
          visible: root.hidden > 0
          wrapMode: Text.WordWrap
          elide: Text.ElideNone
          color: root.dim
          font.pixelSize: Style.font.bodySmall
          text: strings.tn("hidden", root.hidden).arg(Commons.I18n.formatNumber(root.hidden))
        }
      }
    }
  }
}
