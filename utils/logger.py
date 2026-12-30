import logging
import sys

from hytils import purple, red, yellow

main_logger: logging.Logger = logging.getLogger("avrestore_logger")

_LEVEL_COLORS = {
    logging.ERROR: red,
    logging.WARNING: yellow,
    logging.DEBUG: purple,
}


class _ColorIndentFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        levelname = record.levelname
        indent = " " * len(f"[{levelname}] ")

        color = _LEVEL_COLORS.get(record.levelno)
        if color:
            record.levelname = color(levelname)

        try:
            return super().format(record).replace("\n", "\n" + indent)
        finally:
            record.levelname = levelname



if not main_logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(_ColorIndentFormatter("[%(levelname)s] %(message)s"))
    main_logger.addHandler(_handler)



main_logger.propagate = False
main_logger.setLevel(logging.INFO)
