from decimal import Decimal
from fractions import Fraction
from pathlib import Path
import re
import subprocess
from parsers import (
    get_frame_rate,
)
from denc import (
    ffprobe_exe,
)



def get_frame_count_from_video_file(
    filename: Path,
    integrity: bool = True
) -> tuple[Decimal, int]:
    fps = get_frame_rate()

    command: list[str] = [ffprobe_exe, "-hide_banner"]
    if integrity:
        command.extend(["-count_frames"])
    command.extend(["-i", str(filename)])

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )
    stdout: str = ""
    try:
        stdout = result.stdout.decode('utf-8')
    except:
        pass

    duration: Decimal = Decimal()
    frame_count: int = 0
    if integrity:
        if result := re.search(re.compile(r"(File ended prematurely)"), stdout):
            return 0.0, 0

    if result := re.search(
        re.compile(r"Duration: (\d{2}):(\d{2}):(\d{2})\.(\d{2}),"), stdout
    ):
        hours, minutes, seconds, centis = map(int, result.groups())
        total_centis = ((hours * 60 + minutes) * 60 + seconds) * 100 + centis
        duration = Decimal(total_centis) / 100
        frame_count = int(Fraction(total_centis, 100) * fps)

    return duration, frame_count
