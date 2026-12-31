#!/usr/bin/env python3
"""Monkey Brain helper.

Runs on the Mac where you use Claude Code. It:
  - serves the pages in this folder (Code Amp and Code Arcade)
  - receives Claude Code hook events at       POST /hook
  - receives Claude Code status line data      POST /statusline
  - shares session totals and usage limits     GET  /api/state
  - streams recent activity to the pages       GET  /api/pulse?since=N

Only uses Python's built-in modules. Start it with:  python3 hub.py
Only this Mac can open the pages. Add --lan (or set MONKEYBRAIN_LAN=1) to let
phones and tablets on the same Wi-Fi open them too. --local-only (or
MONKEYBRAIN_LOCAL_ONLY=1) still works and wins over --lan.
"""
import ipaddress, json, os, sys, threading, time
from collections import deque
from urllib.parse import urlparse, parse_qs
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

PORT = int(os.environ.get("MONKEYBRAIN_PORT", "8787"))
LAN = "--lan" in sys.argv or os.environ.get("MONKEYBRAIN_LAN") == "1"
LOCAL_ONLY = not LAN or "--local-only" in sys.argv or os.environ.get("MONKEYBRAIN_LOCAL_ONLY") == "1"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "monkeybrain-state.json")
ENDED_KEEP = 60 * 60       # show ended sessions for an hour
STALE_WORKING = 10 * 60    # a "working" session with no news for this long is shown as idle
STALE_WAITING = 30 * 60    # a session "waiting" this long (since it started waiting) is shown as idle
# Notification types that do NOT mean Claude is blocked on the user. These change nothing
# and push no event. Every other type, including new ones from future builds and a missing
# type (older builds), counts as "waiting": a false alarm beats a missed one.
IGNORED_NOTIFICATIONS = {"idle_prompt", "auth_success"}
BG_SHELL_MAX = 10 * 60     # a background shell command counts as "still running" for at most this long
DEBUG_LOG = os.path.join(HERE, "hook-debug.log")   # one line per hook received; trimmed as it grows
DEBUG_MAX = 512 * 1024
TEXT_GAP = 0.8             # at most one "text" event per session this often (MessageDisplay is chatty)
LATE_GRACE = 3             # hooks run in the background, so some land just after Stop; ignore those (curl gives up at 2 s)
LATE_EVENTS = {"MessageDisplay", "PostToolUse", "PostToolBatch", "PostToolUseFailure", "PermissionDenied"}
lock = threading.Lock()


def load_state():
    try:
        with open(STATE_FILE) as f:
            s = json.load(f)
    except Exception:
        s = {}
    s.setdefault("sessions", {})
    s.setdefault("limits", {})
    s.pop("spans", None)
    return s


state = load_state()
dirty = False

# Short in-memory log of what Claude Code is doing, for the pages.
BOOT = time.time()
events = deque(maxlen=400)
event_seq = 0


def tool_kind(name):
    if name == "Bash":
        return "bash"
    if name in ("Edit", "MultiEdit", "Write", "NotebookEdit"):
        return "edit"
    if name == "Read":
        return "read"
    if name in ("Grep", "Glob", "LS"):
        return "search"
    if name in ("WebFetch", "WebSearch"):
        return "web"
    if name in ("Task", "Agent"):
        return "tool"   # SubagentStart sends "agent", so don't count helpers twice
    if name and name.startswith("mcp__"):
        return "mcp"
    return "tool"


def push_event(project, kind, label):
    global event_seq
    event_seq += 1
    events.append({"id": event_seq, "t": time.time(), "project": project,
                   "kind": kind, "label": short(label, 80)})


def save_loop():
    global dirty
    while True:
        time.sleep(5)
        with lock:
            if not dirty:
                continue
            data = json.dumps(state)
            dirty = False
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w") as f:
            f.write(data)
        os.replace(tmp, STATE_FILE)


def short(text, n=70):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def describe_tool(name, inp):
    inp = inp or {}
    base = lambda p: os.path.basename(str(p or "")) or "a file"
    if name == "Bash":
        return "Running " + short(inp.get("command", "a command"), 60)
    if name in ("Edit", "MultiEdit", "Write", "NotebookEdit"):
        return "Editing " + base(inp.get("file_path") or inp.get("notebook_path"))
    if name == "Read":
        return "Reading " + base(inp.get("file_path"))
    if name in ("Grep", "Glob", "LS"):
        return "Searching the code"
    if name in ("WebFetch", "WebSearch"):
        return "Looking things up online"
    if name in ("Task", "Agent"):
        return "Handing work to a helper agent"
    if name and name.startswith("mcp__"):
        parts = name.split("__")
        return "Using " + (parts[1] if len(parts) > 1 else "a connector")
    return "Using " + (name or "a tool")


def session_for(payload, now):
    sid = payload.get("session_id") or "unknown"
    cwd = payload.get("cwd") or (payload.get("workspace") or {}).get("current_dir") or ""
    s = state["sessions"].setdefault(sid, {
        "id": sid, "project": os.path.basename(cwd.rstrip("/")) or "unknown",
        "state": "idle", "activity": "Ready", "started": now, "subagents": 0,
    })
    if cwd:
        s["project"] = os.path.basename(cwd.rstrip("/")) or s["project"]
    s["updated"] = now
    return s


def needs_user(p):
    t = p.get("notification_type")
    return t not in IGNORED_NOTIFICATIONS


def debug_log(p, now):
    try:
        inp = p.get("tool_input") or {}
        bits = [time.strftime("%H:%M:%S", time.localtime(now)), p.get("hook_event_name", "?"),
                "sess=" + str(p.get("session_id", ""))[:8]]
        if p.get("agent_id"):
            bits.append("agent=" + str(p.get("agent_id"))[:8] + "/" + str(p.get("agent_type", "")))
        if p.get("tool_name"):
            bits.append("tool=" + str(p.get("tool_name")))
        if isinstance(inp, dict) and inp.get("run_in_background"):
            bits.append("BACKGROUND")
        if p.get("notification_type"):
            bits.append("note=" + str(p.get("notification_type")))
        if os.path.exists(DEBUG_LOG) and os.path.getsize(DEBUG_LOG) > DEBUG_MAX:
            with open(DEBUG_LOG) as f:
                keep = f.readlines()[-2000:]
            with open(DEBUG_LOG, "w") as f:
                f.writelines(keep)
        with open(DEBUG_LOG, "a") as f:
            f.write(" ".join(bits) + "\n")
    except Exception:
        pass


def background_busy(s, now):
    """True while helper agents or background shell commands are still running after Claude's turn ended."""
    s["bg_shells"] = [t for t in s.get("bg_shells", []) if now - t < BG_SHELL_MAX]
    return bool(s.get("bg_agents")) or bool(s["bg_shells"])


def handle_hook(p):
    now = time.time()
    ev = p.get("hook_event_name", "")
    debug_log(p, now)
    if ev == "Notification" and not needs_user(p):
        return
    s = session_for(p, now)
    before = s.get("state")
    from_agent = bool(p.get("agent_id"))
    if ev in LATE_EVENTS and not from_agent and now - s.get("stopped_at", 0) < LATE_GRACE:
        return  # leftover from the turn that just ended, not new work
    if ev in ("Stop", "StopFailure"):
        s["stopped_at"] = now
        s["turn_open"] = False
    elif ev == "UserPromptSubmit" or (not from_agent and ev in ("PreToolUse", "MessageDisplay")):
        s["stopped_at"] = 0
        s["turn_open"] = True
    unknown_agent = ev == "SubagentStop" and from_agent and str(p["agent_id"]) not in s.get("bg_agents", [])
    if ev == "SessionStart":
        s.update(state="idle", activity="Ready")
        m = p.get("model")
        if isinstance(m, dict):
            s["model"] = m.get("display_name") or m.get("id")
        elif m:
            s["model"] = m
    elif ev == "UserPromptSubmit":
        s.update(state="working", activity="Thinking…")
    elif ev == "PreToolUse":
        s.update(state="working", activity=describe_tool(p.get("tool_name"), p.get("tool_input")))
        inp = p.get("tool_input") or {}
        if p.get("tool_name") == "Bash" and isinstance(inp, dict) and inp.get("run_in_background"):
            s.setdefault("bg_shells", []).append(now)
        if p.get("tool_name") in ("KillShell", "KillBash", "TaskStop") and s.get("bg_shells"):
            s["bg_shells"].pop(0)
    elif ev in ("PostToolUse", "PostToolBatch"):
        if s.get("state") == "waiting":
            s["state"] = "working"
    elif ev == "PostToolUseFailure":
        s.update(state="working", activity="Retrying after a failed step")
    elif ev == "PermissionRequest":
        s.update(state="waiting", activity="Needs your OK: " + describe_tool(p.get("tool_name"), p.get("tool_input")))
    elif ev == "Notification":
        msg = p.get("message") or "Waiting for you"
        s.update(state="waiting", activity=short(msg))
    elif ev == "Stop":
        if background_busy(s, now):
            # Claude's reply is done, but helper agents or shell commands are still going.
            s.update(state="working", activity="Background tasks running")
        else:
            s.update(state="done", activity="Finished. Your turn.")
    elif ev == "StopFailure":
        s.update(state="error", activity="Stopped on an error")
    elif ev == "SubagentStart":
        aid = str(p.get("agent_id") or now)
        s.setdefault("bg_agents", [])
        if aid not in s["bg_agents"]:
            s["bg_agents"].append(aid)
        s["subagents"] = len(s["bg_agents"])
        if s.get("state") == "done":
            s.update(state="working", activity="Background tasks running")
    elif ev == "SubagentStop":
        aid = str(p.get("agent_id") or "")
        ids = s.get("bg_agents", [])
        if aid in ids:
            ids.remove(aid)
        elif ids and not aid:
            ids.pop(0)
        s["subagents"] = len(ids)
        # A background helper's own steps change the activity text, so go by whether
        # Claude's turn is over, not by the text.
        if s.get("state") == "working" and not s.get("turn_open", True) \
                and not background_busy(s, now):
            s.update(state="done", activity="Finished. Your turn.")
    elif ev == "SessionEnd":
        s.update(state="ended", activity="Session closed", ended=now)
    elif ev == "MessageDisplay":
        if s.get("state") not in ("waiting",):
            s.update(state="working", activity="Writing…")
    elif ev in ("TaskCreated", "TaskCompleted", "PreCompact", "PostCompact",
                "TeammateIdle", "CwdChanged", "InstructionsLoaded"):
        if ev == "PreCompact":
            s["activity"] = "Compacting the conversation"
    elif ev == "PermissionDenied":
        s.update(state="working", activity="Auto mode blocked a step")
    elif ev == "Elicitation":
        s.update(state="waiting", activity="A connector needs your input")
    elif ev == "ElicitationResult":
        if s.get("state") == "waiting":
            s["state"] = "working"
    elif ev == "PostModelSwitch":
        m = p.get("to_model")
        if isinstance(m, dict):
            m = m.get("display_name") or m.get("id")
        if m:
            s["model"] = m
    if s.get("state") != before:
        s["state_at"] = now
    # feed the pages
    proj = s["project"]
    if ev == "PreToolUse":
        push_event(proj, tool_kind(p.get("tool_name")), s["activity"])
    elif ev == "UserPromptSubmit":
        push_event(proj, "prompt", "New prompt")
    elif ev in ("PermissionRequest", "Notification"):
        push_event(proj, "wait", s["activity"])
    elif ev == "Stop":
        push_event(proj, "stop", "Finished")
    elif ev == "StopFailure":
        push_event(proj, "error", "Stopped on an error")
    elif ev == "SubagentStart":
        push_event(proj, "agent", "Helper agent started")
    elif ev == "SubagentStop" and not unknown_agent:  # Claude Code's own internal helpers stop without ever starting
        push_event(proj, "agentdone", "Helper agent finished")
    elif ev == "SessionStart":
        push_event(proj, "start", "Session started")
    elif ev == "SessionEnd":
        push_event(proj, "end", "Session closed")
    # Extra signals. Pages don't need to know these kinds: anything a page doesn't
    # recognise just counts as "Claude is busy" and gets a random look.
    elif ev == "PostToolUse":
        push_event(proj, "result", "")
    elif ev == "PostToolUseFailure":
        push_event(proj, "fail", "Retrying after a failed step")
    elif ev == "PermissionDenied":
        push_event(proj, "fail", s["activity"])
    elif ev == "MessageDisplay":
        if now - s.get("_text_at", 0) >= TEXT_GAP:
            s["_text_at"] = now
            push_event(proj, "text", "Writing")
    elif ev == "TaskCreated":
        subj = p.get("task_subject") or p.get("subject") or (p.get("task") or {}).get("subject")
        push_event(proj, "task", ("New to-do: " + str(subj)) if subj else "Adding a to-do")
    elif ev == "TaskCompleted":
        push_event(proj, "taskdone", "To-do done")
    elif ev == "PreCompact":
        push_event(proj, "compact", "Compacting the conversation")
    elif ev in ("TeammateIdle", "CwdChanged", "InstructionsLoaded", "PostModelSwitch"):
        push_event(proj, "misc", "")


def pulse(since):
    now = time.time()
    new = [e for e in events if e["id"] > since][-100:]
    # Pages key everything by project name, so sessions that share a name are
    # merged into one entry (otherwise their states flip back and forth every poll).
    rank = {"waiting": 6, "working": 5, "error": 4, "done": 3, "idle": 2, "ended": 1}
    merged = {}
    for s in state["sessions"].values():
        if s.get("state") == "ended" and now - s.get("ended", now) > 120:
            continue
        quiet = now - s.get("updated", now)
        if quiet > 12 * 3600:
            continue
        st = s.get("state")
        waited = now - s.get("state_at", s.get("updated", now))  # state_at is missing in older saved state
        if (st == "working" and quiet > STALE_WORKING) or (st == "waiting" and waited > STALE_WAITING):
            st = "idle"
        name = s.get("name") or s.get("project")
        m = merged.get(name)
        if not m:
            merged[name] = {"project": name, "state": st, "subagents": s.get("subagents", 0),
                            "updated": s.get("updated"), "count": 1}
            continue
        if rank.get(st, 0) > rank.get(m["state"], 0):
            m["state"] = st
        m["subagents"] += s.get("subagents", 0)
        m["updated"] = max(m["updated"] or 0, s.get("updated") or 0)
        if st != "ended":
            m["count"] += 1
    sess = list(merged.values())
    return {"now": now, "boot": BOOT, "last_id": event_seq, "events": new, "sessions": sess}


def handle_status(p):
    now = time.time()
    s = session_for(p, now)
    cost = p.get("cost") or {}
    ctx = p.get("context_window") or {}
    model = p.get("model") or {}
    s["cost"] = cost.get("total_cost_usd")
    s["lines_added"] = cost.get("total_lines_added")
    s["lines_removed"] = cost.get("total_lines_removed")
    s["duration_ms"] = cost.get("total_duration_ms")
    s["ctx_pct"] = ctx.get("used_percentage")
    if model:
        s["model"] = model.get("display_name") or model.get("id") or s.get("model")
    pr = p.get("pr") or {}
    if pr.get("number"):
        s["pr"] = pr.get("number")
    if p.get("session_name"):
        s["name"] = p["session_name"]
    rl = p.get("rate_limits")
    if isinstance(rl, dict):
        for key in ("five_hour", "seven_day"):
            v = rl.get(key)
            if isinstance(v, dict) and v.get("used_percentage") is not None:
                state["limits"][key] = {"pct": v.get("used_percentage"),
                                        "resets_at": v.get("resets_at"), "seen": now}
    # one-line text for Claude Code's own status bar
    bits = [s.get("model") or "Claude"]
    if s.get("ctx_pct") is not None:
        bits.append("context %d%%" % round(s["ctx_pct"]))
    if s.get("cost") is not None:
        bits.append("$%.2f" % s["cost"])
    fh = state["limits"].get("five_hour")
    if fh:
        bits.append("5h %d%%" % round(fh["pct"]))
    return " · ".join(bits)


def public_state():
    now = time.time()
    out = []
    for sid, s in list(state["sessions"].items()):
        if s.get("state") == "ended" and now - s.get("ended", now) > ENDED_KEEP:
            del state["sessions"][sid]
            continue
        if now - s.get("updated", now) > 24 * 3600:
            del state["sessions"][sid]
            continue
        out.append(s)
    return {"now": now, "sessions": out, "limits": state["limits"]}


def host_allowed(value):
    """True if a Host header (or an Origin's host) names this helper. Refusing
    other domain names stops DNS rebinding: a web page whose domain is pointed
    at 127.0.0.1 can't read the API. Rebinding needs a real domain name, so in
    --lan mode any address written as numbers, and any .local name, is fine."""
    v = (value or "").strip().lower()
    if v.startswith("["):                      # [::1] or [::1]:8787
        name, sep, rest = v[1:].partition("]")
        if not sep or (rest and not rest.startswith(":")):
            return False
        port = rest[1:] if rest else None
    elif v.count(":") == 1:
        name, port = v.split(":")
    elif ":" in v:
        return False
    else:
        name, port = v, None
    if not name or (port is not None and port != str(PORT)):
        return False
    if name in ("127.0.0.1", "localhost", "::1"):
        return True
    if LOCAL_ONLY:
        return False
    if name.endswith(".local") and len(name) > len(".local"):
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=HERE, **k)

    def log_message(self, *a):
        pass  # stay quiet

    def end_headers(self):
        # Make browsers check for a newer copy of each page every time, so an
        # update (or a page cached from an older setup on the same port) never sticks.
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        if host_allowed(self.headers.get("Host")):
            return True
        self.send_error(403)
        return False

    def do_HEAD(self):
        if self._host_ok():
            super().do_HEAD()

    def do_GET(self):
        if not self._host_ok():
            return
        if self.path.startswith("/api/state"):
            with lock:
                self._json(200, public_state())
            return
        if self.path.startswith("/api/pulse"):
            try:
                since = int(parse_qs(urlparse(self.path).query).get("since", ["0"])[0])
            except ValueError:
                since = 0
            with lock:
                self._json(200, pulse(since))
            return
        if urlparse(self.path).path.endswith((".json", ".py", ".sh", ".tmp", ".log", ".md")):
            self.send_error(404)
            return
        if self.path in ("/", ""):
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        global dirty
        if not self._host_ok():
            return
        if self.path.startswith(("/hook", "/statusline")):
            # Browsers add Origin to cross-site POSTs; curl doesn't. And a page can only
            # send application/json after a CORS preflight, which this helper never answers.
            origin = self.headers.get("Origin")
            if origin is not None and not host_allowed(urlparse(origin).netloc):
                self.send_error(403)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_error(415)
                return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            payload = {}
        if self.path.startswith("/hook"):
            with lock:
                handle_hook(payload)
                dirty = True
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif self.path.startswith("/statusline"):
            with lock:
                line = handle_status(payload)
                dirty = True
            body = line.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)


if __name__ == "__main__":
    threading.Thread(target=save_loop, daemon=True).start()
    host = "127.0.0.1" if LOCAL_ONLY else "0.0.0.0"
    print("Monkey Brain helper running on port %d (%s)" % (PORT, "this Mac only" if LOCAL_ONLY else "your home network"))
    ThreadingHTTPServer((host, PORT), Handler).serve_forever()
