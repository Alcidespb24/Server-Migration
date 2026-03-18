# Server Migration Tool

A Windows utility that exports installed programs from one server and reinstalls them on another, eliminating manual reinstallation during server migrations. Produces a single `.zip` bundle containing the program list and any offline installers found on the source machine.

## How It Works

The tool runs in two phases:

1. **Export** (on the old server) — Scans installed programs using winget and the Windows registry, lets you select which ones to migrate via a GUI or command line, collects offline installers for non-winget programs, and packages everything into a single `migration-bundle.zip`.
2. **Install** (on the new server) — Extracts the bundle, automatically installs programs via winget, runs bundled installers for non-winget programs, and reports anything that still needs manual installation.

## Setup

### Option A: Run from source (requires Python 3.12+)

```bash
uv sync
uv run python -m server_migration export
uv run python -m server_migration install
```

### Option B: Build a standalone .exe (no Python needed on target servers)

```bash
uv sync
uv run python build.py
```

This produces `dist/server-migration.exe` (~11 MB), a single portable file that bundles Python and all dependencies. No installation required on the target servers.

## Usage

### Step 1: Export programs from the old server

Copy `server-migration.exe` to the old server and run:

```
server-migration.exe export
```

A GUI window opens listing all installed programs. Each program is tagged as `[winget]` (auto-installable) or `[registry]` (may need an offline installer). Use the search bar to filter, check/uncheck programs, then click **Export Selected**.

The tool creates `migration-bundle.zip` in the same directory, containing:
- `installed_programs.json` — the selected program list with metadata
- `installers/` — any offline installer files (`.exe`, `.msi`) found on the source machine for non-winget programs

For headless/remote environments (no GUI):

```
server-migration.exe export --no-gui
```

This shows a numbered list in the terminal. Enter your selection as numbers and ranges (e.g. `1-5,8,12`) or type `all`.

### Step 2: Install programs on the new server

Copy `server-migration.exe` and `migration-bundle.zip` to the new server and run:

```
server-migration.exe install
```

The tool will, for each program:
1. Try to install via winget (if a package ID is available)
2. Search winget by name (for registry-only programs that may exist under a different name)
3. Run the bundled offline installer (if one was collected during export)
4. Report manual install required (with download URLs and publisher info when available)

A summary is printed at the end showing what succeeded and what still needs manual action.

### Command reference

```
server-migration.exe export [-o OUTPUT_FILE] [--no-gui]
server-migration.exe install [-i INPUT_FILE] [--dry-run] [--open-urls]
```

| Flag | Description |
|------|-------------|
| `-o`, `--output` | Output bundle path (default: `migration-bundle.zip`) |
| `--no-gui` | Use CLI selection instead of the GUI |
| `-i`, `--input` | Input bundle or JSON path (default: `migration-bundle.zip`) |
| `--dry-run` | Preview what would be installed without actually installing |
| `--open-urls` | Open download pages in the browser for programs that need manual install |

## Notes

- The `.exe` will prompt for administrator privileges (needed for installing software via winget).
- The install command also accepts plain `.json` files for backwards compatibility.
- An install log is saved to `migration_install.log` for troubleshooting.
- To rebuild after code changes: `uv run python build.py`
