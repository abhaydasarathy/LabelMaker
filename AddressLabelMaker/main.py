"""
main.py
Entry point for Address Label Maker.

Run:
    python main.py

Package:
    pyinstaller --onefile --windowed --icon=assets/icon.ico main.py
"""

import sys
import os

# Ensure project root is on path when running as script or via PyInstaller
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui import App


def main() -> None:
    use_web = "--web" in sys.argv or "-w" in sys.argv
    
    if use_web:
        print("Starting Address Label Maker in Web Mode...", flush=True)
        from app import app as flask_app
        import webbrowser
        # Open browser in a separate thread after server starts
        webbrowser.open("http://127.0.0.1:5000")
        flask_app.run(host="127.0.0.1", port=5000, debug=False)
        return

    print("Initializing Desktop App...", flush=True)
    try:
        app = App()
        print("Running Desktop App mainloop...", flush=True)
        app.run()
        print("Desktop App mainloop exited.", flush=True)
    except Exception as e:
        print(f"Desktop GUI failed to start: {e}", flush=True)
        print("Falling back to Web Server Mode...", flush=True)
        from app import app as flask_app
        import webbrowser
        webbrowser.open("http://127.0.0.1:5000")
        flask_app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
