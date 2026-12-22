from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.io import wavfile
import subprocess
import time
from hytils import lightgreen, lightgrey
from parsers import (
    DB,
    parsers_logger,
    ep_key,
    get_frame_rate,
    DIRECTORIES,
    AUDIO_SETTINGS,
)


def read_audio(filepath: Path) -> tuple[int, int, np.ndarray, float]:
    """Returns:
        - channel count
        - sample rate
        - audio buffers
        - duration
    """
    parsers_logger.debug(lightgreen(f"{__name__}: {filepath}"))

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

    parsers_logger.debug("\n".join([
        lightgrey(f"\tnb of channels: {channels_count}"),
        lightgrey(f"\tduration: {duration:.2f}s"),
        lightgrey(f"\tsample rate: {sample_rate}Hz"),
    ]))

    return channels_count, sample_rate, audio_buffer_32b, duration



def write_audio(
    filepath: Path,
    stereo_channels: np.ndarray,
    sample_rate = 48000
) -> None:
    parsers_logger.debug(lightgreen(f"{__name__}: {filepath} @ {sample_rate}Hz"))
    sf.write(
        file=filepath,
        data=stereo_channels,
        samplerate=sample_rate,
        subtype='PCM_24'
    )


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
    parsers_logger.debug(lightgrey(f"\trun_ffmpeg_command executed in {elapsed_time:.02f}s"))
    if stdout:
        print(stdout)
    if stderr:
        print(stderr)
        return False
    return True



def get_output_filepath(
    episode: str | int | None = None,
    chapter: str | None = None,
) -> tuple[str, Path]:
    """ Returns episode or chapter key, output filepath
    """
    k_ep_or_ch: str = ''
    if chapter in ('g_debut', 'g_fin') or episode is None:
        k_ep_or_ch = chapter
        parsers_logger.debug(lightgreen(f"{__name__}: {k_ep_or_ch}"))
    else:
        k_ep_or_ch = ep_key(episode)
        parsers_logger.debug(lightgreen(f"{__name__}: {k_ep_or_ch}:{chapter}"))

    db_audio = DB[k_ep_or_ch]['audio']

    # Working dir, maybe customized
    out_directory: Path = DIRECTORIES.cache.audio
    out_directory.mkdir(parents=True, exist_ok=True)

    # Output filename
    suffix = f"_{db_audio['lang']}" if db_audio['lang'] != 'fr' else ''
    out_filename = f"{k_ep_or_ch}_audio{suffix}.{AUDIO_SETTINGS.format}"
    out_filepath = out_directory / out_filename

    parsers_logger.debug(f"  {k_ep_or_ch}, {out_filepath}")
    return k_ep_or_ch, out_filepath



def get_audio_frame_count(episode: str, chapter: str) -> int:
    k, out_filepath = get_output_filepath(episode, chapter)
    fps = get_frame_rate()

    parsers_logger.debug(lightgrey(f"  {k}: {out_filepath}"))

    channels_count, sample_rate, buffer, duration = read_audio(out_filepath)
    parsers_logger.debug("\n    ".join([
        lightgrey(f"channels: {channels_count}"),
        lightgrey(f"sample rate: {sample_rate}Hz"),
        lightgrey(f"buffer shape: {buffer.shape}"),
        lightgrey(f"buffer dtype: {buffer.dtype}"),
        lightgrey(f"duration: {duration}"),
    ]))

    samples: float = buffer.shape[0]
    frame_count: int = int(fps * samples / float(sample_rate))
    parsers_logger.debug(f"    equivalent to {frame_count} frames")

    return frame_count
