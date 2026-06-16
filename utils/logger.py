import logging
import sys
from datetime import datetime
from typing import Optional


def _safe_str(msg) -> str:
    """Convert any message to a string safe for cp1251/cp866 consoles"""
    if not isinstance(msg, str):
        msg = str(msg)
    try:
        msg.encode(sys.stdout.encoding or "utf-8", errors="strict")
        return msg
    except (UnicodeEncodeError, UnicodeDecodeError, LookupError):
        return msg.encode("ascii", errors="replace").decode("ascii")


class SafeStreamHandler(logging.StreamHandler):
    """StreamHandler that NEVER crashes, on ANY platform, with ANY characters"""

    def emit(self, record):
        try:
            msg = self.format(record)
            safe = _safe_str(msg)
            self.stream.write(safe + self.terminator)
            self.stream.flush()
        except RecursionError:
            raise
        except Exception:
            pass


def get_logger(name: str, log_file: Optional[str] = None) -> logging.Logger:
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    console_handler = SafeStreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    if log_file is None:
        log_file = f"app_{datetime.now().strftime('%Y%m%d')}.log"

    from config.settings import settings
    file_path = settings.logs_dir / log_file
    file_handler = logging.FileHandler(file_path, encoding="utf-8", errors="replace")
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    return logger


def safe_print(*args, **kwargs):
    """print() that never crashes on encoding errors"""
    sep = kwargs.get("sep", " ")
    end = kwargs.get("end", "\n")
    file = kwargs.get("file", sys.stdout)
    text = sep.join(_safe_str(a) for a in args)
    try:
        file.write(text + end)
        file.flush()
    except Exception:
        try:
            file.write(text.encode("ascii", errors="replace").decode("ascii") + end)
            file.flush()
        except Exception:
            pass
