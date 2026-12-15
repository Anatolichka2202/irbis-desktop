# SPDX-License-Identifier: GPL-3.0-only
"""Install and roll back the IRBIS profile as the desktop user."""
import argparse
import contextlib
import datetime
import errno
import fcntl
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

from profile import profile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.0.0"
PACKAGES = (
    "lxde-core", "lxsession-logout", "python3", "python3-gi", "gir1.2-gtk-3.0",
    "gtk2-engines-murrine", "adwaita-icon-theme", "librsvg2-common", "dmz-cursor-theme",
    "fonts-liberation", "xcape", "xdg-user-dirs", "xdg-utils", "gvfs", "pavucontrol",
)


def present(path):
    return path.exists() or path.is_symlink()


def remove(path):
    if path.is_symlink():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def copy(source, target):
    if source.is_symlink():
        target.symlink_to(os.readlink(source))
        shutil.copystat(source, target, follow_symlinks=False)
    elif source.is_dir():
        shutil.copytree(source, target, symlinks=True)
    else:
        shutil.copy2(source, target)


def replace(target, source):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".irbis-write-", dir=target.parent) as workspace:
        staged = Path(workspace) / "entry"
        copy(source, staged)
        if (target.is_dir() and not target.is_symlink()) or (staged.is_dir() and present(target)):
            remove(target)
        staged.replace(target)


def render(content, target):
    if isinstance(content, dict):
        target.mkdir()
        for name, child in content.items():
            render(child, target / name)
    elif isinstance(content, Path):
        copy(content, target)
    else:
        target.write_text(content, encoding="utf-8")


def packages_missing():
    query = subprocess.run(
        ["dpkg-query", "-W", "-f=${Package} ${db:Status-Status}\n", *PACKAGES],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
    )
    installed = {line.split()[0] for line in query.stdout.splitlines() if line.endswith(" installed")}
    return [name for name in PACKAGES if name not in installed]


def running_desktop():
    output = subprocess.check_output(["ps", "-u", str(os.getuid()), "-o", "stat=,comm="], text=True)
    applications = {"lxsession", "openbox", "lxpanel", "pcmanfm", "xcape"}
    return sorted({line.split()[1] for line in output.splitlines()
                   if line.split()[1] in applications and not line.lstrip().startswith("Z")})


class Workspace:
    def __init__(self):
        self.home = Path.home().resolve()
        self.config = self.xdg("XDG_CONFIG_HOME", ".config")
        self.data = self.xdg("XDG_DATA_HOME", ".local/share")
        self.state = self.xdg("XDG_STATE_HOME", ".local/state") / "irbis-desktop"
        self.active = self.state / "active"

    def xdg(self, name, default):
        value = Path(os.environ.get(name) or default)
        result = value.resolve() if value.is_absolute() else (self.home / default).resolve()
        if not result.is_relative_to(self.home) or result == self.home:
            raise ValueError(f"{name} должен указывать на подкаталог домашней папки.")
        if any(char in str(result) for char in "\n\r"):
            raise ValueError(f"{name} содержит перенос строки.")
        return result

    def check_target(self, target):
        if (not target.is_absolute() or not target.is_relative_to(self.home)
                or not target.parent.resolve().is_relative_to(self.home)
                or target.parent.resolve() != target.parent
                or self.state.is_relative_to(target) or target.is_relative_to(self.state)):
            raise ValueError(f"Недопустимый путь конфигурации {target}")
        if present(target) and not (target.is_symlink() or target.is_dir() or target.is_file()):
            raise ValueError(f"Неподдерживаемый тип файла {target}")

    @contextlib.contextmanager
    def lock(self):
        if self.state.resolve() != self.state:
            raise ValueError(f"Путь состояния проходит через символическую ссылку: {self.state}")
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.state.stat().st_uid != os.getuid() or stat.S_IMODE(self.state.stat().st_mode) != 0o700:
            raise ValueError(f"Каталог резервных копий должен принадлежать пользователю и иметь mode 0700: {self.state}")
        flags = os.O_NOFOLLOW | os.O_CREAT | os.O_RDWR
        with os.fdopen(os.open(self.state / "lock", flags, 0o600), "r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def journal(self):
        return json.loads((self.active / "manifest.json").read_text(encoding="utf-8"))

    def archive(self):
        history = self.state / "history"
        if history.is_symlink():
            raise ValueError(f"Каталог истории является символической ссылкой: {history}")
        history.mkdir(exist_ok=True, mode=0o700)
        name = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        self.active.rename(history / name)
        print(f"Резервная копия сохранена в {history / name}")

    def restore(self):
        journal = self.journal()
        # Validate all paths and snapshots before mutating anything.
        paths = [(Path(item["path"]), item) for item in journal["entries"]]
        for target, item in paths:
            self.check_target(target)
            if item["exists"] and not present(self.active / "original" / item["id"]):
                raise ValueError(f"Отсутствует резервная копия {target}")
        (self.active / "complete").unlink(missing_ok=True)
        for target, item in reversed(paths):
            if item["exists"]:
                replace(target, self.active / "original" / item["id"])
            else:
                remove(target)
        for value in journal["parents"]:
            target = Path(value)
            self.check_target(target)
            try:
                target.rmdir()
            except OSError as error:
                if error.errno not in (errno.ENOENT, errno.ENOTEMPTY, errno.EEXIST):
                    raise
        self.archive()

    def install(self, large):
        if present(self.active):
            journal = self.journal()
            if not (self.active / "complete").exists():
                print("Восстанавливается незавершённая установка.")
                self.restore()
            elif journal["version"] == VERSION and journal["large"] == large:
                print("Эта версия и масштаб уже установлены. Исходная резервная копия сохранена.")
                return
            else:
                raise ValueError("Для смены версии или масштаба сначала запустите ./uninstall.sh.")
        payload = ROOT / "payload"
        entries = profile(payload, self.config, self.data, self.home, large)
        paths = list(entries)
        parents = set()
        for target in paths:
            self.check_target(target)
            if any(parent in entries for parent in target.parents):
                raise ValueError(f"Управляемые каталоги пересекаются: {target}")
            parent = target.parent
            while not present(parent):
                parents.add(parent)
                parent = parent.parent
            if not parent.is_dir():
                raise ValueError(f"Родительский путь не является каталогом: {parent}")

        staging = Path(tempfile.mkdtemp(prefix=".stage-", dir=self.state))
        try:
            original = staging / "original"
            generated = staging / "generated"
            original.mkdir()
            generated.mkdir()
            records = []
            for index, (target, content) in enumerate(entries.items()):
                identifier = str(index)
                exists = present(target)
                if exists:
                    copy(target, original / identifier)
                render(content, generated / identifier)
                records.append({"path": str(target), "id": identifier, "exists": exists})
            journal = {"version": VERSION, "large": large, "entries": records,
                       "parents": [str(path) for path in sorted(
                           parents, key=lambda path: (-len(path.parts), str(path)))]}
            (staging / "manifest.json").write_text(
                json.dumps(journal, ensure_ascii=False, indent=2), encoding="utf-8")
            staging.rename(self.active)
            try:
                for item in records:
                    replace(Path(item["path"]), self.active / "generated" / item["id"])
                (self.active / "complete").touch()
            except (OSError, ValueError, KeyboardInterrupt):
                self.restore()
                raise
            shutil.rmtree(self.active / "generated")
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        print(f"IRBIS Desktop {VERSION} установлен. Войдите в сеанс LXDE.")
        print(f"Исходная конфигурация: {self.active / 'original'}")

    def doctor(self):
        problems = packages_missing()
        print(f"Система: {platform.freedesktop_os_release().get('PRETTY_NAME')} / {platform.machine()}")
        print(f"Пользователь: {pwd.getpwuid(os.getuid()).pw_name}")
        print(f"Профиль: LXDE / X11. Текущий сеанс: {os.environ.get('XDG_SESSION_TYPE', 'вне графического входа')}")
        if problems:
            print("Отсутствуют пакеты: " + " ".join(problems))
        if not any(shutil.which(name) for name in ("lxlock", "light-locker-command", "xscreensaver-command")):
            print("Программа блокировки экрана отсутствует. Win+L требует блокировщика LXDE.")
        if not shutil.which("wpctl"):
            print("wpctl отсутствует. Клавиши громкости требуют WirePlumber.")
        if not any(shutil.which(name) for name in ("firefox-esr", "chromium", "x-www-browser")):
            print("Веб-браузер из PATH не найден. Для кнопки «Интернет» можно выбрать обработчик HTTPS.")
        if shutil.which("locale"):
            locales = subprocess.check_output(["locale", "-a"], text=True).casefold()
            if "ru_ru.utf8" not in locales:
                print("Локаль ru_RU.UTF-8 не сгенерирована.")
        if not present(self.active):
            print("Профиль IRBIS ещё не установлен.")
            return 1 if problems else 0
        journal = self.journal()
        if not (self.active / "complete").exists():
            print("Обнаружена незавершённая установка. Запустите uninstall.sh для восстановления.")
            return 1
        print(f"Установлена версия {journal['version']}. Копия: {self.active / 'original'}")
        for item in journal["entries"]:
            target = Path(item["path"])
            if not present(target):
                problems.append(str(target))
                print(f"Отсутствует установленный объект: {target}")
            if item["exists"] and not present(self.active / "original" / item["id"]):
                problems.append(item["id"])
                print(f"Отсутствует исходная копия объекта: {target}")
        panel = self.config / "lxpanel/LXDE/panels/panel"
        if panel.is_file():
            types = re.findall(r"^\s*type\s*=\s*(\w+)", panel.read_text(), re.MULTILINE)
            if types.count("tray") != 1 or "pager" in types or "deskno" in types:
                print("Конфигурация LXPanel должна содержать один tray и не содержать pager/deskno.")
                problems.append(str(panel))
        if os.environ.get("DISPLAY") and shutil.which("xprop"):
            subprocess.run(["xprop", "-root", "_NET_NUMBER_OF_DESKTOPS"], check=False)
        return 1 if problems else 0

    def cleanup(self, purge):
        for path in self.state.glob(".stage-*"):
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
        history = self.state / "history"
        if purge and history.is_dir() and not history.is_symlink():
            shutil.rmtree(history)
            print("Архивные копии завершённых откатов удалены.")
        print("Временные файлы установщика очищены.")


def interrupt(_signal, _frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description="IRBIS Desktop для Debian 13 amd64 / LXDE")
    commands = parser.add_subparsers(dest="command", required=True)
    install = commands.add_parser("install")
    install.add_argument("--large", action="store_true", help="Увеличить шрифты, панель и указатель")
    install.add_argument("--packages", action="store_true", help="Напечатать список APT-зависимостей")
    commands.add_parser("uninstall")
    commands.add_parser("doctor")
    clean = commands.add_parser("cleanup")
    clean.add_argument("--purge-backups", action="store_true", help="Удалить архивы завершённых откатов")
    args = parser.parse_args()
    if getattr(args, "packages", False):
        print(" ".join(PACKAGES))
        return 0
    if os.getuid() == 0:
        raise ValueError("Запустите скрипт от имени пользователя рабочего стола, без sudo.")
    signal.signal(signal.SIGTERM, interrupt)
    workspace = Workspace()
    if args.command == "doctor":
        return workspace.doctor()
    if args.command == "install":
        release = platform.freedesktop_os_release()
        if release.get("ID") != "debian" or release.get("VERSION_CODENAME") != "trixie" or platform.machine() != "x86_64":
            raise ValueError("Поддерживается Debian 13 Trixie amd64.")
        missing = packages_missing()
        if missing:
            raise ValueError("Установите зависимости через APT: " + " ".join(missing))
    if args.command in ("install", "uninstall"):
        running = running_desktop()
        if running:
            raise ValueError("Выйдите из графического сеанса и выполните команду из TTY. "
                             "Активны процессы: " + ", ".join(running))
    with workspace.lock():
        if args.command == "install":
            workspace.install(args.large)
        elif args.command == "uninstall":
            if present(workspace.active):
                workspace.restore()
                print("Исходная конфигурация восстановлена. Войдите в сеанс LXDE.")
            else:
                print("Активной установки нет.")
        else:
            workspace.cleanup(args.purge_backups)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyboardInterrupt, subprocess.SubprocessError) as error:
        print(f"IRBIS Desktop: {error or 'операция прервана'}", file=sys.stderr)
        raise SystemExit(1)
