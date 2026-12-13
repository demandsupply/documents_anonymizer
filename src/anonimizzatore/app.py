"""Application bootstrap: network guard, logging, main window."""

from __future__ import annotations

import logging
import os
import socket
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_DIR_NAME = "AnonimizzatoreLocale"
MAX_LOG_MESSAGE = 300


class NetworkDisabledError(RuntimeError):
    """Raised by any attempt to open a network connection."""


_saved: dict[str, object] = {}


def _blocked(*_args: object, **_kwargs: object) -> None:
    raise NetworkDisabledError("Le connessioni di rete sono disabilitate.")


class _GuardedSocket(socket.socket):
    """Stays a class so stdlib modules can still subclass socket.socket (e.g. ssl)."""

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        _blocked()


def install_network_guard() -> None:
    """Replace socket.socket and socket.create_connection with blocking versions."""
    if _saved:
        return
    _saved["socket"] = socket.socket
    _saved["create_connection"] = socket.create_connection
    socket.socket = _GuardedSocket
    socket.create_connection = _blocked


def uninstall_network_guard() -> None:
    """Restore the original functions (tests only)."""
    if not _saved:
        return
    socket.socket = _saved.pop("socket")
    socket.create_connection = _saved.pop("create_connection")


class TruncatingFilter(logging.Filter):
    """Truncate every log message: defense in depth against logging document content."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if len(message) > MAX_LOG_MESSAGE:
            message = message[:MAX_LOG_MESSAGE] + "…[troncato]"
        record.msg, record.args = message, None
        return True


def default_log_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_DIR_NAME / "logs"


def setup_logging(log_dir: Path | None = None) -> Path:
    """Attach a rotating file handler (1 MB x 3) to the root logger; return the log path."""
    log_dir = log_dir or default_log_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.log"
    handler = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    # On the handler, not the logger: logger filters do not apply to child loggers' records.
    handler.addFilter(TruncatingFilter())
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    return log_file


def main() -> int:
    install_network_guard()  # before any third-party import
    setup_logging()
    from PySide6.QtWidgets import QApplication, QMainWindow

    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("Anonimizzatore")
    window.resize(1100, 720)
    window.show()
    logging.getLogger(__name__).info("Applicazione avviata")
    return app.exec()
