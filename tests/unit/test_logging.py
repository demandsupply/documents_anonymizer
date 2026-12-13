import logging

from anonimizzatore.app import MAX_LOG_MESSAGE, TruncatingFilter, setup_logging


def test_long_message_truncated():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "%s", ("a" * 1000,), None)
    TruncatingFilter().filter(record)
    assert record.getMessage().startswith("a" * MAX_LOG_MESSAGE)
    assert len(record.getMessage()) < MAX_LOG_MESSAGE + 20


def test_short_message_unchanged():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "blocco %s", ("p:42",), None)
    TruncatingFilter().filter(record)
    assert record.getMessage() == "blocco p:42"


def test_setup_logging_writes_file(tmp_path):
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        log_file = setup_logging(tmp_path)
        logging.getLogger("anonimizzatore.test").info("x" * 1000)
        for h in root.handlers:
            h.flush()
        content = log_file.read_text(encoding="utf-8")
        assert "[troncato]" in content
        assert "x" * (MAX_LOG_MESSAGE + 1) not in content
    finally:
        for h in root.handlers[:]:
            if h not in before:
                root.removeHandler(h)
                h.close()
