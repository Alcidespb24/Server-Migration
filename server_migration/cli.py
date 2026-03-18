import sys
import argparse

from server_migration.constants import BUNDLE_FILE, EXPORT_FILE
from server_migration.exporter import export_programs
from server_migration.installer import install_programs


def main():
    parser = argparse.ArgumentParser(
        description="Server Migration Tool - Export and install programs across Windows servers"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Export subcommand
    export_parser = subparsers.add_parser("export", help="Scan and export installed programs to JSON")
    export_parser.add_argument("-o", "--output", default=BUNDLE_FILE,
                               help=f"Output bundle zip file (default: {BUNDLE_FILE})")
    export_parser.add_argument("--no-gui", action="store_true",
                               help="Use CLI selection instead of GUI")

    # Install subcommand
    install_parser = subparsers.add_parser("install", help="Install programs from exported JSON")
    install_parser.add_argument("-i", "--input", default=BUNDLE_FILE,
                                help=f"Input bundle zip file or JSON (default: {BUNDLE_FILE})")
    install_parser.add_argument("--dry-run", action="store_true",
                                help="Show what would be installed without installing")
    install_parser.add_argument("--open-urls", action="store_true",
                                help="Open download URLs in browser for manual installs")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    if args.command == "export":
        export_programs(args.output, use_gui=not args.no_gui)

    elif args.command == "install":
        install_programs(args.input, dry_run=args.dry_run, open_urls=args.open_urls)
