#!/bin/bash
# Monkey Brain installer (macOS): sets up Code Amp and Code Arcade.
#   bash install.sh               -> set everything up (pages open on your home network)
#   bash install.sh --local-only  -> same, but only this Mac can open the pages
#   bash install.sh --remove      -> undo it (your other Claude Code settings are kept)
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
LABEL="com.monkeybrain.hub"
OLD_PLIST="$HOME/Library/LaunchAgents/com.claudearcade.hub.plist"   # helper name before the rename
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SETTINGS="$HOME/.claude/settings.json"
URL="http://localhost:8787/hook"   # old web-hook address, only used to find and replace old entries
HOOKCMD="curl -s -m 2 -X POST -H 'Content-Type: application/json' --data-binary @- http://127.0.0.1:8787/hook >/dev/null 2>&1 || true"
MODE=""
LOCAL=""
for a in "$@"; do
  case "$a" in
    --remove) MODE="--remove" ;;
    --local-only) LOCAL="--local-only" ;;
    *) echo "Unknown option: $a"; exit 1 ;;
  esac
done

mkdir -p "$HOME/.claude" "$HOME/Library/LaunchAgents"
# Back up your Claude Code settings before touching them.
[ -f "$SETTINGS" ] && cp "$SETTINGS" "$SETTINGS.backup-$(date +%Y%m%d-%H%M%S)"

# Stop the helper if it was installed under its old name.
if [ -f "$OLD_PLIST" ]; then
  launchctl bootout "gui/$(id -u)" "$OLD_PLIST" 2>/dev/null || true
  rm -f "$OLD_PLIST"
fi

if [ "$MODE" = "--remove" ]; then
  launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
fi

/usr/bin/python3 - "$SETTINGS" "$URL" "$DIR/statusline.sh" "$MODE" "$HOOKCMD" <<'PY'
import json, sys
path, url, status_cmd, mode, hook_cmd = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
events = ["SessionStart","UserPromptSubmit","PreToolUse","PostToolUse","PostToolUseFailure","PostToolBatch",
          "PermissionRequest","PermissionDenied","Notification","Elicitation","ElicitationResult",
          "Stop","StopFailure","SubagentStart","SubagentStop","SessionEnd",
          "MessageDisplay","TaskCreated","TaskCompleted","PreCompact",
          "TeammateIdle","CwdChanged","InstructionsLoaded","PostModelSwitch"]
# These fire often and nothing needs to wait for them, so they run in the background.
background = {"MessageDisplay"}
try:
    with open(path) as f: cfg = json.load(f)
except FileNotFoundError:
    cfg = {}
hooks = cfg.setdefault("hooks", {})
# Hooks run curl to pass each event to the helper. (Web hooks, "type": "http",
# stopped reaching it from Claude Code in VS Code in Nov 2026; plain command hooks still work.)
def is_ours(h):
    return (h.get("type") == "http" and h.get("url") == url) or \
           (h.get("type") == "command" and h.get("command") == hook_cmd)
def ours(group):
    return any(is_ours(h) for h in group.get("hooks", []))
if mode == "--remove":
    for ev in list(hooks):
        hooks[ev] = [g for g in hooks[ev] if not ours(g)]
        if not hooks[ev]: del hooks[ev]
    if not hooks: cfg.pop("hooks")
    if (cfg.get("statusLine") or {}).get("command") == status_cmd: cfg.pop("statusLine")
    print("Removed the Monkey Brain hooks and status line from Claude Code settings.")
else:
    # drop old entries (including old web hooks), then add the current one once per event
    for ev in list(hooks):
        hooks[ev] = [g for g in hooks[ev] if not ours(g)]
        if not hooks[ev]: del hooks[ev]
    for ev in events:
        h = {"type": "command", "command": hook_cmd, "timeout": 5}
        if ev in background:
            h["async"] = True
        hooks.setdefault(ev, []).append({"hooks": [h]})
    sl = cfg.get("statusLine")
    if not sl:
        cfg["statusLine"] = {"type": "command", "command": status_cmd}
        print("Added the Monkey Brain status line.")
    elif sl.get("command") != status_cmd:
        print("NOTE: You already have a status line, so it was left alone.")
        print("      Cost, context and usage-limit readouts need it. You can combine the two by hand.")
    print("Added Monkey Brain hooks to Claude Code settings.")
with open(path, "w") as f: json.dump(cfg, f, indent=2)
PY

if [ "$MODE" = "--remove" ]; then echo "Done. The helper is stopped and won't start again."; exit 0; fi

chmod +x "$DIR/statusline.sh"
EXTRA=""
[ -n "$LOCAL" ] && EXTRA="<string>--local-only</string>"
cat > "$PLIST" <<PLISTEOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$DIR/hub.py</string>$EXTRA</array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardErrorPath</key><string>$DIR/hub-errors.log</string>
</dict></plist>
PLISTEOF
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

NAME="$(scutil --get LocalHostName 2>/dev/null || hostname -s)"
echo
echo "All set. The helper starts by itself whenever you log in."
if [ -n "$LOCAL" ]; then
  echo "Open these in a browser on this Mac:"
  HOST="localhost"
else
  echo "Open these on this Mac, or on any phone or tablet on the same Wi-Fi:"
  HOST="$NAME.local"
fi
echo "   http://$HOST:8787/             (Monkey Brain start page)"
echo "   http://$HOST:8787/amp.html     (Code Amp)"
echo "   http://$HOST:8787/arcade.html  (Code Arcade)"
echo "Restart any Claude Code sessions that are already open so they pick this up."
