import re
import logging
import winreg

from server_migration.utils import run_cmd

log = logging.getLogger("server_migration")


def get_programs_from_winget() -> list[dict]:
    log.info("Querying installed programs using winget...")
    try:
        result = run_cmd(
            ["winget", "list", "--accept-source-agreements"], timeout=120)
        if result.returncode != 0:
            log.warning(
                f"winget list command failed with code {result.returncode}: {result.stderr.strip()}")
            return []
    except FileNotFoundError:
        log.error("winget is not available on this system.")
        return []

    programs = []
    lines = result.stdout.splitlines()

    header_idx = None
    for i, line in enumerate(lines):
        if re.match(r"^-{3,}", line.replace(" ", "")):
            header_idx = i
            break

    if header_idx is None or header_idx == 0:
        return programs

    for line in lines[header_idx + 1:]:
        line = line.strip()
        if not line:
            continue
        parts = re.split(r"\s{2,}", line)
        if len(parts) >= 2:
            name = parts[0].strip()
            pkg_id = parts[1].strip() if len(parts) >= 2 else ""
            version = parts[2].strip() if len(parts) >= 3 else ""
            programs.append({
                "name": name,
                "package_id": pkg_id,
                "version": version,
                "source": "winget",
                "registry_info": None
            })
    log.info("Found %d packages using winget.", len(programs))
    return programs


def _read_reg_value(key, name: str) -> str:
    try:
        value, _ = winreg.QueryValueEx(key, name)
        return str(value).strip() if value else ""
    except OSError:
        return ""


def get_programs_from_registry() -> list[dict]:
    log.info("Querying installed programs from registry...")

    registry_paths = [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall")
    ]

    programs = []
    seen = set()

    for hive, path in registry_paths:
        try:
            key = winreg.OpenKey(hive, path)
        except OSError:
            continue

        try:
            i = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(key, i)
                    i += 1
                except OSError:
                    break

                try:
                    subkey = winreg.OpenKey(key, subkey_name)
                except OSError:
                    continue

                try:
                    name = _read_reg_value(subkey, "DisplayName")
                    if not name:
                        continue

                    name_lower = name.lower()
                    if name_lower in seen:
                        continue
                    seen.add(name_lower)

                    programs.append({
                        "name": name,
                        "package_id": "",
                        "version": _read_reg_value(subkey, "DisplayVersion"),
                        "source": "registry",
                        "registry_info": {
                            "publisher": _read_reg_value(subkey, "Publisher"),
                            "install_location": _read_reg_value(subkey, "InstallLocation"),
                            "install_source": _read_reg_value(subkey, "InstallSource"),
                            "url_info_about": _read_reg_value(subkey, "URLInfoAbout"),
                            "uninstall_string": _read_reg_value(subkey, "UninstallString"),
                        }
                    })
                finally:
                    winreg.CloseKey(subkey)
        finally:
            winreg.CloseKey(key)

    log.info("Found %d programs in registry.", len(programs))
    return programs
