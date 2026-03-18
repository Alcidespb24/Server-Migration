import json
import os
import shutil
import socket
import logging
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from server_migration.constants import INSTALLERS_DIR, INSTALLER_EXTENSIONS, EXPORT_FILE
from server_migration.utils import winget_available
from server_migration.scanner import get_programs_from_winget, get_programs_from_registry
from server_migration.merger import merge_program_lists
from server_migration.selector import select_programs_gui, select_programs_cli

log = logging.getLogger("server_migration")


def _find_installers(path: str) -> list[Path]:
    """Find installer files (.exe, .msi, etc.) in a directory."""
    found = []
    try:
        directory = Path(path)
        if not directory.is_dir():
            return found
        for item in directory.iterdir():
            if item.is_file() and item.suffix.lower() in INSTALLER_EXTENSIONS:
                found.append(item)
    except (OSError, PermissionError):
        pass
    return found


def _best_installer(installers: list[Path], program_name: str) -> Path:
    """Pick the installer most likely to match the program.

    Prefers files whose name contains words from the program name.
    Falls back to the largest file.
    """
    name_words = set(program_name.lower().split())
    name_lower = program_name.lower().replace(" ", "")

    scored = []
    for inst in installers:
        fname = inst.stem.lower()
        word_hits = sum(1 for w in name_words if w in fname and len(w) > 2)
        substring_match = 1 if name_lower in fname.replace("-", "").replace("_", "") else 0
        scored.append((word_hits + substring_match, inst.stat().st_size, inst))

    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return scored[0][2]


def _collect_installers(programs: list[dict], temp_dir: Path) -> dict[str, str]:
    """Copy installer files for non-winget programs into the temp directory.

    Returns a mapping of program name -> installer filename.
    """
    installers_path = temp_dir / INSTALLERS_DIR
    collected = {}

    for prog in programs:
        if prog["source"] == "winget":
            continue

        reg_info = prog.get("registry_info") or {}
        install_source = reg_info.get("install_source", "")
        if not install_source:
            continue

        installers = _find_installers(install_source)
        if not installers:
            continue

        installer = _best_installer(installers, prog["name"])
        safe_name = "".join(c if c.isalnum() or c in " .-_()" else "_" for c in prog["name"])
        dest_name = f"{safe_name}{installer.suffix}"

        try:
            installers_path.mkdir(parents=True, exist_ok=True)
            dest = installers_path / dest_name
            shutil.copy2(installer, dest)
            collected[prog["name"]] = dest_name
            size_mb = dest.stat().st_size / (1024 * 1024)
            log.info(f"Copied installer for {prog['name']}: {dest_name} ({size_mb:.1f} MB)")
        except (OSError, PermissionError) as e:
            log.warning(f"Failed to copy installer for {prog['name']}: {e}")

    return collected


def export_programs(output_path: str, use_gui: bool = True):
    winget_programs = []
    if winget_available():
        winget_programs = get_programs_from_winget()
    else:
        log.warning("winget is not available. Scanning registry only.")

    registry_programs = get_programs_from_registry()
    all_programs = merge_program_lists(winget_programs, registry_programs)

    if not all_programs:
        log.error("No programs found.")
        return

    log.info(f"Found {len(all_programs)} total programs.")

    if use_gui:
        try:
            selected = select_programs_gui(all_programs)
        except Exception as e:
            log.warning(f"GUI failed ({e}), falling back to CLI selection.")
            selected = select_programs_cli(all_programs)
    else:
        selected = select_programs_cli(all_programs)

    if selected is None:
        log.info("Export cancelled.")
        return

    if not selected:
        log.warning("No programs selected.")
        return

    output_full_path = os.path.abspath(output_path)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # Collect installers for non-winget programs
        log.info("Searching for installers for non-winget programs...")
        installer_map = _collect_installers(selected, tmp_path)

        # Attach installer filenames to program entries
        for prog in selected:
            prog["installer_file"] = installer_map.get(prog["name"])

        export_data = {
            "export_date": datetime.now().isoformat(),
            "source_hostname": socket.gethostname(),
            "programs": selected
        }

        # Write JSON into the temp directory
        json_path = tmp_path / EXPORT_FILE
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        # Create the zip bundle
        with zipfile.ZipFile(output_full_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(json_path, EXPORT_FILE)
            installers_dir = tmp_path / INSTALLERS_DIR
            if installers_dir.is_dir():
                for installer_file in installers_dir.iterdir():
                    if installer_file.is_file():
                        zf.write(installer_file, f"{INSTALLERS_DIR}/{installer_file.name}")

    n_installers = len(installer_map)
    zip_size_mb = os.path.getsize(output_full_path) / (1024 * 1024)
    log.info(f"Exported {len(selected)} programs to {output_full_path} ({zip_size_mb:.1f} MB)")
    if n_installers:
        log.info(f"Bundle includes {n_installers} installers.")

    if use_gui:
        try:
            from tkinter import messagebox
            msg = (
                f"Exported {len(selected)} programs to:\n"
                f"{output_full_path}\n\n"
                f"Bundle size: {zip_size_mb:.1f} MB"
            )
            if n_installers:
                msg += f"\nIncludes {n_installers} installers."
            messagebox.showinfo("Export Complete", msg)
        except Exception:
            pass
