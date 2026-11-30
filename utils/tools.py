import os
from pathlib import Path
import sys
from stat import S_IEXEC

if sys.platform == "win32":
    mkvmerge_exe = r"C:\Program Files\MKVToolNix\mkvmerge.exe"
    ml_model_dir = Path(r"A:\ml_models").resolve()

elif sys.platform == "linux":
    mkvmerge_exe = "mkvmerge"
    ml_model_dir = Path("~/ml_models").resolve()

else:
    sys.exit("[E] Platform/system not supported.")

external_dir: Path = Path(__file__).resolve().parents[2] / "external"
nnedi3_weights: str = "external/nnedi3/nnedi3_weights.bin"
font_dir: str = external_dir / "fonts"
avs_dir = external_dir / "avs"

