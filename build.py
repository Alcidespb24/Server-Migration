"""Build script for server-migration.exe"""
import PyInstaller.__main__
import shutil
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"


def build():
    PyInstaller.__main__.run([
        str(ROOT / "server_migration" / "__main__.py"),
        "--onefile",
        "--name", "server-migration",
        "--uac-admin",
        "--console",
        "--clean",
        "--distpath", str(DIST),
        "--workpath", str(BUILD),
        "--specpath", str(BUILD),
    ])

    exe = DIST / "server-migration.exe"
    if exe.exists():
        size_mb = exe.stat().st_size / (1024 * 1024)
        print(f"\nBuild complete: {exe} ({size_mb:.1f} MB)")
    else:
        print("\nBuild failed — no .exe produced.")


if __name__ == "__main__":
    build()
