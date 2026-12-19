import logging
import sys

from hytils import purple, yellow, red

logger: logging.Logger = logging.getLogger("mco_parser")

_levels_to_color: dict = {
    logging.ERROR: red,
    logging.WARNING: yellow,
    logging.DEBUG: purple,
}


class ColorFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        original_levelname = record.levelname

        color_fct = _levels_to_color.get(record.levelno)
        if color_fct:
            record.levelname = color_fct(record.levelname)

        try:
            return super().format(record)
        finally:
            record.levelname = original_levelname



if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(ColorFormatter("[%(levelname)s] %(message)s"))
    logger.addHandler(handler)



logger.propagate = False
# logger.setLevel(logging.DEBUG)


__all__ = [
    "logger"
]
