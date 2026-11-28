"""Läser av GitHub-runnerns status, så att den syns i adminvyn på lennart.cam.

Runnern är en systemtjänst (actions.runner.<ägare>-<repo>.<namn>.service) som
hämtar nya versioner från GitHub. Om den stannar kommer inga uppdateringar fram.
Statusen läses med systemctl, som fungerar utan sudo, och med runnerns egen
logg i _diag, som ägs av samma konto som stationens program.

Inget här ändrar något. Omstart vid fel sköts av systemd (se docs/SETUP-PI.md).
"""

import os
import subprocess
import threading
import time
from pathlib import Path

RUNNER_DIR = Path(os.environ.get("RUNNER_DIR", str(Path.home() / ".config/lennart/actions-runner")))
CACHE_S = 60   # systemctl och loggen läses högst en gång per minut

# Kända fel i runnerns logg, och vad de betyder. Texterna kommer från runnern [verifiera ordalydelsen].
KNOWN_ERRORS = (
    ("registration has been deleted", "Registreringen är borttagen hos GitHub. Registrera om runnern (docs/SETUP-PI.md, steg 5)."),
    ("re-configure the runner", "Runnern behöver registreras om (docs/SETUP-PI.md, steg 5)."),
)

_cache: dict = {"at": None, "value": None}
_lock = threading.Lock()   # heartbeat och extrarapporter efter servokommandon kan fråga samtidigt


def unit_name() -> str | None:
    """Tjänstens namn. svc.sh sparar det i filen .service i runnerns mapp."""
    try:
        name = (RUNNER_DIR / ".service").read_text().strip()
        if name:
            return name
    except OSError:
        pass
    units = sorted(Path("/etc/systemd/system").glob("actions.runner.*.service"))
    return units[0].name if units else None


def _show(unit: str) -> dict:
    out = subprocess.run(
        ["systemctl", "show", unit, "-p", "ActiveState", "-p", "SubState", "-p", "NRestarts",
         "-p", "ActiveEnterTimestamp", "-p", "Result"],
        capture_output=True, text=True, timeout=5,
    ).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def _log_problem() -> str | None:
    """Sök efter kända fel i slutet av runnerns senaste logg."""
    try:
        logs = sorted((RUNNER_DIR / "_diag").glob("Runner_*.log"))
        if not logs:
            return None
        with logs[-1].open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 64 * 1024))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    # Bara rader efter den senaste lyckade anslutningen räknas, så att ett gammalt fel inte hänger kvar.
    last_ok = tail.rfind("Listening for Jobs")
    tail = tail[last_ok:] if last_ok >= 0 else tail
    for needle, text in KNOWN_ERRORS:
        if needle in tail:
            return text
    return None


def status() -> tuple[str | None, str | None]:
    """(tillstånd, beskrivning), t.ex. ("active", "Igång sedan 28 nov 21:10. 0 omstarter.")."""
    with _lock:
        now = time.monotonic()
        if _cache["at"] is not None and now - _cache["at"] < CACHE_S and _cache["value"] is not None:
            return _cache["value"]
        try:
            _cache["value"] = _read()
        except Exception as e:   # statusen får aldrig stoppa rapporten till lennart.cam
            _cache["value"] = (None, f"Kunde inte läsa runnerns status: {type(e).__name__}: {e}"[:200])
        _cache["at"] = now
        return _cache["value"]


def _read() -> tuple[str | None, str | None]:
    unit = unit_name()
    if unit is None:
        return ("missing", "Hittar ingen runnertjänst på stationen.")
    try:
        props = _show(unit)
    except (OSError, subprocess.SubprocessError) as e:
        return (None, f"Kunde inte läsa runnerns status: {e}"[:200])
    state = props.get("ActiveState") or "unknown"
    parts = []
    if state == "active":
        since = props.get("ActiveEnterTimestamp", "")
        parts.append(f"Igång sedan {since}." if since else "Igång.")
    elif state == "activating":
        parts.append("Startar om.")
    elif state == "failed":
        parts.append(f"Har stannat ({props.get('Result', 'okänt fel')}).")
    else:
        parts.append(f"Inte igång ({state}).")
    restarts = props.get("NRestarts")
    if restarts and restarts.isdigit():
        parts.append(f"Automatiska omstarter: {restarts}.")
    problem = _log_problem()
    if problem:
        parts.append(problem)
        if state == "active":
            state = "problem"
    return (state, " ".join(parts)[:200])


if __name__ == "__main__":
    print(unit_name())
    print(status())
