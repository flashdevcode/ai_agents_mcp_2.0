"""
Call once at the very start of any entry point to fix Windows encoding.
After this, all print() and logger output is safe.
"""
import builtins
import sys


def _safe_print(*args, **kwargs):
    """Encoding-safe replacement for builtins.print"""
    sep = kwargs.get("sep", " ")
    end = kwargs.get("end", "\n")
    file = kwargs.get("file", sys.stdout)
    flush = kwargs.get("flush", False)

    parts = []
    for a in args:
        s = str(a)
        try:
            enc = getattr(file, "encoding", None) or "utf-8"
            s.encode(enc, errors="strict")
        except (UnicodeEncodeError, UnicodeDecodeError, LookupError):
            s = s.encode("ascii", errors="replace").decode("ascii")
        parts.append(s)

    text = sep.join(parts)
    try:
        file.write(text + end)
        if flush:
            file.flush()
    except Exception:
        pass


def fix_encoding():
    """Monkey-patch print to be encoding-safe"""
    builtins.print = _safe_print
