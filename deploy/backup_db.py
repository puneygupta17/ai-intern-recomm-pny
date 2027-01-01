#!/usr/bin/env python3
"""Daily backup of the live database to the PUNEY_1 drive. Standard library only (runs with macOS's own Python 3.9).

    python3 deploy/backup_db.py install      # every day at 13:00, and when the drive is plugged in
    python3 deploy/backup_db.py run          # one backup now
    python3 deploy/backup_db.py status       # exit code 1 if the newest backup is older than 2 days
    python3 deploy/backup_db.py key          # show the encryption key: keep a copy in a password manager
    python3 deploy/backup_db.py decrypt FILE # write a readable copy into the current user's settings folder
    python3 deploy/backup_db.py uninstall    # stop the daily run; the backups and the key stay

Backups are in /Volumes/PUNEY_1/InternBackups and are deleted after 14 days: they hold personal data, and an
account deleted on the site must disappear from the backups too. They never go to GitHub: the repository is public.

The drive can be read by anyone who holds it, so every backup on it is encrypted (AES-256). The key stays on the
Mac. Without the key nobody can read a backup, and that includes you.

Each dump is made in a private folder on the Mac and read completely, then encrypted onto the drive, decrypted again
and compared. Old backups are deleted only after a new one succeeded. A failure shows a macOS notification.
Restoring: docs/deploy_render.md.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import plistlib
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

DRIVE = Path("/Volumes/PUNEY_1")
BACKUPS = DRIVE / "InternBackups"
SETTINGS = Path.home() / "Library" / "Application Support" / "InternBackups"  # key, connection string, log
LABEL = "com.internandintern.backup"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
KEEP_DAYS, STALE_DAYS, HOUR = 14, 2, 13
NAME = re.compile(r"intern_rec_(\d{8}_\d{6})\.dump\.enc")
MUST_CONTAIN = ("users", "student_profiles", "resume_files", "internships", "applications", "alembic_version")


class BackupError(Exception):
    pass


def tool(name: str) -> str:
    """The newest installed version: pg_dump must be at least as new as the server."""
    found = []
    for prefix in ("/opt/homebrew/opt", "/usr/local/opt"):
        for path in Path(prefix).glob(f"postgresql@*/bin/{name}"):
            found.append((int(path.parts[-3].split("@")[1]), str(path)))
    if found:
        return max(found)[1]
    path = shutil.which(name)
    if not path:
        raise BackupError(f"{name} is not installed (brew install postgresql@18)")
    return path


def address_of(host: str) -> str | None:
    """Asks Cloudflare's 1.1.1.1 over HTTPS: some home routers refuse to look up Neon's addresses."""
    url = "https://1.1.1.1/dns-query?" + urllib.parse.urlencode({"name": host, "type": "A"})
    request = urllib.request.Request(url, headers={"Accept": "application/dns-json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            answers = json.load(response).get("Answer", [])
    except (OSError, ValueError):
        return None  # the normal lookup is used
    return next((a["data"] for a in answers if a.get("type") == 1), None)


def connection(url: str) -> dict:
    """Environment variables for pg_dump, so the password never appears in the list of processes."""
    parts = urllib.parse.urlsplit(url.replace("postgresql+psycopg://", "postgresql://", 1))
    if not parts.hostname:
        raise BackupError("the connection string is not valid")
    query = dict(urllib.parse.parse_qsl(parts.query))
    values = {"PGHOST": parts.hostname, "PGPORT": str(parts.port or 5432),
              "PGUSER": urllib.parse.unquote(parts.username or ""),
              "PGPASSWORD": urllib.parse.unquote(parts.password or ""), "PGDATABASE": parts.path.lstrip("/"),
              "PGSSLMODE": query.get("sslmode", "prefer"), "PGCONNECT_TIMEOUT": "30"}
    if parts.hostname.endswith(".neon.tech"):
        address = address_of(parts.hostname)
        if address:
            values["PGHOSTADDR"] = address
    return {**os.environ, **values}


def call(command: list, **kwargs) -> str:
    result = subprocess.run([str(c) for c in command], capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        raise BackupError(f"{Path(command[0]).name}: {lines[0] if lines else 'failed'}")
    return result.stdout


def crypt(source: Path, target: Path, key: str, decrypt: bool = False) -> None:
    """macOS's own openssl, so a backup can be opened without this script. The key is not in the process list."""
    call(["/usr/bin/openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-md", "sha256", "-salt",
          *(["-d"] if decrypt else []), "-in", source, "-out", target, "-pass", "env:BACKUP_KEY"],
         env={**os.environ, "BACKUP_KEY": key})


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def drive_connected() -> bool:
    return os.path.ismount(DRIVE)


def backups(folder: Path) -> list:
    """(time, file), newest first. Only files named by this script are ever listed, and so ever deleted."""
    found = []
    for path in folder.glob("intern_rec_*.dump.enc"):
        match = NAME.fullmatch(path.name)
        if match:
            found.append((datetime.strptime(match.group(1), "%Y%m%d_%H%M%S"), path))
    return sorted(found, reverse=True)


def check(dump: Path) -> None:
    """Every important table must be in the file, and the whole file must be readable."""
    listing = call([tool("pg_restore"), "--list", dump])
    missing = [t for t in MUST_CONTAIN if not re.search(rf" TABLE DATA public {t} ", listing)]
    if missing:
        raise BackupError("the backup has no data section for: " + ", ".join(missing))
    call([tool("pg_restore"), "--file", os.devnull, dump])


def back_up(url: str, folder: Path, key: str, now: datetime) -> Path:
    final = folder / f"intern_rec_{now:%Y%m%d_%H%M%S}.dump.enc"
    partial = folder / (final.name + ".partial")
    with tempfile.TemporaryDirectory() as private:  # readable by this user only, and removed in every case
        dump, again = Path(private) / "db.dump", Path(private) / "again.dump"
        try:
            call([tool("pg_dump"), "--format=custom", "--no-owner", "--no-privileges", "--file", dump],
                 env=connection(url), timeout=1800)
            check(dump)
            folder.mkdir(parents=True, exist_ok=True)
            crypt(dump, partial, key)
            crypt(partial, again, key, decrypt=True)
            if sha256(dump) != sha256(again):
                raise BackupError("the copy on the drive differs from the original")
            partial.rename(final)
        except subprocess.TimeoutExpired:
            raise BackupError("pg_dump took more than 30 minutes") from None
        except OSError as error:  # full, unplugged, or macOS refused access
            raise BackupError(f"cannot write to {folder}: {error.strerror}") from None
        finally:
            if partial.exists():
                partial.unlink()
    for made, path in backups(folder):
        if made < now - timedelta(days=KEEP_DAYS):
            path.unlink()
    return final


def save_private(name: str, text: str) -> None:
    SETTINGS.mkdir(parents=True, exist_ok=True)
    SETTINGS.chmod(0o700)
    path = SETTINGS / name
    path.touch(mode=0o600)
    path.chmod(0o600)
    path.write_text(text)


def saved_key() -> str:
    """Made once. Losing it makes every backup unreadable, so nothing here ever replaces or deletes it."""
    path = SETTINGS / "key"
    if not path.exists():
        if backups(BACKUPS):
            raise BackupError(f"the drive has backups but {path} is missing: put the saved key into that file")
        save_private("key", secrets.token_urlsafe(32))
        print("A new encryption key was made. Save a copy: python3 deploy/backup_db.py key")
    return path.read_text().strip()


def saved_url() -> str:
    """DATABASE_URL from the environment, the installed copy, or the repository's .env.neon."""
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    installed = SETTINGS / "connection"
    if installed.exists():
        return installed.read_text().strip()
    env_file = Path(__file__).resolve().parents[1] / ".env.neon"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("DATABASE_URL_UNPOOLED="):
                return line.split("=", 1)[1].strip().strip("\"'")
    raise BackupError("no connection string: set DATABASE_URL, or add DATABASE_URL_UNPOOLED to .env.neon")


def notify(message: str) -> None:
    if sys.platform == "darwin":
        script = f"display notification {json.dumps(message)} with title \"Database backup failed\""
        subprocess.run(["osascript", "-e", script], capture_output=True)


def run() -> None:
    if not drive_connected():
        raise BackupError(f"{DRIVE.name} is not plugged in")
    print("Saved", back_up(saved_url(), BACKUPS, saved_key(), datetime.now()))
    save_private("last_success", datetime.now().isoformat(timespec="seconds"))


def run_scheduled() -> None:
    """At most one backup a day. An unplugged drive is reported only once the last backup is too old."""
    marker = SETTINGS / "last_success"
    last = datetime.fromisoformat(marker.read_text().strip()) if marker.exists() else None
    if last and last.date() == datetime.now().date():
        return
    if not drive_connected() and last and datetime.now() - last < timedelta(days=STALE_DAYS):
        return
    run()


def build_app(app: Path, script: Path, log: Path) -> None:
    """A small app around `python3 backup_db.py scheduled`. macOS refuses a removable drive to a plain background
    script, but asks the user once when an app wants it."""
    command = f"/usr/bin/python3 {shlex.quote(str(script))} scheduled >> {shlex.quote(str(log))} 2>&1 || true"
    if app.exists():
        shutil.rmtree(app)
    call(["osacompile", "-o", app, "-e", f"do shell script {json.dumps(command)}"])
    info = app / "Contents" / "Info.plist"
    values = plistlib.loads(info.read_bytes())
    values.update({"CFBundleIdentifier": LABEL, "LSUIElement": True,  # no Dock icon
                   "NSRemovableVolumesUsageDescription": f"Saves the daily database backup on {DRIVE.name}."})
    info.write_bytes(plistlib.dumps(values))
    call(["codesign", "--force", "--sign", "-", app])  # the change above broke the signature


def install() -> None:
    """The scheduled run uses copies in the home folder, so it can also report that the drive is missing."""
    url = saved_url()
    tool("pg_dump")
    save_private("connection", url)
    if drive_connected():
        saved_key()
    script = SETTINGS / "backup_db.py"
    if Path(__file__).resolve() != script.resolve():
        shutil.copyfile(__file__, script)
    app = SETTINGS / "Intern Backup.app"
    build_app(app, script, SETTINGS / "backup.log")
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    PLIST.write_bytes(plistlib.dumps({
        "Label": LABEL, "ProgramArguments": ["/usr/bin/open", "-g", str(app)],
        "StartCalendarInterval": {"Hour": HOUR, "Minute": 0},  # if the Mac sleeps then, it runs on waking
        "StartOnMount": True}))  # also when a drive is plugged in
    target = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{target}/{LABEL}"], capture_output=True)
    call(["launchctl", "bootstrap", target, PLIST])
    print(f"Installed: every day at {HOUR}:00, or when {DRIVE.name} is plugged in, into {BACKUPS}")
    call(["launchctl", "kickstart", f"{target}/{LABEL}"])  # now, while somebody is here to answer macOS
    print("The first backup is starting. If macOS asks about files on a removable volume, click Allow. Then run: status")


def uninstall() -> None:
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"], capture_output=True)
    for path in (PLIST, SETTINGS / "connection"):
        if path.exists():
            path.unlink()
    print(f"Stopped. The backups are still in {BACKUPS}, and the key in {SETTINGS}")


def status() -> int:
    if not drive_connected():
        print(f"{DRIVE.name} is not plugged in")
        return 1
    found = backups(BACKUPS)
    if not found:
        print(f"No backup in {BACKUPS}")
        return 1
    made, path = found[0]
    print(f"{len(found)} backup(s); newest: {path} ({path.stat().st_size / 1e6:.1f} MB)")
    if datetime.now() - made > timedelta(days=STALE_DAYS):
        print(f"The newest backup is older than {STALE_DAYS} days")
        return 1
    return 0


def decrypt(source: Path) -> Path:
    """On another Mac there is no saved key, so it is asked for."""
    saved = SETTINGS / "key"
    key = saved.read_text().strip() if saved.exists() else getpass.getpass("Encryption key: ")
    save_private("restore.dump", "")  # private before the data arrives
    target = SETTINGS / "restore.dump"
    crypt(source, target, key, decrypt=True)
    check(target)
    print(f"Readable copy (delete it after restoring): {target}")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("action", choices=["run", "scheduled", "install", "status", "key", "decrypt", "uninstall"])
    parser.add_argument("file", nargs="?", type=Path, help="for decrypt")
    args = parser.parse_args()
    action = args.action
    try:
        if action == "status":
            return status()
        if action == "key":
            print(saved_key())
        elif action == "decrypt":
            if args.file is None:
                parser.error("decrypt needs a file")
            decrypt(args.file)
        else:
            {"run": run, "scheduled": run_scheduled, "install": install, "uninstall": uninstall}[action]()
    except BackupError as error:
        print(f"{datetime.now():%Y-%m-%d %H:%M} error: {error}", file=sys.stderr)
        if action == "scheduled":
            notify(str(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
