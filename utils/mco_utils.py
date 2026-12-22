from __future__ import annotations
import subprocess
import time

from .logger import main_logger as log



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
