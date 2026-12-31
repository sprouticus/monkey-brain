# Monkey Brain

Keep your primate brain entertained while [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) writes your code: retro visuals and games driven by what Claude is doing.

Every time Claude reads a file, runs a command, edits code or searches the web, something happens on screen. The busier Claude is, the more is going on. When Claude needs your OK, the screen tells you. When it finishes, you get a little celebration.

There are two parts:

- **Code Amp.** A Winamp-style visualizer with seven modes: bars, scope, warp, burst, gate, rain and radar.
- **Code Arcade.** Six games that play themselves, driven by your Claude Code activity.

Both run in any web browser, so you can keep one up on a spare tablet, a phone, or a second monitor while you work. A start page with a drumming pixel monkey links to both, and the little monkey head in the top-left corner of each page takes you back to it.

![Code Amp in bars mode](docs/amp-bars.jpg)

![Code Arcade menu](docs/arcade-menu.jpg)

> Fan project. Not made by or affiliated with Anthropic.

---

## Try it without installing anything

Open `index.html` in a browser, or visit the GitHub Pages link for this repo if it has one. When the pages can't find the helper (see below), they switch to **practice mode** and play made-up activity so you can see what everything does.

---

## Code Amp

| Mode | What you see |
|---|---|
| **Bars** | A classic spectrum analyzer. Different kinds of work hit different parts of the spectrum. |
| **Scope** | A bench oscilloscope with a pixel-text readout. One project fills the screen with a single green wave. With more, each gets its own strip, color and tab, and a project that needs you goes flat and amber. |
| **Warp** | Rings of activity that fly outward from a glowing core, like the grooves of a record. Each kind of work has its own color and dash pattern: long orange arcs for edits, chunky pink blocks for commands, and so on. |
| **Burst** | A club starburst light. Colored beams sweep through haze and leave pools of light on the floor. Each step lights up a fan of beams, a new prompt lights them all, and a finished task turns them into a rainbow. |
| **Gate** | A slit-scan "stargate" corridor. A new prompt flips the walls. |
| **Rain** | Falling green digital rain. Each step Claude takes drops a bright line that spells out what it's doing. |
| **Radar** | A sweeping radar with six slices, one per kind of work. Each step drops a dot. Side panels list recent steps and live numbers: context used, usage limits, cost and lines changed. |

The display along the top always shows what Claude is doing, how many steps per second, and the overall load.

When the window is narrow, the mode buttons fold into one menu button. The square button in the top right corner goes full screen. The monkey head in the top left corner goes back to the start page.

| | |
|---|---|
| ![Scope mode](docs/amp-scope.jpg) | ![Warp mode](docs/amp-warp.jpg) |
| ![Burst mode](docs/amp-burst.jpg) | ![Gate mode](docs/amp-gate.jpg) |
| ![Radar mode](docs/amp-radar.jpg) | ![Rain mode](docs/amp-rain.jpg) |

## Code Arcade

| Game | Style | What Claude's activity does |
|---|---|---|
| **Code Defense** | Early-80s missile defense | Each project gets a missile tower. Each step drops a shape from the sky that the towers shoot down. |
| **Code Invaders** | Pixel space shooter | Each step sends an invader. More projects level up your ship's weapons. |
| **Code Pilot** | WWII top-down dogfight | Each project gets its own plane. Each step sends an enemy plane. Helper agents upgrade that plane's guns. |
| **Code Vortex** | Vector tunnel shooter | Shapes climb the tunnel lanes, one lane pair per kind of work. A new prompt reshapes the tunnel. |
| **Space Field** | Flat, early home-console asteroid shooter | Each step drops in an asteroid, colored by kind of work. Commands make the biggest rocks. |
| **Starfighter** | First-person cockpit | Each step warps in a 3D enemy. The red shield arcs show how much of your 5-hour usage limit is left. |

In every game, the shape and color of an enemy tells you what kind of work it stands for (reading, searching, editing, running commands, web lookups, or other tools). A new prompt starts a new wave. A finished task clears the screen. When a project needs your OK, play pauses for that project and the screen says so.

Click a game, or use the arrow keys and **Enter**, to play. The **◀ GAMES** tab under the screen goes back to the menu. On the menu, the monkey head in the corner (or **Escape**) goes back to the start page.

| | |
|---|---|
| ![Code Defense](docs/game-defense.jpg) | ![Code Pilot](docs/game-pilot.jpg) |
| ![Code Vortex](docs/game-vortex.jpg) | ![Starfighter](docs/game-starfighter.jpg) |
| ![Space Field](docs/game-spacefield.jpg) | ![Code Invaders](docs/game-invaders.jpg) |

---

## Hook it up to your own Claude Code (macOS)

You need:

- A Mac with Claude Code installed
- Python 3. Macs have it at `/usr/bin/python3`. If macOS asks to install developer tools the first time, say yes.

### 1. Download

Click the green **Code** button on this page, choose **Download ZIP**, and unzip it. Put the folder somewhere it can stay, like your Documents folder. The helper runs from wherever the folder is.

### 2. Run the installer

Open **Terminal**. Type `bash ` (with a space after it), drag `install.sh` from the folder into the Terminal window, and press **Return**.

The installer does three things:

1. **Backs up your settings.** It copies your Claude Code settings file to a dated backup file first. That's `~/.claude/settings.json`, or `$CLAUDE_CONFIG_DIR/settings.json` if you set `CLAUDE_CONFIG_DIR`. To use a different file, add `--settings /path/to/settings.json`.
2. **Connects Claude Code.** It adds hooks that tell the helper what Claude is doing. They run in the background, so they never slow Claude down. It also adds a status line that reports cost, context and usage limits. If you already have a status line, it leaves yours alone and prints two lines you can add to it (see [Already have a status line?](#already-have-a-status-line)).

The installer keeps your settings file's indentation and characters as they are, so if you keep it in git, the diff only shows the added lines. It also works when the settings file is a symlink.

**Want to look first?** Run `bash install.sh --dry-run`. It shows exactly what would change in your settings file, plus the background helper it would set up, and changes nothing.
3. **Starts the helper.** It installs a small background helper (`hub.py`) that starts by itself when you log in.

### 3. Restart Claude Code

Close and reopen any Claude Code sessions that were already running.

### 4. Open the pages

The installer prints the web addresses:

```
http://localhost:8787/             (start page linking to both)
http://localhost:8787/amp.html
http://localhost:8787/arcade.html
```

**On an iPad or iPhone:** run the installer with `--lan` first (see [Privacy](#privacy-who-can-see-it)). It then prints addresses like `http://YOUR-MAC-NAME.local:8787/amp.html`. Make sure the device is on the same Wi-Fi as your Mac, open the address in Safari, tap the **Share** button, and choose **Add to Home Screen**. Each page gets its own icon and opens full screen.

### Already have a status line?

Cost, context and usage-limit numbers come from Claude Code's status line. If you already have one, the installer leaves it alone. To keep yours and still send those numbers to Monkey Brain, add these two lines near the top of your status line script:

```bash
input=$(cat)
curl -s -m 1 -X POST -H 'Content-Type: application/json' --data-binary @- \
  http://127.0.0.1:8787/statusline <<<"$input" >/dev/null 2>&1 &
```

Then have the rest of your script read from `"$input"` instead of stdin. If it already saves stdin in a variable, send that variable instead. The `curl` runs in the background, so your status line prints just as fast as before.

---

## Privacy: who can see it

By default, the pages open **only on your Mac**. They show what Claude is working on, like file names and the start of the commands it runs, and they have no password.

The helper also refuses requests addressed to any other web address (its Host check) and event posts sent by other websites (its Origin and JSON checks), so a web page you visit can't read your activity or send fake events.

To watch from a phone or tablet, run the installer like this instead:

```
bash install.sh --lan
```

Then anyone on the same Wi-Fi network can open the pages. That's handy at home, but think twice on shared Wi-Fi like an office or a café. You can switch back by running the installer again without `--lan`.

*Upgrading from an earlier version?* Wi-Fi access used to be on by default. Running the new installer without `--lan` switches it to this Mac only.

The helper never sends anything to the internet. It only listens for Claude Code on your Mac and serves these pages.

---

## Uninstall

```
bash install.sh --remove
```

This stops the helper and removes the hooks and status line it added. Your other Claude Code settings stay as they were, and a backup is saved first anyway. Then you can delete the folder.

---

## How it works

```
Claude Code ──hooks──▶ hub.py (port 8787) ──▶ pages in your browser
            ──status line──▶
```

- **Claude Code hooks** run a short `curl` command that sends an event to the helper whenever Claude starts a session, gets a prompt, writes text, uses a tool, adds a to-do, needs permission, finishes, or starts a helper agent. Anything Claude does keeps the screen moving, so it works whether you're coding, planning or writing docs.
- **The status line** sends cost, context use and usage-limit numbers.
- **`hub.py`** keeps a short log of recent events and serves the pages. It only uses Python's built-in modules, with nothing to install.
- **The pages** ask the helper for new events several times a second and turn them into visuals.

Everything is plain HTML and JavaScript with no build step and no outside libraries. Each page is a single file.

| File | What it is |
|---|---|
| `index.html` | Start page linking to both |
| `amp.html` | Code Amp |
| `arcade.html` | Code Arcade game menu |
| `games/*.html` | The six games (each also works on its own) |
| `hub.py` | The helper |
| `install.sh` | Installer and uninstaller (macOS) |
| `statusline.sh` | Status line script the installer sets up |

Handy extras:

- Add `?demo` to any page address to force practice mode.
- `arcade.html?game=pilot` opens straight into a game. The game names are `defense`, `invaders`, `pilot`, `vortex`, `spacefield` and `starfighter`.
- To use a different port, set `MONKEYBRAIN_PORT` before starting `hub.py`. Then change `8787` in `install.sh` and `statusline.sh` to match.

---

## Troubleshooting

- **Pages show practice mode instead of your real activity.** The helper isn't running or can't be reached. On your Mac, open `http://localhost:8787/`. If that doesn't load, run the installer again.
- **Nothing moves when Claude works.** Restart your Claude Code sessions so they pick up the new hooks.
- **"NO SIGNAL" on a tablet or phone.** Check that it's on the same Wi-Fi as your Mac, and that you installed with `--lan`.
- **Usage-limit and cost numbers show `--`.** These come from the status line. If you already had your own status line, the installer left it alone, so these numbers aren't sent. Add the two lines from [Already have a status line?](#already-have-a-status-line) to your script.

---

## License

MIT. See [LICENSE](LICENSE).

Claude and Claude Code are trademarks of Anthropic. This is an independent fan project and isn't affiliated with or endorsed by Anthropic. The games are original works inspired by classic arcade styles.
