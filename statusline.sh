#!/bin/bash
# Claude Code status line: passes the session info to the Monkey Brain helper
# and prints the short summary line it sends back.
out=$(curl -s -m 1 -X POST -H 'Content-Type: application/json' --data-binary @- http://localhost:8787/statusline 2>/dev/null)
if [ -n "$out" ]; then printf '%s' "$out"; else printf 'Claude (Monkey Brain helper is off)'; fi
