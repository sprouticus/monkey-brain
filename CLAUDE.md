# CLAUDE.md: notes for working on Monkey Brain

Retro visuals and games driven by live Claude Code activity. The package is called **Monkey Brain** (repo `monkey-brain`). There are two parts:

- **Code Amp** (`amp.html`): a Winamp-style visualizer with seven modes.
- **Code Arcade** (`arcade.html`): a game menu that loads six games from `games/`.

A small Python helper (`hub.py`) gets events from Claude Code and serves the pages. See README.md for the user-facing description. This file covers how it works and the rules for changing it.

## Names

- **Monkey Brain** is the whole package (repo, start page, helper, installer). The helper's LaunchAgent is `com.monkeybrain.hub`. The installer also removes the old `com.claudearcade.hub` if it finds it.
- **Code Amp** is the visualizer only. Its screenshots in `docs/` are named `amp-<mode>.jpg`, and `amp-bars.jpg` is its main image.
- **Code Arcade** is the game menu and its games only.
- **Don't put "Claude" in product names.** Anthropic's trademark rules don't allow its names inside other products' names, which is why these are Code Amp and Code Arcade. Describing them as "for Claude Code" in plain text is fine.
- `notes/` is gitignored, for your own local working notes. Don't put anything there that the repo needs.

## Hard rules

- **Scope.** This repo holds only Code Amp, Code Arcade, its six games, the helper and the install scripts. Don't add other pages to it.
- **One self-contained file per page.** All CSS, JS and images (as base64 data URLs) go inline. No outside libraries, no CDNs, no build step, no npm.
- **Plain JS.** Use `var` and functions, nothing fancier, and keep it simple. It must run in **iPadOS 16 Safari**, so older iPads can be used as a spare screen. Avoid canvas `ctx.filter`, and avoid any API newer than Safari 16.
- **`hub.py` uses only Python's built-in modules.** It has to run on macOS `/usr/bin/python3`.
- **Retina canvas.** Set `canvas.width/height = CSS size × devicePixelRatio`, and always set `canvas.style.width/height` to the CSS size. Skipping the style size put the picture in the corner on Retina screens before.
- **Practice mode is never labeled.** Don't show "DEMO" anywhere. When in practice mode, the LIVE/link indicator is hidden.
- **No secrets.** Nothing in this repo needs API keys, tokens or personal info. Don't add any.

## Design rules

These are deliberate design choices. Keep them unless you're intentionally changing the design.

- **One project at a time.** It must look interesting with just one Claude Code session running. Extra projects are a bonus, never required.
- **Loose mapping.** It has to look busy for anyone's workflow (coding, planning, writing docs, filing issues), not just tool-heavy coding. So:
  - While any session is `working`, every page keeps spawning things at a rate set by busyness, even with no events arriving (`ambAcc` in each game).
  - The kind of work only picks the look (color, shape, lane). It never decides *whether* something happens.
  - Any kind a page doesn't recognise (`text`, `task`, `result`, anything added later) still spawns something with a random look (the `onEvent` wrapper around `onEvent0`; `ampKind()` in the Amp). New hook kinds therefore need no page changes.
  - A helper agent starting gives a burst of extra spawns, on top of the game's power-up.
- **No attached wingmen.** Never show extra planes or ships stuck to the player. Helper agents or extra projects give a *level-up* instead: better guns or weapons. The one exception is Code Pilot, where each project is its own independent plane.
- **No permanent color keys** or explanation text along the bottom of game screens. A key can appear on the idle/attract screen.
- **Flat looks.** Use flat colors, no skeuomorphism, and no gradients on game objects (bricks, paddles, etc.).
- **Code Defense** stays simple early-1980s style: plain abstract pixel shapes in solid colors, chunky pixel text, one ground line.
- **Start page (`index.html`)** has its own pixel-art jungle theme: a canvas scene with vines, ferns, fireflies, a wooden title sign and a monkey playing bongos. Clicking him makes him drum faster and say "OOK!", and he looks toward the card under the pointer. Keep it separate from Code Arcade's look: no rainbow bezel stripes or arcade colors.
  - The scene is kept short (74 grid rows, pixel size shrinks so it stays under ~42% of the window height) so the card names sit above the fold on a laptop.
  - Cards show only the name, no description. Card images are `docs/amp-bars.jpg` and `docs/arcade-menu.jpg` (also used in the README). Recapture them in practice mode with the Amp's peak squares sitting on the bars and no game highlighted on the arcade menu.
- **Home button.** Both `amp.html` (title bar, top left) and `arcade.html` (menu corner, menu only) have a pixel monkey head linking to `index.html`. It's the start page monkey's head, drawn from the same `HEAD` sprite and palette. Hidden in full screen. In the arcade, Escape on the menu also goes home.
- **Arcade menu.** Games are sorted alphabetically. Switching between screens uses a *digital glitch* effect, not analog TV static.
- **Radar mode** stays slow and pulsing: about 15 seconds per turn when quiet, about 5 seconds when very busy. Rings breathe, ping rings pulse outward, and dots throb and ring when the sweep passes them.

## How data flows

```
Claude Code hooks (type "command", curl) ──POST /hook──▶ hub.py :8787 ◀──GET /api/pulse?since=N── pages (every 400 ms)
Claude Code status line (statusline.sh) ──POST /statusline──▶ hub.py ◀──GET /api/state── radar mode, Starfighter (every 5 s)
```

### hub.py

- **Hooks are command hooks that run `curl`, not `"type": "http"` hooks.** `"type": "http"` hooks have been seen to silently stop reaching the helper (cause unknown, not IPv6) while command hooks kept working. Don't switch without testing.
- **Installer rules (`install.sh`):** every hook is `"async": true` except SessionEnd, which runs normally because it fires as Claude Code exits. The settings path is `--settings PATH`, else `$CLAUDE_CONFIG_DIR/settings.json`, else `~/.claude/settings.json`. The settings file is written in place (so a symlink stays a symlink), keeps its own indentation, uses `ensure_ascii=False` and ends with a newline, so a git diff shows only insertions. `--dry-run` prints a diff and the LaunchAgent and changes nothing. Pages are this-Mac-only unless `--lan`.

- **Hooks it handles (24 of Claude Code's 34):** SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, PostToolUseFailure, PostToolBatch, PermissionRequest, PermissionDenied, Notification, Elicitation, ElicitationResult, Stop, StopFailure, SubagentStart, SubagentStop, SessionEnd, MessageDisplay, TaskCreated, TaskCompleted, PreCompact, TeammateIdle, CwdChanged, InstructionsLoaded, PostModelSwitch. The rest are setup, blocking or file-watch hooks with nothing worth showing.
- **MessageDisplay** fires while Claude's text streams, so it's the only sign of life during planning and writing. Like every hook except SessionEnd, it's installed with `"async": true`, and `hub.py` sends at most one `text` event per session every 0.8 s (`TEXT_GAP`).
- **Project name** = the last part of the session's `cwd` folder path, or the `session_name` if the status line sets one.
- **Event log** is kept in memory, newest 400 events.
- **`GET /api/pulse?since=N`** returns `{now, boot, last_id, events:[{id,t,project,kind,label}], sessions:[{project,state,subagents,updated}]}`. If `boot` changes, the helper restarted: reset `lastId`.
- **Event kinds:**
  - `read`, `search`, `edit`, `bash`, `web`, `mcp`, `tool` come from PreToolUse, via `tool_kind()`.
  - `prompt`, `wait`, `stop`, `error`, `agent`, `agentdone`, `start`, `end`.
  - Extra "busy" kinds with no fixed look: `text` (MessageDisplay), `result` (PostToolUse), `fail` (PostToolUseFailure, PermissionDenied), `task` / `taskdone` (TaskCreated / TaskCompleted), `compact` (PreCompact), `misc` (minor hooks).
  - Task/Agent tool calls are sent as `tool`, because SubagentStart already sends `agent`.
- **Sessions in `/api/pulse` are merged by project name.** Pages key towers, planes and bosses by name, so two sessions in the same folder used to flip states every poll (one bug: endless "CLEAR +1000"). The merged entry takes the most urgent state (waiting > working > error > done > idle > ended) and adds up helpers. A `working` session with no news for 10 minutes, or a `waiting` one after 30 minutes, is reported as `idle`.
- **Notification means `waiting` unless its type is in `IGNORED_NOTIFICATIONS`** (`idle_prompt`, sent 60 s after Claude goes quiet, and `auth_success`); those are ignored entirely. Unknown types from newer builds, and a missing type (older builds), count as `waiting`: a false alarm beats a missed one. Add a type to the list if it turns out to be harmless. A `waiting` session's 30 minutes count from when it started waiting (`state_at`), since status-line refreshes keep bumping `updated`.
- **Session states:** `idle`, `working`, `waiting` (needs the user's OK), `done`, `error`, `ended`.
- **`GET /api/state`** returns `{now, sessions:[full session objects], limits:{five_hour:{pct,resets_at}, seven_day:{...}}}`. Sessions include `model`, `ctx_pct`, `cost`, `lines_added`, `lines_removed`.
- **`POST /statusline`** stores cost, context and rate limits, and returns the one-line text Claude Code shows.
- **Saved state:** `monkeybrain-state.json`, written every 5 seconds if anything changed. It's gitignored.
- **Blocked from the browser:** `.json .py .sh .tmp .log .md` return 404. `/` serves `index.html`.
- **Listens on 127.0.0.1 (this Mac only) by default.** `--lan` (or `MONKEYBRAIN_LAN=1`) listens on 0.0.0.0, the whole home network. `--local-only` (or `MONKEYBRAIN_LOCAL_ONLY=1`) still works and wins over `--lan`. `MONKEYBRAIN_PORT` changes the port. If you change it, also change `8787` in `install.sh` and `statusline.sh`.

### What every page does

Each page has the same skeleton:

- **`poll()`**
  - Fetches `/api/pulse`.
  - On the first response it doesn't replay old history (it just records `lastId`).
  - New events go through `ingest()`, which spreads a batch over about 450 ms so motion looks smooth.
- **"Busyness" `E` (0 to 1)**
  - Formula: `E = 1 - exp(-(a·working + b·helpers + c·eventsPerSecond))`, smoothed over time.
  - Typical values: a = 0.25 to 0.4, b = 0.15, c = 0.3 to 0.35.
  - It drives speed, density and intensity.
- **Practice mode (`startDemo()`)**
  - Fakes activity for made-up projects (`my-app`, `website`, `api-server`).
  - It starts when:
    - the page is opened as `file:`,
    - the address has `?demo`, or
    - **automatically**, after 2 failed polls if the helper has never answered (`window.__demo`). This is what makes GitHub Pages work.
  - Once live, a lost connection shows NO SIGNAL instead of switching to practice mode.
- **6-hour reload.** Every page reloads itself every 6 hours so it can run all day.
- **Hidden tabs** poll every 3 s instead of 400 ms.

### Code Arcade (`arcade.html`)

- **Menu.** The `GAMES` array is sorted by name at runtime. Each entry has `{id, name, file, d (subtitle), img (base64 JPEG thumbnail)}`.
- **Games load in an iframe** as `games/<x>.html?embed=1`. Code Invaders hides its FULL button when embedded.
- **Remembers the last game** in localStorage `claudearcade.game`. `arcade.html?game=<id>` opens a game directly.
- **Game ids:** `defense`, `invaders`, `pilot`, `vortex`, `spacefield`, `starfighter`.
- **Frame and layout.**
  - The frame is nested divs making a flat rainbow bezel.
  - The menu is a 3×2 grid, one column on phones (≤600px).
  - Arrow keys, Enter and Escape work, and so does a double-click on the bezel for full screen.
- **Glitch effect** = `burstStatic(ms)`:
  - A canvas overlay draws torn color bars and corrupted blocks.
  - The `.screen.glitch` CSS class adds jitter and a hue shift.
  - The on-screen game name has red and cyan split edges.
- **Thumbnails are baked into `arcade.html`.**
  - After changing a game's look, recapture its thumbnail: 640×480 screenshot of `games/<x>.html?embed=1` in practice mode, JPEG quality about 80.
  - Then replace that entry's `img` data URL.
  - Exception: Code Pilot's thumbnail is a hand-picked night-sky shot. Keep it unless you're intentionally replacing it.

### Code Amp (`amp.html`)

- **Modes:**
  - `MODES = ['bars','scope','warp','fire','gate','rain','radar']`.
  - The button label for `fire` is **BURST**.
  - The current mode is stored in localStorage `ccvis.mode`.
- **Layout pieces:**
  - LCD strip at the top: clock, scrolling ticker, EV/S, SESS, AGNT, LOAD.
  - The stage, with the mode buttons below it.
  - Session "LEDs" at the bottom left.
- **Narrow windows.** At ≤760px, the mode buttons fold into a `#modebtn` dropdown (`.modewrap.open`).
- **Full screen** is the square `#full` button in the title bar.
- **What each mode does:**
  - **scope:** a bench oscilloscope.
    - Text, grid and cursors are square 2 px cells (`SCELL`) on a low-res canvas, matching the LCD's dot size, with no gaps between dots. The waves are smooth full-resolution lines one cell thick. Keep that mix: all-pixel waves looked rough.
    - One project (or none): one full-screen green wave, with cursors that follow its top and bottom.
    - Several projects: one strip each (up to 6, fewer on short screens) with a color tab, steps per second and ΔV. A waiting project goes flat amber with a blinking NEEDS YOU.
    - The status badge is RUN (working), HOLD (a project is waiting) or AUTO (nothing running). Volts and milliseconds are made up, but the readouts measure the drawn wave.
  - **warp:** activity rings that are born at the core and fly outward, so the center is now and the edge is a little while ago.
    - Kind of work = color + dash pattern (`WK`). Each project's rings are brightest on its own side of the circle.
    - Prompt = a pale ring that overtakes the others. Error = a broken red ring. Waiting (with nothing working) = slow amber pulses.
    - Everything is part of a circle. No radial spikes, wedges or sweeping hand (that's Radar).
  - **burst (`fire`):** a club starburst light: a ball of lenses throws two-tone beams through haze into a simple 3D room and leaves pools of light on the floor and walls.
    - A step lights a fan of beams in that kind's color (`SBK`). Each project owns its own beams. Busier = faster spin and more beams lit.
    - Prompt = every beam, and the ball reverses. Finished = full rainbow. Error = red. Waiting (with nothing working) = slow amber.
    - **No strobing:** beams always fade in and out.
    - This is the heaviest mode, so it draws at most 720 px wide and scales up. If it stutters on a tablet, use fewer beams.
  - **gate:** slit-scan corridor. A prompt flips the walls. Palettes change every 20 s.
  - **rain:**
    - Three depth layers of mirrored half-width katakana, drawn from pre-rendered glyph atlases.
    - Event labels spell out down the screen, at most one about every 1.4 s.
    - Waiting turns the rain amber. Errors fall in red.
  - **radar:**
    - Six sectors: READ, SEARCH, EDIT, CMD, WEB, TOOLS.
    - Blips light up when the sweep passes.
    - Left panel: an A–F list of recent steps and bars per kind of work.
    - Right panel: live readouts from `/api/state`.
    - Panels stack under the radar on tall screens.

### Games (`games/`)

| File | Notes |
|---|---|
| `defense.html` | **Missile defense.** One tower per project. Shapes per kind: diamond=read, ring=search, dart=edit, block=command (3 hits, drops bombs), plus=web (2 hits), X=tools. Low-res canvas: pixel size = min(viewport)×dpr/170. Waiting means that tower blinks amber and holds fire. High score stored in `codedefense.hi`. |
| `invaders.html` | **Pixel shooter.** One ship that levels up per live project, LV1–LV5: twin shot, spread + shield, side pods, homing missiles. One boss per waiting project. High score stored in `codestorm.hi` (old name, kept). |
| `pilot.html` | **WWII top-down, Time Pilot style.** One independent plane per project, each in its own color (`PCOLS`). The camera follows the first project's plane, and the others stay within a leash and steer apart. Enemies are tagged with their project and chase that project's plane. Helper agents give **gun upgrades**: twin guns, then a 4-way spread. No wingmen. Sky palette changes on each new prompt. |
| `vortex.html` | **Tempest-style tunnel.** 12 lanes in 6 kind pairs. A prompt morphs the tunnel shape. Finishing triggers a "superzap" that clears the screen. |
| `spacefield.html` | **Flat asteroids, early home-console style.** Low-res canvas (pixel size = min(viewport)/170), black background, one flat color per thing. No glow, shading, stars or scan lines. Rocks are ragged lumps that don't turn. Rock size and color by kind of work (`KIND` sets the size, `FLAT` the color). Wide block digits: cleared on the left, sector on the right, in a color that changes each sector. The page's HTML text is hidden, and `draw()` reads it and redraws it in pixels. The ship stays between 20% and 88% of screen height. Use original shapes only. |
| `starfighter.html` | **First-person cockpit**, flat-shaded 3D solids. Red shield arcs show the 5-hour usage limit left (from `/api/state`). |

## Testing

- **Practice mode.** Serve the folder statically (`python3 -m http.server 8899`) and open any page. It should drop into practice mode within about a second.
- **Live.** Run `MONKEYBRAIN_PORT=8790 python3 hub.py`, then POST fake hooks:
  ```
  curl -X POST localhost:8790/hook -H 'Content-Type: application/json' \
    -d '{"hook_event_name":"PreToolUse","session_id":"t1","cwd":"/x/test-project","tool_name":"Read","tool_input":{"file_path":"/x/a.py"}}'
  ```
  Loop that with a mix of tools to check the pages respond. Also send UserPromptSubmit, PermissionRequest and Stop to see the prompt, waiting and finished states.
- **Screen sizes.** Check desktop (about 1100×700), iPad (1024×768) and phone (390×844). Headless Chrome via Playwright works well for screenshots.
- **The installer is macOS-only** (launchctl, scutil). To test it on Linux, put stub `launchctl` and `scutil` scripts in front of PATH and point HOME at a temp folder.
- **Before posting:** search for personal details and real project names. Practice mode must only use made-up names.
