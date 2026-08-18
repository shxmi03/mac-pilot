#!/usr/bin/env bash
# mac-pilot installer — zero-dependency (no pip, no Docker, no Xcode).
# Copies the two stdlib-only scripts to ~/.local/lib/mac-pilot and installs
# `mac-pilot` + `mac-pilot-mcp` wrappers on your PATH.
set -e

echo "✈️  mac-pilot installer"
echo "======================="

# 1. macOS only (Linux/Windows are Faza 4)
if [[ "$(uname)" != "Darwin" ]]; then
    echo "⚠️  mac-pilot is currently macOS-only. Linux/Windows coming soon."
    exit 1
fi

# 2. Resolve the script directory (works when piped via curl too)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 3. Install locations
LIBDIR="$HOME/.local/lib/mac-pilot"
BINDIR="$HOME/.local/bin"
mkdir -p "$LIBDIR" "$BINDIR"

# 4. Copy the two module files
cp "$SCRIPT_DIR/mac_pilot.py" "$SCRIPT_DIR/mac_pilot_mcp.py" "$LIBDIR/"
chmod +x "$LIBDIR/mac_pilot.py" "$LIBDIR/mac_pilot_mcp.py"

# 5. Wrapper scripts on PATH
cat > "$BINDIR/mac-pilot" <<EOF
#!/usr/bin/env bash
exec python3 "$LIBDIR/mac_pilot.py" "\$@"
EOF

cat > "$BINDIR/mac-pilot-mcp" <<EOF
#!/usr/bin/env bash
exec python3 "$LIBDIR/mac_pilot_mcp.py" "\$@"
EOF

chmod +x "$BINDIR/mac-pilot" "$BINDIR/mac-pilot-mcp"

# 6. Ensure ~/.local/bin is on PATH (zsh + bash)
if [[ ":$PATH:" != *":$BINDIR:"* ]]; then
    for rc in "$HOME/.zshrc" "$HOME/.bashrc"; do
        if [ -f "$rc" ]; then
            grep -q "$BINDIR" "$rc" || echo "export PATH=\"\$HOME/.local/bin:\$PATH\"" >> "$rc"
        fi
    done
    echo "ℹ️  Added $BINDIR to PATH (reopen your terminal to pick it up)."
fi

# 7. Verify
echo ""
echo "✅ mac-pilot installed to $LIBDIR"
echo "   CLI:  mac-pilot <pos|move|click|rclick|type|screenshot>"
echo "   MCP:  mac-pilot-mcp   (for Claude Desktop / Cursor)"
echo ""

cat <<'EOF'
🔐 JEDNOKRATNO — daj Accessibility dozvolu (za click/type):
   1. System Settings → Privacy & Security → Accessibility
   2. Klikni "+" → dodaj Terminal (ili iTerm)
   3. Potpuno ugasi i ponovno otvori Terminal

   Test:   mac-pilot pos
           mac-pilot click 400 400
EOF
