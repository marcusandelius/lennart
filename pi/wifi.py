"""Wifi på stationen: visa nätet den är ansluten till, och hantera sparade nät från adminvyn.

Allt går via nmcli (NetworkManager), som Raspberry Pi OS Bookworm använder.
Att läsa fungerar för alla konton. Att lägga till och ta bort nät kräver en
polkit-regel som ger stationens konto rätt att ändra nätverksinställningarna
(docs/SETUP-PI.md, steg 7b, och pi/system/50-lennart-wifi.rules).

Lösenord:
- skickas bara från adminvyn till stationen, och skrivs aldrig ut i loggar;
- läses aldrig tillbaka från NetworkManager, och skickas aldrig till servern;
- syns som argument till nmcli en kort stund medan kommandot körs. Det kan
  bara andra konton på Pi:n se, och stationen har bara ett konto.

Säkerhetsspärrar: det nät stationen är ansluten till just nu kan inte tas bort,
och inte heller det sista sparade nätet. Ett nytt nät ansluts inte direkt, utan
används när det nuvarande inte nås (NetworkManager väljer själv bland sparade nät).
"""

import re
import subprocess
import threading
import time

NMCLI_TIMEOUT_S = 25
CURRENT_CACHE_S = 30
PRIVILEGE_HINT = "Stationen har inte behörighet att ändra wifi. Lägg in polkit-regeln (docs/SETUP-PI.md, steg 7b)."
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def split_terse(line: str) -> list[str]:
    """Dela en rad från nmcli -t. Kolon i värden skrivs som \\: och snedstreck som \\\\."""
    fields, cur, i = [], [], 0
    while i < len(line):
        c = line[i]
        if c == "\\" and i + 1 < len(line):
            cur.append(line[i + 1])
            i += 2
            continue
        if c == ":":
            fields.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    fields.append("".join(cur))
    return fields


def nmcli(*args: str, secret: str = "") -> tuple[bool, str]:
    """Kör nmcli. Svarar (lyckades, utskrift). Ett lösenord i felmeddelandet byts mot •••."""
    try:
        r = subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=NMCLI_TIMEOUT_S)
    except FileNotFoundError:
        return False, "nmcli finns inte på stationen (NetworkManager saknas)."
    except subprocess.TimeoutExpired:
        return False, "nmcli svarade inte i tid."
    out = (r.stdout if r.returncode == 0 else (r.stderr or r.stdout)).strip()
    if secret:
        out = out.replace(secret, "•••")
    if r.returncode != 0 and re.search(r"[Ii]nsufficient privileges|[Nn]ot authorized|permission denied", out):
        out = PRIVILEGE_HINT
    return r.returncode == 0, out


def current() -> dict | None:
    """Nätet stationen är ansluten till: {"ssid": ..., "signal": 0–100}, eller None."""
    ok, out = nmcli("-t", "-f", "ACTIVE,SSID,SIGNAL", "device", "wifi", "list", "--rescan", "no")
    if not ok:
        return None
    for line in out.splitlines():
        f = split_terse(line)
        if len(f) >= 3 and f[0] == "yes":
            return {"ssid": f[1], "signal": int(f[2]) if f[2].isdigit() else None}
    return None


def saved() -> list[dict]:
    ok, out = nmcli("-t", "-f", "NAME,UUID,TYPE,AUTOCONNECT,AUTOCONNECT-PRIORITY,ACTIVE", "connection", "show")
    if not ok:
        return []
    result = []
    for line in out.splitlines():
        f = split_terse(line)
        if len(f) < 6 or f[2] != "802-11-wireless":
            continue
        name, uuid = f[0], f[1]
        # Namnet är ofta samma som nätets namn (SSID), men inte alltid. Raspberry Pi Imager kallar
        # sitt nät "preconfigured". Därför läses SSID för sig.
        ok_ssid, ssid = nmcli("-t", "-g", "802-11-wireless.ssid", "connection", "show", "uuid", uuid)
        result.append({"uuid": uuid, "name": name, "ssid": "".join(split_terse(ssid)) if ok_ssid else "",
                       "autoconnect": f[3] == "yes", "priority": int(f[4]) if f[4].lstrip("-").isdigit() else 0,
                       "active": f[5] == "yes"})
    return result


def nearby() -> list[dict]:
    """Nät i närheten, starkast först. Försöker söka på nytt, annars används senaste sökningen."""
    args = ("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan")
    ok, out = nmcli(*args, "yes")
    if not ok:
        ok, out = nmcli(*args, "no")
    if not ok:
        return []
    best: dict[str, dict] = {}
    for line in out.splitlines():
        f = split_terse(line)
        if len(f) < 4 or not f[1]:
            continue
        signal = int(f[2]) if f[2].isdigit() else 0
        if f[1] not in best or signal > best[f[1]]["signal"]:
            best[f[1]] = {"ssid": f[1], "signal": signal, "security": f[3] or "öppet", "in_use": f[0] == "*"}
    return sorted(best.values(), key=lambda n: -n["signal"])[:20]


def valid_password(password: str) -> bool:
    if password == "":
        return True   # öppet nät
    if len(password) == 64:
        return all(c in "0123456789abcdefABCDEF" for c in password)
    return 8 <= len(password) <= 63 and all(32 <= ord(c) < 127 for c in password)


def add(ssid: str, password: str, hidden: bool) -> tuple[bool, str]:
    if not 1 <= len(ssid.encode()) <= 32 or any(ord(c) < 32 for c in ssid):
        return False, "Nätets namn ska vara 1–32 tecken."
    if not valid_password(password):
        return False, "Lösenordet ska vara 8–63 tecken (eller tomt för ett öppet nät)."
    existing = next((n for n in saved() if n["ssid"] == ssid), None)
    sec = ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password] if password else []
    if existing:
        # Nätet finns redan: byt bara lösenordet (och om det är dolt).
        args = ["connection", "modify", "uuid", existing["uuid"], "wifi.hidden", "yes" if hidden else "no"]
        if password:
            args += sec
        else:
            args += ["remove", "802-11-wireless-security"]
        ok, out = nmcli(*args, secret=password)
        return ok, f"Lösenordet för {ssid} är uppdaterat." if ok else out
    args = ["connection", "add", "type", "wifi", "ifname", "wlan0", "con-name", ssid, "ssid", ssid,
            "connection.autoconnect", "yes", "wifi.hidden", "yes" if hidden else "no", *sec]
    ok, out = nmcli(*args, secret=password)
    return ok, (f"{ssid} är sparat. Stationen byter dit om det nuvarande nätet inte nås." if ok else out)


def delete(uuid: str) -> tuple[bool, str]:
    if not UUID.match(uuid or ""):
        return False, "Ogiltigt nät."
    networks = saved()
    target = next((n for n in networks if n["uuid"] == uuid), None)
    if target is None:
        return False, "Nätet finns inte längre bland de sparade."
    if target["active"]:
        return False, f"Stationen är ansluten till {target['ssid'] or target['name']} just nu, så det kan inte tas bort härifrån."
    if len(networks) <= 1:
        return False, "Det sista sparade nätet kan inte tas bort."
    ok, out = nmcli("connection", "delete", "uuid", uuid)
    return ok, f"{target['ssid'] or target['name']} är borttaget." if ok else out


def masked(cmd: dict) -> dict:
    """Kommandot utan lösenord, för loggar."""
    return {k: ("•••" if k == "password" and v else v) for k, v in cmd.items()}


class WifiManager:
    def __init__(self, post) -> None:
        self.post = post                  # post(sökväg, data) -> bool, se Heartbeat.post
        self._lock = threading.Lock()     # ett wifikommando i taget
        self._current = {"at": -CURRENT_CACHE_S, "value": None}

    def summary(self) -> str | None:
        """Kort text till heartbeat, t.ex. "Hemmanätet · 72 %". Läses högst var 30:e sekund."""
        now = time.monotonic()
        if now - self._current["at"] >= CURRENT_CACHE_S:
            self._current = {"at": now, "value": current()}
        c = self._current["value"]
        if c is None:
            return "Inte ansluten till wifi"
        return f"{c['ssid']} · {c['signal']} %" if c["signal"] is not None else c["ssid"]

    def handle(self, cmd: dict) -> None:
        """Utför ett wifikommando i en egen tråd, så att livebild och skärm inte väntar på nmcli."""
        threading.Thread(target=self._handle, args=(cmd,), name="wifi", daemon=True).start()

    def _handle(self, cmd: dict) -> None:
        with self._lock:
            action = cmd.get("action")
            result = None
            if action == "wifi_add":
                ok, text = add(str(cmd.get("ssid", "")), str(cmd.get("password", "")), bool(cmd.get("hidden")))
                result = {"ok": ok, "text": text}
            elif action == "wifi_delete":
                ok, text = delete(str(cmd.get("uuid", "")))
                result = {"ok": ok, "text": text}
            if result:
                print(f"Wifi: {result['text']}", flush=True)
                result["id"] = cmd.get("id")
            self._current["at"] = -CURRENT_CACHE_S
            self.report(result)

    def report(self, result: dict | None = None) -> bool:
        data = {"current": current(), "saved": saved(), "nearby": nearby(), "result": result}
        return self.post("/api/device/wifi", data)
