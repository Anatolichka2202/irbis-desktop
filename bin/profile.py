# SPDX-License-Identifier: GPL-3.0-only
"""Generate the Debian LXDE profile while retaining unrelated user settings."""
import configparser
import io
from pathlib import Path
import shlex
import subprocess
import xml.etree.ElementTree as ET


def ini(target, fallback, changes):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    source = target if target.is_file() else fallback
    if source and source.is_file():
        parser.read(source, encoding="utf-8")
    for section, values in changes.items():
        if not parser.has_section(section):
            parser.add_section(section)
        for key, value in values.items():
            parser[section][key] = str(value)
    output = io.StringIO()
    parser.write(output, space_around_delimiters=False)
    return output.getvalue()


def openbox(target, tools, font):
    namespace = "http://openbox.org/3.4/rc"
    ET.register_namespace("", namespace)
    q = lambda key: f"{{{namespace}}}{key}"
    root = ET.parse(target if target.is_file() else "/etc/xdg/openbox/LXDE/rc.xml",
                    parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))).getroot()

    def section(node, key):
        return node.find(q(key)) if node.find(q(key)) is not None else ET.SubElement(node, q(key))

    def assign(node, key, value):
        section(node, key).text = value

    theme = section(root, "theme")
    assign(theme, "name", "IRBIS-Desktop")
    assign(theme, "titleLayout", "NLIMC")
    assign(theme, "animateIconify", "yes")
    for item in theme.findall(q("font")):
        assign(item, "name", "Liberation Sans")
        assign(item, "size", str(font))
    desktops = section(root, "desktops")
    assign(desktops, "number", "1")
    assign(desktops, "firstdesk", "1")
    names = section(desktops, "names")
    names.clear()
    assign(names, "name", "Рабочий стол")
    keyboard = section(root, "keyboard")
    executables = {
        "C-Escape": shlex.quote(str(tools / "start")),
        "W-s": shlex.quote(str(tools / "start")),
        "W-e": shlex.quote(str(tools / "launch")) + " files",
        "W-r": "lxpanelctl run",
        "W-l": shlex.quote(str(tools / "launch")) + " lock",
        "W-1": shlex.quote(str(tools / "launch")) + " browser",
        "W-2": shlex.quote(str(tools / "launch")) + " files",
        "W-3": shlex.quote(str(tools / "launch")) + " video",
        "XF86AudioMute": "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle",
        "XF86AudioLowerVolume": "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-",
        "XF86AudioRaiseVolume": "wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+",
    }
    simple = {"W-d": "ToggleShowDesktop", "W-Up": "Maximize", "W-Down": "Unmaximize",
              "W-Left": "MoveResizeTo", "W-Right": "MoveResizeTo"}
    keys = {key.casefold() for key in executables | simple}
    for binding in list(keyboard.findall(q("keybind"))):
        keep = [key for key in binding.get("key", "").split() if key.casefold() not in keys]
        if not keep:
            keyboard.remove(binding)
        else:
            binding.set("key", " ".join(keep))
    for key, command in executables.items():
        binding = ET.SubElement(keyboard, q("keybind"), key=key)
        action = ET.SubElement(binding, q("action"), name="Execute")
        assign(action, "command", command)
    for key, action_name in simple.items():
        binding = ET.SubElement(keyboard, q("keybind"), key=key)
        if action_name == "MoveResizeTo":
            ET.SubElement(binding, q("action"), name="Unmaximize")
        action = ET.SubElement(binding, q("action"), name=action_name)
        if action_name == "MoveResizeTo":
            for option, value in {"x": "0" if key == "W-Left" else "-0", "y": "0",
                                  "width": "50%", "height": "100%"}.items():
                assign(action, option, value)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def bookmarks(target, home):
    items = [("computer:///", "Этот компьютер"), ("file:///", "Локальный диск (C:)")]
    for key, label in (
        ("DESKTOP", "Рабочий стол"), ("DOWNLOAD", "Загрузки"), ("DOCUMENTS", "Документы"),
        ("PICTURES", "Изображения"), ("MUSIC", "Музыка"), ("VIDEOS", "Видео"),
    ):
        value = subprocess.check_output(["xdg-user-dir", key], text=True).rstrip("\n")
        path = Path(value)
        if path.is_absolute() and path != home and path.is_dir():
            items.append((path.as_uri(), label))
    lines = [f"{uri} {label}" for uri, label in items]
    known = {uri for uri, _ in items}
    if target.is_file():
        lines.extend(line for line in target.read_text(encoding="utf-8").splitlines()
                     if line.split(" ", 1)[0] not in known and line)
    return "\n".join(lines) + "\n"


def desktop_exec(path):
    # Desktop Entry Exec has quoting plus KeyFile escaping and expands percent codes.
    value = str(path).replace("%", "%%")
    for char in ('\\', '"', '`', '$'):
        value = value.replace(char, '\\' + char)
    return ('"' + value + '"').replace('\\', '\\\\')


def profile(payload, config, data, home, large):
    app = data / "irbis-desktop"
    theme = "IRBIS-Desktop"
    font, height, icon, dpi, cursor = (13, 54, 36, 108, 32) if large else (12, 48, 32, 96, 28)
    fontname = f"Liberation Sans {font}"
    wallpaper = app / "assets/irbis-ridge.jpg"
    entries = {
        app: {"tools": payload / "tools", "assets": payload / "assets"},
        home / ".themes" / theme: payload / "theme",
        data / "icons" / theme: payload / "icons",
        config / "lxpanel/LXDE/panels": {
            "panel": (payload / "profile/panel").read_text().replace(
                "@HEIGHT@", str(height)).replace("@ICON@", str(icon))
        },
        config / "openbox/lxde-rc.xml": openbox(
            config / "openbox/lxde-rc.xml", app / "tools", font),
    }

    def merge(name, changes, system=True):
        target = config / name
        entries[target] = ini(target, Path("/etc/xdg") / name if system else None, changes)

    launcher_cases = config / "lxpanel/launchtaskbar.cfg"
    if not (launcher_cases.exists() or launcher_cases.is_symlink()):
        entries[launcher_cases] = (
            "[special_cases]\nsynaptic=synaptic-pkexec\nsoffice.bin=libreoffice\n"
            "x-terminal-emulator=lxterminal\n"
        )
    panel_settings = config / "lxpanel/LXDE/config"
    if not (panel_settings.exists() or panel_settings.is_symlink()):
        fallback = Path("/etc/xdg/lxpanel/LXDE/config")
        if fallback.is_file():
            entries[panel_settings] = fallback
    merge("lxsession/LXDE/desktop.conf", {"GTK": {
        "sNet/ThemeName": theme, "sNet/IconThemeName": theme, "sGtk/FontName": fontname,
        "sGtk/CursorThemeName": "DMZ-White", "iGtk/CursorThemeSize": cursor,
        "iXft/DPI": dpi * 1024, "iGtk/ToolbarStyle": 3, "iGtk/ToolbarIconSize": 3,
    }})
    merge("gtk-3.0/settings.ini", {"Settings": {
        "gtk-theme-name": theme, "gtk-icon-theme-name": theme, "gtk-font-name": fontname,
        "gtk-cursor-theme-name": "DMZ-White", "gtk-cursor-theme-size": cursor,
        "gtk-enable-animations": "true", "gtk-decoration-layout": "menu:minimize,maximize,close",
    }}, system=False)
    merge("libfm/libfm.conf", {"config": {
        "single_click": 0, "use_trash": 1, "confirm_del": 1, "confirm_trash": 1,
        "cutdown_places": 0, "show_internal_volumes": 1,
    }, "ui": {
        "big_icon_size": 64 if large else 48, "small_icon_size": 24,
        "pane_icon_size": 24, "thumbnail_size": 96, "show_thumbnail": 1,
    }, "places": {
        "places_home": 0, "places_desktop": 0, "places_root": 0, "places_computer": 0,
        "places_trash": 1, "places_applications": 0, "places_network": 0,
        "places_unmounted": 1, "places_volmounts": 1,
    }})
    merge("pcmanfm/LXDE/pcmanfm.conf", {
        "volume": {"autorun": 0},
        "ui": {"win_width": 880, "win_height": 510, "splitter_pos": 225,
               "side_pane_mode": "places", "view_mode": "icon", "show_hidden": 0,
               "show_statusbar": 1, "pathbar_mode_buttons": 1},
    })
    for path in [config / "pcmanfm/LXDE/desktop-items-0.conf",
                 *sorted((config / "pcmanfm/LXDE").glob("desktop-items-*.conf"))]:
        entries[path] = ini(path, None, {"*": {
            "wallpaper_mode": "crop", "wallpaper_common": 1, "wallpaper": wallpaper,
            "desktop_bg": "#132338", "desktop_fg": "#ffffff", "desktop_shadow": "#162539",
            "desktop_font": f"Liberation Sans Bold {font}", "show_wm_menu": 0, "show_documents": 0,
            "show_trash": 1, "show_mounts": 1,
        }})
    entries[config / "gtk-3.0/bookmarks"] = bookmarks(config / "gtk-3.0/bookmarks", home)
    for target, name, icon_name in (
        ("start", "Пуск", "irbis-start"), ("browser", "Интернет", "irbis-browser"),
        ("files", "Проводник", "folder"), ("video", "Видео и фильмы", "irbis-video"),
        ("sound", "Громкость", "irbis-sound"),
    ):
        command = desktop_exec(app / "tools" / ("start" if target == "start" else "launch"))
        if target != "start":
            command += " " + target
        entries[data / f"applications/irbis-{target}.desktop"] = (
            f"[Desktop Entry]\nType=Application\nName={name}\nIcon={icon_name}\n"
            f"Exec={command}\nTerminal=false\nNoDisplay=true\n"
        )
    entries[config / "autostart/irbis-super.desktop"] = (
        "[Desktop Entry]\nType=Application\nName=IRBIS Super\nOnlyShowIn=LXDE;\n"
        'Exec=xcape -e "Super_L=Control_L|Escape;Super_R=Control_L|Escape"\n'
        "NoDisplay=true\nTerminal=false\n"
    )
    return entries
