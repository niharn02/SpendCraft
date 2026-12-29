"""SpendCraft desktop launcher: per-user data, API key storage, native window."""
import os, sys, threading
from pathlib import Path

if sys.platform == "win32":
    DATA = Path(os.environ["APPDATA"]) / "SpendCraft"
elif sys.platform == "darwin":
    DATA = Path.home() / "Library/Application Support/SpendCraft"
else:
    DATA = Path.home() / ".spendcraft"
DATA.mkdir(parents=True, exist_ok=True)
os.environ["SPENDCRAFT_DATA_DIR"] = str(DATA)
os.environ.setdefault("SPENDCRAFT_USER_NAME", "User")
sys.stdout = sys.stderr = open(DATA / "spendcraft.log", "w", encoding="utf-8", buffering=1)

from flask import request, abort
from werkzeug.serving import make_server
from app import app

@app.before_request
def local_only():
    # Reject requests from other hosts or other websites open in a browser.
    host = request.host
    origin = request.headers.get("Origin")
    if not host.startswith("127.0.0.1:") or (origin and origin != f"http://{host}"):
        abort(403)

def set_window_icon():
    icon = Path(__file__).parent / "static/brand"
    try:
        if sys.platform == "win32":
            import ctypes, time
            u = ctypes.windll.user32
            u.FindWindowW.restype = u.LoadImageW.restype = ctypes.c_void_p
            u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
            for _ in range(50):
                window = u.FindWindowW(None, "SpendCraft")
                if window:
                    image = u.LoadImageW(None, str(icon / "icon.ico"), 1, 0, 0, 0x50)
                    for size in (0, 1):
                        u.SendMessageW(window, 0x80, size, image)
                    break
                time.sleep(0.2)
        elif sys.platform == "darwin":
            from AppKit import NSApplication, NSImage
            NSApplication.sharedApplication().setApplicationIconImage_(
                NSImage.alloc().initWithContentsOfFile_(str(icon / "icon.png")))
    except Exception as error:
        print("Icon not set:", error)

def main():
    if sys.platform == "win32":
        import ctypes
        # A second launch brings the open window forward instead of starting another copy.
        ctypes.windll.kernel32.CreateMutexW(None, False, "SpendCraftSingleInstance")
        if ctypes.windll.kernel32.GetLastError() == 183:
            window = ctypes.windll.user32.FindWindowW(None, "SpendCraft")
            ctypes.windll.user32.ShowWindow(window, 9)
            ctypes.windll.user32.SetForegroundWindow(window)
            return
    try:
        server = make_server("127.0.0.1", 47615, app, threaded=True)
    except (OSError, SystemExit):
        server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    try:
        import webview
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.create_window("SpendCraft", url, width=1280, height=820, min_size=(900, 600))
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("local.spendcraft.app")
            threading.Thread(target=set_window_icon, daemon=True).start()
        else:
            set_window_icon()
        webview.start(private_mode=False, storage_path=str(DATA / "webview"))
    except Exception as error:
        print("Window could not open:", error)
        note = "SpendCraft could not open its window. On Windows, install Microsoft Edge WebView2 Runtime and try again."
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, note, "SpendCraft", 0x10)
        elif sys.platform == "darwin":
            import subprocess
            subprocess.run(["osascript", "-e", f'display dialog "SpendCraft could not open its window." buttons {{"OK"}}'])

if __name__ == "__main__":
    main()
