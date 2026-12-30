import os
from pathlib import Path
import subprocess
import sys
from stat import S_IEXEC
import time
from utils.logger import main_logger as log

if sys.platform == "win32":
    mkvmerge_exe = r"C:\Program Files\MKVToolNix\mkvmerge.exe"
    ml_model_dir = Path(r"A:\ml_models").resolve()

elif sys.platform == "linux":
    mkvmerge_exe = "mkvmerge"
    ml_model_dir = Path("~/ml_models").resolve()

else:
    sys.exit("[E] Platform/system not supported.")

external_dir: Path = Path(__file__).resolve().parents[1] / "external"
nnedi3_weights: str = "external/nnedi3/nnedi3_weights.bin"
font_dir: str = external_dir / "fonts"
avs_dir = external_dir / "avs"



def run_simple_command(command: list[str] | tuple[str]) -> bool:
    start_time: float = time.time()
    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )
    stdout: str = ''
    try:
        stdout = result.stdout.decode('utf-8')
    except:
        pass

    log.debug(f"[V] {command[0]} executed in {time.time() - start_time:.02f}s")
    if stdout:
        print(stdout)

    return True
