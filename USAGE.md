# Server Migration - Instructions

## Files to bring

Copy these to both servers (via USB, shared folder, etc.):
- `server-migration.exe`

## On the old server

1. Open Command Prompt as Administrator
2. Run:
   ```
   server-migration.exe export
   ```
3. The GUI opens — uncheck programs you don't need, click **Export Selected**
4. A `migration-bundle.zip` file is created next to the .exe

If the GUI doesn't work (slow RDP, headless server):
```
server-migration.exe export --no-gui
```
Type program numbers (e.g. `1-10,15,20-30`) or `all`, then press Enter.

## Transfer

Copy `migration-bundle.zip` from the old server to the new server. Place it in the same folder as `server-migration.exe`.

## On the new server

1. Open Command Prompt as Administrator
2. Preview what will be installed:
   ```
   server-migration.exe install --dry-run
   ```
3. Run the install:
   ```
   server-migration.exe install
   ```
4. Check the summary at the end:
   - **Successfully installed** — done
   - **Requires manual install** — install these yourself using the URLs/info provided
5. To open all download pages for manual installs at once:
   ```
   server-migration.exe install --open-urls
   ```

## Troubleshooting

- Check `migration_install.log` for errors
- Make sure you're running as Administrator
- If winget is not available on the server, all programs will be listed as manual install
