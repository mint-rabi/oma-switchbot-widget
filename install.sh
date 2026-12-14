#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' || {
  echo 'Install dependencies: sudo pacman -S python python-gobject gtk3' >&2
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
echo 'Installed. Run ~/.local/bin/omarchy-switchbot'
echo 'Waybar settings: see README.md and integrations/waybar.jsonc'
