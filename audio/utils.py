from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.io import wavfile
import subprocess
import time
from hytils import lightgreen, lightgrey
from parsers import (
    get_output_audio_path,
    get_frame_rate,
)
from utils.logger import main_logger as log



def read_audio_file(filepath: Path) -> tuple[int, int, np.ndarray, float]:
    """Returns:
        - channel count
        - sample rate
        - audio buffers
        - duration
    """
    log.debug(lightgreen(f"{__name__}: {filepath}"))

    sample_rate, audio_buffer = wavfile.read(filepath)
    audio_buffer_32b: np.ndarray
    audio_buffer: np.ndarray

    if len(audio_buffer.shape) == 1:
        # Mono, nb of bytes per samples should be checked,
        # assume it's always 16bit
        channels_count = 1
        audio_buffer_32b = np.array(audio_buffer, dtype=np.int32)
    else:
        # stereo, 24 bits
        channels_count = audio_buffer.shape[1]
        if audio_buffer.dtype == np.int16:
            audio_buffer_32b = audio_buffer.astype(np.int32) * 65536
        else:
            audio_buffer_32b = audio_buffer
    duration = audio_buffer_32b.shape[0] / sample_rate

    log.debug("\n".join([
        lightgrey(f"\tnb of channels: {channels_count}"),
        lightgrey(f"\tduration: {duration:.2f}s"),
        lightgrey(f"\tsample rate: {sample_rate}Hz"),
    ]))

    return channels_count, sample_rate, audio_buffer_32b, duration



def write_audio_file(
    filepath: Path,
    stereo_channels: np.ndarray,
    sample_rate = 48000
) -> None:
    log.debug(lightgreen(f"{__name__}: {filepath} @ {sample_rate}Hz"))
    sf.write(
        file=filepath,
        data=stereo_channels,
        samplerate=sample_rate,
        subtype='PCM_24'
    )



def get_frame_count_from_audio_file(episode: str, chapter: str) -> int:
    k, out_filepath = get_output_audio_path(episode, chapter)
    fps = get_frame_rate()

    log.debug(lightgrey(f"  {k}: {out_filepath}"))

    channels_count, sample_rate, buffer, duration = read_audio_file(out_filepath)
    log.debug("\n    ".join([
        lightgrey(f"channels: {channels_count}"),
        lightgrey(f"sample rate: {sample_rate}Hz"),
        lightgrey(f"buffer shape: {buffer.shape}"),
        lightgrey(f"buffer dtype: {buffer.dtype}"),
        lightgrey(f"duration: {duration}"),
    ]))

    samples: float = buffer.shape[0]
    frame_count: int = int(fps * samples / float(sample_rate))
    log.debug(f"    equivalent to {frame_count} frames")

    return frame_count



def run_ffmpeg_command(command: list[str]) -> bool:
    start_time = time.time()
    sub_process = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    stdout: str = sub_process.stdout.decode('utf-8')
    stderr: str = sub_process.stderr.decode('utf-8')
    elapsed_time = time.time() - start_time
    log.debug(lightgrey(f"\trun_ffmpeg_command executed in {elapsed_time:.02f}s"))
    if stdout:
        print(stdout)
    if stderr:
        print(stderr)
        return False
    return True

