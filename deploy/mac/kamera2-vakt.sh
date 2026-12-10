#!/bin/bash
# Vakten för kamera 2 på Marcus MacBook (2026-12-10).
#
# Fliken med kamera 2 i Chrome kraschar ibland efter några timmar och blir grå. Då körs ingen kod i fliken, så
# sidans egen vakthund kan inte ladda om den. Det här skriptet körs utanför webbläsaren av macOS (launchd) varje
# minut. Det frågar lennart.cam om kamera 2:s bitar kommer fram (/api/cam2/alive). Har de inte kommit fram på
# 4 minuter laddar det om fliken med lennart.cam/kamera2 i Chrome. Fliken startar då sändningen av sig själv.
#
# Det gör ingenting om servern inte svarar (nätet borta), om Chrome inte är igång eller om ingen sådan flik finns.
# Efter en omladdning väntar det minst 10 minuter innan nästa. Det skickar inget till servern och har inga lösenord.
# Loggen hamnar i ~/Library/Logs/lennart-kamera2-vakt.log.
#
# Finns filen ~/.lennart/testa laddas fliken om direkt, en gång (för att macOS ska fråga om lov att styra Chrome).

DIR="$HOME/.lennart"
LOG="$HOME/Library/Logs/lennart-kamera2-vakt.log"
QUIET_S=240        # fliken laddar om sig själv efter 3 min om den lever, så vänta lite längre än så
PAUSE_S=600        # minst så här länge mellan två omladdningar
mkdir -p "$DIR"
now=$(date +%s)
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }

reload_tabs() {
  osascript <<'APPLESCRIPT'
tell application "Google Chrome"
  set n to 0
  repeat with w in windows
    repeat with t in tabs of w
      if URL of t contains "lennart.cam/kamera2" then
        tell t to reload
        set n to n + 1
      end if
    end repeat
  end repeat
  return n
end tell
APPLESCRIPT
}

if [ -f "$DIR/testa" ]; then
  rm -f "$DIR/testa"
  if pgrep -xq "Google Chrome"; then
    n=$(reload_tabs 2>&1)
    log "Test: laddade om flikar med kamera 2: $n"
  else
    log "Test: Chrome är inte igång"
  fi
  exit 0
fi

answer=$(curl -fsS --max-time 15 "https://lennart.cam/api/cam2/alive" 2>/dev/null) || exit 0   # servern eller nätet borta
if [[ "$answer" == *'"connected": true'* ]]; then
  rm -f "$DIR/tyst-sedan"
  exit 0
fi
if [ ! -f "$DIR/tyst-sedan" ]; then
  echo "$now" > "$DIR/tyst-sedan"
  exit 0
fi
quiet=$(( now - $(cat "$DIR/tyst-sedan") ))
[ "$quiet" -lt "$QUIET_S" ] && exit 0
last=$(cat "$DIR/senast-omladdad" 2>/dev/null || echo 0)
[ $(( now - last )) -lt "$PAUSE_S" ] && exit 0
if ! pgrep -xq "Google Chrome"; then
  log "Kamera 2 har varit tyst i $quiet s, men Chrome är inte igång. Gör inget."
  echo "$now" > "$DIR/senast-omladdad"
  exit 0
fi
n=$(reload_tabs 2>&1)
echo "$now" > "$DIR/senast-omladdad"
log "Kamera 2 har varit tyst i $quiet s. Laddade om flikar med kamera 2: $n"
