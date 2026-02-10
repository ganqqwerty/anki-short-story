# Debugging Anki Add-ons

## Environment on this machine

| Item | Value |
|------|-------|
| Anki version | 25.09 (uv-based launcher) |
| Python | 3.13.5, managed by uv at `~/.local/share/uv/python/cpython-3.13.5-macos-aarch64-none/` |
| Add-ons directory | `~/Library/Application Support/Anki2/addons21/` |
| Debugging IDE | VS Code (has Python extension + debugpy installed) |
| IntelliJ | Does **not** have the Python plugin — cannot debug Python from it |
| debugpy location | `~/.vscode/extensions/ms-python.debugpy-2025.18.0-darwin-arm64/bundled/libs/` |

## How Anki loads add-ons

Each subdirectory in `addons21/` that contains an `__init__.py` is loaded as an add-on.
`__init__.py` executes at Anki startup. If it throws, Anki shows an error popup with the full traceback.

## Connecting the plugin — symlink approach

This is what's already done for the other add-ons in this project (see `addons21/11111111111` as an example).

```bash
ln -s /Users/iuriikatkov/IdeaProjects/anki-short-story/addon/anki_short_story \
      "/Users/iuriikatkov/Library/Application Support/Anki2/addons21/1000000001"
```

Use any numeric directory name that doesn't collide with existing ones. After creating the symlink, restart Anki. Changes to files in the source directory are picked up on the next Anki restart — no need to re-symlink.

## Debugging techniques (in order of complexity)

### 1. Anki's error popup — zero setup

If `__init__.py` crashes on load (syntax error, bad import, etc.), Anki shows a dialog with the full Python traceback. This is your first line of defense. Nothing to configure.

### 2. `showInfo()` — instant visual feedback

Best for quick value inspection during development. Shows a blocking modal popup.

```python
from aqt.utils import showInfo
showInfo(f"my_variable = {my_variable}")
```

No log files to hunt down — the value appears right in Anki's UI.

### 3. `print()` — terminal output

`print()` output is visible **only** if you launched Anki from a terminal, not by clicking the app icon. Launch Anki this way:

```bash
/Applications/Anki.app/Contents/MacOS/launcher
```

Leave that terminal window open. All `print()` / `sys.stdout` output from add-ons appears there. This is the same approach used in `IntelliFiller/__init__.py`.

### 4. VS Code + debugpy — full breakpoint debugging

Full IDE debugging: breakpoints, variable inspection, call stack, step-through.

#### One-time setup: VS Code launch configuration

Create or edit `<project>/.vscode/launch.json`:

```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Attach to Anki",
            "type": "python",
            "request": "attach",
            "connect": {
                "host": "localhost",
                "port": 5678
            }
        }
    ]
}
```

#### How it works

The add-on ships with an optional debug hook (see `addon/anki_short_story/__init__.py`).
When the environment variable `DEBUG_ANKI` is set, it activates `debugpy` on port 5678
and pauses until VS Code connects. The hook points `sys.path` at VS Code's bundled
`debugpy` so nothing needs to be pip-installed into Anki's Python.

#### Workflow

1. Launch Anki from terminal **with** the debug flag:

   ```bash
   DEBUG_ANKI=1 /Applications/Anki.app/Contents/MacOS/launcher
   ```

2. Anki starts loading add-ons, hits the debugpy hook, and **hangs** waiting for a debugger.

3. Open VS Code → Run panel (Ctrl+Shift+D) → select **"Attach to Anki"** → press F5.

4. VS Code connects. Anki resumes. You're in the debugger.

5. Set breakpoints in your add-on files. They hit on subsequent actions (menu clicks, etc.).

**If you forget to attach:** Anki will hang indefinitely. Just kill it (`Ctrl+C` in the terminal) and re-launch without `DEBUG_ANKI=1`.

#### Note on debugpy path

The hook uses an absolute path to VS Code's bundled `debugpy`:
```
~/.vscode/extensions/ms-python.debugpy-2025.18.0-darwin-arm64/bundled/libs/
```
If VS Code updates the debugpy extension, this path will change. Update the path in
`addon/anki_short_story/__init__.py` accordingly. You can find the current path with:
```bash
find ~/.vscode/extensions -name "debugpy" -type d | head -5
```

## Getting Debug Logs for Bug Reports

When reporting an issue, please include the log file to help diagnose the problem:

### 1. Enable debug logging (if not already enabled)

- Open Anki
- Go to **Tools → Anki Short Story → Short Story Settings**
- Click the **"Story Generation Params"** tab
- Check **"Enable debug logging (requires restart)"**
- Click **OK** and restart Anki

### 2. Reproduce the issue

Trigger the problem you're reporting so it gets captured in the logs.

### 3. Find the log file

The log file location is shown in the settings dialog, or you can navigate to it directly:

**macOS:**
```
~/Library/Application Support/Anki2/{profile}/addons21/1000000001/anki_short_story.log
```

**Windows:**
```
%APPDATA%\Anki2\{profile}\addons21\1000000001\anki_short_story.log
```

**Linux:**
```
~/.local/share/Anki2/{profile}/addons21/1000000001/anki_short_story.log
```

Replace `{profile}` with your Anki profile name (usually "User 1").

**Quick access:**
- In settings, click **"Copy Log Path"** to copy the path to clipboard
- In settings, click **"Open Log Folder"** to open the folder in Finder/Explorer

### 4. Attach the log file

Attach `anki_short_story.log` to your issue report on GitHub.

### Alternative: Terminal output (no restart required)

If you don't want to restart Anki, you can capture logs directly from the terminal:

```bash
/Applications/Anki.app/Contents/MacOS/launcher
```

Then reproduce the issue and copy the terminal output.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| Add-on not appearing in Anki | Symlink broken or `__init__.py` missing | `ls -la` the symlink target; verify `__init__.py` exists |
| Error popup on Anki startup | Exception in `__init__.py` | Read the traceback in the popup — usually an import error |
| `print()` output not visible | Anki launched by clicking icon, not terminal | Launch via `/Applications/Anki.app/Contents/MacOS/launcher` |
| Anki hangs after launch | `DEBUG_ANKI=1` set but VS Code not attached | Attach in VS Code, or kill and restart without `DEBUG_ANKI` |
| Import error for third-party package | Package not in Anki's Python | Vendor it into your add-on and add to `sys.path` (see `IntelliFiller/vendor/` for the pattern) |
| debugpy not found | VS Code extension path changed | Run the `find` command above to locate the current path |
