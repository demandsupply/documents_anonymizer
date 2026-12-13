"""Avvio dell'applicazione: guardia di rete, logging, finestra principale."""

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
    """Sollevata da qualsiasi tentativo di aprire una connessione di rete."""


_saved: dict[str, object] = {}


def _blocked(*_args: object, **_kwargs: object) -> None:
    """Solleva NetworkDisabledError al posto di qualsiasi chiamata di rete."""
    raise NetworkDisabledError("Le connessioni di rete sono disabilitate.")


class _GuardedSocket(socket.socket):
    """Resta una classe, così i moduli standard (es. ssl) possono ancora estendere socket."""

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        """Rifiuta la creazione del socket."""
        _blocked()


def install_network_guard() -> None:
    """Sostituisce socket.socket e socket.create_connection con versioni che bloccano."""
    if _saved:
        return
    _saved["socket"] = socket.socket
    _saved["create_connection"] = socket.create_connection
    socket.socket = _GuardedSocket
    socket.create_connection = _blocked


def uninstall_network_guard() -> None:
    """Ripristina le funzioni originali (solo per i test)."""
    if not _saved:
        return
    socket.socket = _saved.pop("socket")
    socket.create_connection = _saved.pop("create_connection")


class TruncatingFilter(logging.Filter):
    """Tronca ogni messaggio di log: difesa contro la registrazione accidentale di contenuti."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Accorcia il messaggio a MAX_LOG_MESSAGE caratteri; non scarta mai il record."""
        message = record.getMessage()
        if len(message) > MAX_LOG_MESSAGE:
            message = message[:MAX_LOG_MESSAGE] + "…[troncato]"
        record.msg, record.args = message, None
        return True


def default_log_dir() -> Path:
    """Restituisce la cartella %LOCALAPPDATA%\\AnonimizzatoreLocale\\logs."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_DIR_NAME / "logs"


def setup_logging(log_dir: Path | None = None) -> Path:
    """Collega al logger radice un log a rotazione (1 MB x 3) e ne restituisce il percorso."""
    log_dir = log_dir or default_log_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.log"
    handler = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    # Sull'handler e non sul logger: i filtri del logger non valgono per i logger figli.
    handler.addFilter(TruncatingFilter())
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    return log_file


def main() -> int:
    """Avvia l'applicazione: guardia di rete, logging, finestra principale."""
    install_network_guard()  # prima di qualsiasi import di librerie esterne
    setup_logging()
    from PySide6.QtWidgets import QApplication, QMainWindow

    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("Anonimizzatore")
    window.resize(1100, 720)
    window.show()
    logging.getLogger(__name__).info("Applicazione avviata")
    return app.exec()
