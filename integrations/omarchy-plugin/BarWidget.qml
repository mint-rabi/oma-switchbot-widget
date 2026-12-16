import QtQuick
import qs.Commons
import qs.Ui

// Bar icon that opens the SwitchBot panel (a separate GTK4 app).
// The app is single-instance, so a second click raises the open window.
BarWidget {
  id: root
  moduleName: "switchbot.panel"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "\u{F07D1}"
    tooltipText: strings.t("tooltip")
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.LeftButton) root.bar.run("\"$HOME/.local/bin/omarchy-switchbot\"")
    }
  }
}
