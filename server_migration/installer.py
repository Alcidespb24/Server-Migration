import json
import os
import re
import shutil
import subprocess
import tempfile
import webbrowser
import logging
import zipfile
from pathlib import Path

from server_migration.constants import INSTALL_LOG_FILE, INSTALLERS_DIR, EXPORT_FILE
from server_migration.utils import run_cmd, is_admin, winget_available, add_file_logging

log = logging.getLogger("server_migration")


def _run_installer(installer_path: Path) -> tuple[bool, str]:
    """Run a local installer file (.exe or .msi)."""
    ext = installer_path.suffix.lower()
    try:
        if ext == ".msi":
            args = ["msiexec", "/i", str(installer_path), "/passive", "/norestart"]
        else:
            # Try silent install flags common across most installers
            args = [str(installer_path), "/S", "/SILENT", "/VERYSILENT"]

        log.info(f"Running installer: {' '.join(args)}")
        result = run_cmd(args, timeout=600)
        if result.returncode == 0:
            return True, f"Installed from local installer: {installer_path.name}"
        else:
            return False, f"Installer exited with code {result.returncode}: {result.stderr.strip()}"
    except subprocess.TimeoutExpired:
        return False, f"Installer timed out: {installer_path.name}"
    except OSError as e:
        return False, f"Failed to run installer: {e}"


def install_single_program(program: dict, installers_dir: Path | None = None) -> tuple[bool, str]:
    name = program["name"]
    pkg_id = program.get("package_id", "")
    source = program.get("source", "registry")
    reg_info = program.get("registry_info") or {}
    installer_file = program.get("installer_file")

    # Try winget install if we have a package ID
    if pkg_id and winget_available():
        log.info(f"Installing via winget: {name} ({pkg_id})")
        try:
            result = run_cmd([
                "winget", "install",
                "--id", pkg_id,
                "--accept-package-agreements",
                "--accept-source-agreements"
            ], timeout=300)
            if result.returncode == 0:
                return True, "Installed via winget"
            else:
                log.warning(f"winget install failed for {pkg_id}: {result.stderr.strip()}")
        except subprocess.TimeoutExpired:
            log.warning(f"winget install timed out for {pkg_id}")

    # For registry-only programs, try searching winget by name
    if source == "registry" and winget_available():
        log.info(f"Searching winget for: {name}")
        try:
            result = run_cmd(["winget", "search", "--name", name], timeout=60)
            if result.returncode == 0 and name.lower() in result.stdout.lower():
                lines = result.stdout.splitlines()
                for line in lines:
                    if name.lower() in line.lower():
                        parts = re.split(r"\s{2,}", line.strip())
                        if len(parts) >= 2:
                            found_id = parts[1].strip()
                            log.info(f"Found in winget: {found_id}, attempting install...")
                            try:
                                install_result = run_cmd([
                                    "winget", "install",
                                    "--id", found_id,
                                    "--accept-package-agreements",
                                    "--accept-source-agreements"
                                ], timeout=300)
                                if install_result.returncode == 0:
                                    return True, f"Installed via winget (searched: {found_id})"
                            except subprocess.TimeoutExpired:
                                pass
                        break
        except subprocess.TimeoutExpired:
            pass

    # Try bundled installer from the installers/ folder
    if installer_file and installers_dir:
        installer_path = installers_dir / installer_file
        if installer_path.exists():
            log.info(f"Found bundled installer: {installer_file}")
            return _run_installer(installer_path)

    # Manual install fallback - gather info for the user
    hints = []
    url = reg_info.get("url_info_about", "")
    install_source = reg_info.get("install_source", "")

    if url:
        hints.append(f"Website: {url}")
    if install_source:
        if os.path.exists(install_source):
            hints.append(f"Installer found at: {install_source}")
        else:
            hints.append(f"Original install source (may not be accessible): {install_source}")
    if reg_info.get("publisher"):
        hints.append(f"Publisher: {reg_info['publisher']}")

    detail = "; ".join(hints) if hints else "No install info available"
    return False, f"Manual install required - {detail}"


def _load_from_zip(input_path: str) -> tuple[dict, Path | None, str | None]:
    """Extract a zip bundle and return (data, installers_dir, temp_dir_path)."""
    tmp_dir = tempfile.mkdtemp(prefix="migration_")
    with zipfile.ZipFile(input_path, "r") as zf:
        zf.extractall(tmp_dir)

    json_path = Path(tmp_dir) / EXPORT_FILE
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    installers_dir = Path(tmp_dir) / INSTALLERS_DIR
    if not installers_dir.is_dir():
        installers_dir = None

    return data, installers_dir, tmp_dir


def _load_from_json(input_path: str) -> tuple[dict, Path | None, None]:
    """Load a JSON file directly and return (data, installers_dir, None)."""
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    installers_dir = Path(input_path).resolve().parent / INSTALLERS_DIR
    if not installers_dir.is_dir():
        installers_dir = None

    return data, installers_dir, None


def install_programs(input_path: str, dry_run: bool = False, open_urls: bool = False):
    add_file_logging(INSTALL_LOG_FILE)

    if not os.path.exists(input_path):
        log.error(f"File not found: {input_path}")
        return

    # Load from zip bundle or plain JSON
    tmp_dir = None
    try:
        if Path(input_path).suffix.lower() == ".zip":
            log.info(f"Extracting bundle: {input_path}")
            data, installers_dir, tmp_dir = _load_from_zip(input_path)
        else:
            data, installers_dir, tmp_dir = _load_from_json(input_path)

        programs = data.get("programs", [])
        hostname = data.get("source_hostname", "unknown")
        export_date = data.get("export_date", "unknown")

        log.info(f"Loaded {len(programs)} programs exported from {hostname} on {export_date}")

        if installers_dir:
            installer_count = sum(1 for f in installers_dir.iterdir() if f.is_file())
            log.info(f"Found {installer_count} bundled installers in {installers_dir}")

        if not is_admin():
            log.warning("Not running as administrator. Some installs may fail.")

        if not winget_available():
            log.warning("winget is not available. All programs will require manual install.")

        succeeded = []
        manual = []

        for i, prog in enumerate(programs, 1):
            name = prog["name"]
            log.info(f"[{i}/{len(programs)}] Processing: {name}")

            if dry_run:
                source = prog.get("source", "registry")
                pkg_id = prog.get("package_id", "")
                installer_file = prog.get("installer_file")
                if source == "winget" and pkg_id:
                    log.info(f"  [DRY RUN] Would install via winget: {pkg_id}")
                elif installer_file and installers_dir and (installers_dir / installer_file).exists():
                    log.info(f"  [DRY RUN] Would run bundled installer: {installer_file}")
                else:
                    log.info(f"  [DRY RUN] Would attempt to find/install: {name}")
                continue

            success, message = install_single_program(prog, installers_dir)
            if success:
                succeeded.append((name, message))
                log.info(f"  OK: {message}")
            else:
                manual.append((name, message))
                log.warning(f"  MANUAL: {message}")

                if open_urls:
                    url = (prog.get("registry_info") or {}).get("url_info_about", "")
                    if url:
                        webbrowser.open(url)

        if dry_run:
            return

        # Print summary
        print("\n" + "=" * 70)
        print("INSTALLATION SUMMARY")
        print("=" * 70)

        if succeeded:
            print(f"\n  Successfully installed ({len(succeeded)}):")
            for name, msg in succeeded:
                print(f"    - {name}: {msg}")

        if manual:
            print(f"\n  Requires manual install ({len(manual)}):")
            for name, msg in manual:
                print(f"    - {name}: {msg}")

        print(f"\n  Total: {len(succeeded)} installed, {len(manual)} manual")
        print("=" * 70)

        log.info(f"Install complete: {len(succeeded)} succeeded, {len(manual)} manual")

    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)
