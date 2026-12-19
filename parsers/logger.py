import logging
import sys

from hytils import purple

logger: logging.Logger = logging.getLogger("logger_mco_main")



class ColorFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        original_levelname = record.levelname
        if record.levelno == logging.DEBUG:
            record.levelname = purple(record.levelname)
        try:
            return super().format(record)
        finally:
            record.levelname = original_levelname



if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(ColorFormatter("[%(levelname)s] %(message)s"))
    logger.addHandler(handler)



logger.propagate = False
logger.setLevel(logging.DEBUG)


__all__ = [
    "logger"
]
