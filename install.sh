#!/bin/sh
# Installs Same Name Sorter for the current user (no sudo needed).
set -e
here="$(cd "$(dirname "$0")" && pwd)"
bin="$HOME/.local/bin"
apps="$HOME/.local/share/applications"
mkdir -p "$bin" "$apps"
install -m 755 "$here/samename.py" "$bin/samename"
cat > "$apps/samename.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Same Name Sorter
Comment=Find text in file and folder names and replace or remove it
Exec=$bin/samename
Icon=system-file-manager
Terminal=false
Categories=Utility;FileTools;
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$apps" 2>/dev/null || true
python3 -c "import tkinter" 2>/dev/null || echo "Note: install Tkinter for the window (e.g. sudo apt install python3-tk)."
echo "Installed. Launch 'Same Name Sorter' from your app menu, or run: samename"
