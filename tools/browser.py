from argparse import ArgumentParser
from pathlib import Path
import signal
import os
import sys
from PySide6.QtWidgets import QApplication

sys.path.append(
    str(Path.cwd().parent.resolve())
)
sys.path.append(
    str(Path.cwd().resolve())
)

if os.name == 'nt':
    import ctypes
    myappid = "avrestore.browser"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)


def main():
    application = QApplication(sys.argv)
    from logger import log

    from tools.backend.browser_controller import BrowserController
    controller = BrowserController()

    from ui.window_browser import BrowserWindow
    main_window = BrowserWindow(controller=controller)

    # main_window.set_controller(controller)
    controller.set_view(main_window)

    main_window.show()

    sys.exit(application.exec())


if __name__ == "__main__":

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()

