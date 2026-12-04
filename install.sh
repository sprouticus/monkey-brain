#!/bin/bash
# Monkey Brain installer (macOS): sets up Code Amp and Code Arcade.
#   bash install.sh                  -> set everything up (pages open only on this Mac)
#   bash install.sh --lan            -> same, but phones and tablets on your Wi-Fi can open the pages too
#   bash install.sh --dry-run        -> show what would change, without changing anything
#   bash install.sh --settings PATH  -> use this Claude Code settings file
#                                       (default: $CLAUDE_CONFIG_DIR/settings.json, else ~/.claude/settings.json)
#   bash install.sh --remove         -> undo it (your other Claude Code settings are kept)
# Options can be combined, for example: bash install.sh --lan --dry-run
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
LABEL="com.monkeybrain.hub"
OLD_PLIST="$HOME/Library/LaunchAgents/com.claudearcade.hub.plist"   # helper name before the rename
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SETTINGS="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
URL="http://localhost:8787/hook"   # old web-hook address, only used to find and replace old entries
HOOKCMD="curl -s -m 2 -X POST -H 'Content-Type: application/json' --data-binary @- http://127.0.0.1:8787/hook >/dev/null 2>&1 || true"
MODE=""
LAN=""
DRY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --remove) MODE="--remove" ;;
    --lan) LAN=1 ;;
    --local-only) LAN="" ;;   # this is the default now; still accepted so older instructions work
    --dry-run) DRY=1 ;;
    --settings) shift; [ -n "$1" ] || { echo "--settings needs a path"; exit 1; }; SETTINGS="$1" ;;
    --settings=*) SETTINGS="${1#--settings=}" ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
  shift
done
case "$SETTINGS" in "~/"*) SETTINGS="$HOME/${SETTINGS#\~/}" ;; esac

if [ -n "$DRY" ]; then
  echo "Dry run: nothing will be changed."
  echo "Settings file: $SETTINGS"
  echo
else
  mkdir -p "$(dirname "$SETTINGS")" "$HOME/Library/LaunchAgents"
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
fi

/usr/bin/python3 - "$SETTINGS" "$URL" "$DIR/statusline.sh" "$MODE" "$HOOKCMD" "$DRY" <<'PY'
import difflib, json, os, sys
path, url, status_cmd, mode, hook_cmd, dry = sys.argv[1:7]
events = ["SessionStart","UserPromptSubmit","PreToolUse","PostToolUse","PostToolUseFailure","PostToolBatch",
          "PermissionRequest","PermissionDenied","Notification","Elicitation","ElicitationResult",
          "Stop","StopFailure","SubagentStart","SubagentStop","SessionEnd",
          "MessageDisplay","TaskCreated","TaskCompleted","PreCompact",
          "TeammateIdle","CwdChanged","InstructionsLoaded","PostModelSwitch"]
# Nothing waits on these hooks, so they run in the background ("async") and never slow Claude down.
# SessionEnd is the exception: it fires as Claude Code exits, so it runs normally to make sure it gets sent.
foreground = {"SessionEnd"}
try:
    with open(path, encoding="utf-8") as f: old_text = f.read()
    cfg = json.loads(old_text) if old_text.strip() else {}
except FileNotFoundError:
    old_text, cfg = "", {}
# Keep the file's own indentation (many people keep this file in git).
indent = 2
for line in old_text.splitlines()[1:]:
    lead = line[:len(line) - len(line.lstrip())]
    if lead:
        indent = "\t" if lead.startswith("\t") else len(lead)
        break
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
    print("Removing the Monkey Brain hooks and status line from Claude Code settings.")
else:
    # drop old entries (including old web hooks), then add the current one once per event
    for ev in list(hooks):
        hooks[ev] = [g for g in hooks[ev] if not ours(g)]
        if not hooks[ev]: del hooks[ev]
    for ev in events:
        h = {"type": "command", "command": hook_cmd, "timeout": 5}
        if ev not in foreground:
            h["async"] = True
        hooks.setdefault(ev, []).append({"hooks": [h]})
    print("Adding Monkey Brain hooks to Claude Code settings.")
    sl = cfg.get("statusLine")
    if not sl:
        cfg["statusLine"] = {"type": "command", "command": status_cmd}
        print("Adding the Monkey Brain status line.")
    elif sl.get("command") != status_cmd:
        print()
        print("NOTE: You already have a status line, so it was left alone.")
        print("      Cost, context and usage-limit readouts come from the status line. To get them")
        print("      and keep yours, add these two lines near the top of your status line script:")
        print()
        print("        input=$(cat)")
        print("        curl -s -m 1 -X POST -H 'Content-Type: application/json' --data-binary @- \\")
        print("          http://127.0.0.1:8787/statusline <<<\"$input\" >/dev/null 2>&1 &")
        print()
        print("      Then have the rest of your script read from \"$input\" instead of stdin.")
        print("      (If it already saves stdin in a variable, send that variable instead.)")
        print()
new_text = json.dumps(cfg, indent=indent, ensure_ascii=False) + "\n"
if dry:
    print()
    if new_text == old_text:
        print("No changes to %s." % path)
    else:
        print("Changes to %s:" % path)
        sys.stdout.writelines(difflib.unified_diff(
            old_text.splitlines(True), new_text.splitlines(True), "before", "after"))
else:
    # Writing in place (not replacing the file) keeps a symlinked settings file linked.
    with open(path, "w", encoding="utf-8") as f: f.write(new_text)
PY

if [ "$MODE" = "--remove" ]; then
  if [ -n "$DRY" ]; then
    echo
    echo "Would also stop the helper and delete $PLIST"
  else
    echo "Done. The helper is stopped and won't start again."
  fi
  exit 0
fi

EXTRA=""
[ -n "$LAN" ] && EXTRA="<string>--lan</string>"
PLIST_TEXT="<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$DIR/hub.py</string>$EXTRA</array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardErrorPath</key><string>$DIR/hub-errors.log</string>
</dict></plist>"

if [ -n "$DRY" ]; then
  echo
  echo "Would write the helper's LaunchAgent to $PLIST and start it:"
  echo "$PLIST_TEXT"
  [ -f "$OLD_PLIST" ] && echo "Would also stop and delete the old helper at $OLD_PLIST"
  echo
  if [ -n "$LAN" ]; then echo "The pages would open on this Mac and on your Wi-Fi network."
  else echo "The pages would open on this Mac only."; fi
  exit 0
fi

chmod +x "$DIR/statusline.sh"
printf '%s\n' "$PLIST_TEXT" > "$PLIST"
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

NAME="$(scutil --get LocalHostName 2>/dev/null || hostname -s)"
echo
echo "All set. The helper starts by itself whenever you log in."
if [ -n "$LAN" ]; then
  echo "Open these on this Mac, or on any phone or tablet on the same Wi-Fi:"
  HOST="$NAME.local"
else
  echo "Open these in a browser on this Mac:"
  HOST="localhost"
fi
echo "   http://$HOST:8787/             (Monkey Brain start page)"
echo "   http://$HOST:8787/amp.html     (Code Amp)"
echo "   http://$HOST:8787/arcade.html  (Code Arcade)"
if [ -n "$LAN" ]; then
  echo "Anyone on this Wi-Fi can open them too. Run the installer again without --lan to stop that."
else
  echo "To watch from a phone or tablet on your Wi-Fi, run the installer again with --lan."
fi
echo "Restart any Claude Code sessions that are already open so they pick this up."
