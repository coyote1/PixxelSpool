"""install.sh says why a step failed, also without the wizard (the place for the reason stayed empty), knows when another
service has the port, does not blame an old line of the log and takes no port that cannot be one."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
if os.name == "nt" or not shutil.which("bash"):
    done()
    raise SystemExit

BOX = Path(tempfile.mkdtemp(prefix="pxs-installer-"))
APP, BIN, HOME = BOX / "app", BOX / "bin", BOX / "home"
for d in (APP / "filament_tool", APP / "data" / "logs", BIN, HOME):
    d.mkdir(parents=True)
shutil.copy(ROOT / "install.sh", APP)
shutil.copy(ROOT / "VERSION", APP)
(APP / "filament_tool" / "main.py").write_text("")
(APP / "filament_tool" / "host.py").write_text("SETUP_LEVEL = 1\n")
(APP / "requirements.txt").write_text("")
(APP / "data" / "logs" / "pixxelspool.log").write_text("2020-01-01 10:00:00,1 ERROR bambu: old trouble\n")


def stub(name, text="exit 0"):
    f = BIN / name
    f.write_text("#!/bin/sh\n" + text + "\n")
    f.chmod(0o755)


# nothing of this reaches the system: every command that changes something is a stub
stub("sudo", 'case "$*" in *apt-get*) [ "$APT" = off ] && { echo "E: Unable to fetch some archives"; exit 100; };; tee*) cat >/dev/null;; esac; exit 0')
for n in ("apt-get", "systemctl", "loginctl", "getent", "busctl", "curl", "tailscale", "sleep"):
    stub(n)
stub("id", 'case "$1" in -u) echo 1000;; *) echo pi;; esac')
stub("hostname", "echo pi")
stub("ss", '[ -n "$BUSY" ] && [ "$2" = "sport = :$BUSY" ] && echo LISTEN; exit 0')
stub("python3", 'case "$1 $2" in "-m venv") for d; do :; done; mkdir -p "$d/bin"; printf "#!/bin/sh\\n" >"$d/bin/python"; cp "$d/bin/python" "$d/bin/pip"; chmod +x "$d/bin/"*;; '
     '"-c import urllib"*) exit 1;; esac; exit 0')


def run(*args, **env):
    r = subprocess.run(["bash", str(APP / "install.sh"), "--yes", "--lang", "en", *args], capture_output=True, text=True, timeout=60,
                       stdin=subprocess.DEVNULL, env={"PATH": f"{BIN}:/usr/bin:/bin", "HOME": str(HOME), **env})
    return r.returncode, r.stderr if "This step failed" in r.stderr else r.stdout + r.stderr


rc, out = run("--port", "8781", APT="off")
ok("no internet: the reason stands in the message", rc == 1 and "This step failed: Installing packages" in out and "Unable to fetch some archives" in out, out)
rc, out = run("--port", "8781", BUSY="8781")
ok("port in use: said so, with another port", rc == 1 and "Port 8781 is already in use" in out and "--port 8000" in out, out)
ok("an old line of the log is not the reason", "old trouble" not in out, out)
rc, out = run("--port", "8000", BUSY="8000")
ok("8000 itself in use: another one is named", "--port 8080" in out, out)
rc, out = run("--port", "8781")
ok("not the port: where to look", rc == 1 and "systemctl --user status pixxelspool" in out and "old trouble" not in out, out)
for bad in ("abc", "22", "70000", "123456"):
    rc, out = run("--port", bad)
    ok(f"--port {bad} is refused before anything is changed", rc == 1 and "80-65535" in out and "Installing" not in out, out)
r = subprocess.run(["bash", str(APP / "install.sh"), "--help"], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": str(HOME)})
ok("--help shows the options, no code", "--yes" in r.stdout and "set -euo" not in r.stdout, r.stdout)
shutil.rmtree(BOX, ignore_errors=True)
done()
