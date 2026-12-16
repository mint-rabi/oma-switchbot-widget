#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python3 -c 'import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk' || {
  echo 'Install dependencies: sudo pacman -S python python-gobject gtk4' >&2
  exit 1
}
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
app_dir="$data_dir/omarchy-switchbot-widget"
bin_dir="$HOME/.local/bin"
install -d "$app_dir/switchbot_widget" "$bin_dir" "$data_dir/applications"
for file in switchbot_widget/*.py; do
  install -m 644 "$file" "$app_dir/switchbot_widget/"
done
install -m 755 bin/omarchy-switchbot "$bin_dir/omarchy-switchbot"
install -m 644 integrations/omarchy-switchbot.desktop "$data_dir/applications/"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
if [ -d "$config_dir/omarchy" ]; then
  plugin_dir="$config_dir/omarchy/plugins/switchbot-panel"
  install -d "$plugin_dir/i18n"
  install -m 644 integrations/omarchy-plugin/manifest.json integrations/omarchy-plugin/BarWidget.qml "$plugin_dir/"
  install -m 644 integrations/omarchy-plugin/i18n/*.json "$plugin_dir/i18n/"
  echo "Installed bar plugin to $plugin_dir"
  echo 'Add it to the bar: omarchy bar put switchbot.panel --section right'
fi
echo 'Installed. Run ~/.local/bin/omarchy-switchbot'
