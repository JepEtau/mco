from pprint import pprint

import numpy as np
from pathlib import Path
import sys
from denc import (
    ms_to_frame,
    frame_to_ms,
)
from hytils import lightcyan, red
from parsers import (
    DB,
    AUDIO_SETTINGS,
    Chapter,
    SHARED_CREDIT_CHAPTERS,
    EPISODE_CHAPTERS,
    get_frame_rate,
    ep_key,
    get_output_audio_path,
    ChapterAudio,
)
from .extract import extract_audio_track
from .utils import (
    read_audio_file,
    write_audio_file,
)
from utils.logger import main_logger as log



def generate_audio_track(
    episode: str | int | None = None,
    chapter: Chapter = None,
    force: bool = False,
) -> None:
    """Create an audio file for a specific episode. It will be merged
    with the video track of this episode (openening and end credits are excluded)
    """
    k, out_filepath = get_output_audio_path(episode, chapter)

    fps = get_frame_rate()
    db_audio = DB[k]['audio']

    target_str: str = f"{k}:{chapter}" if episode and chapter else f"{k}"
    if out_filepath.exists() and not force:
        print(f"{lightcyan(target_str)}: audio track already exist: {out_filepath}")
        return

    # Use a specific function for opening and closing credits
    if k in SHARED_CREDIT_CHAPTERS:
        _generate_audio_track_g(
            k_ch=k,
            out_filepath=out_filepath,
            force=force,
        )

    else:
        log.info(f"{episode}:{chapter}: Generate audio track")
        # Source: use the episode chapter as the reference
        k_ed, k_ep = db_audio['episode'].src.k_ed, ep_key(episode)
        log.debug(f"extract audio from {k_ed}:{k_ep}")

        # Extract audio file if needed
        input_filepath = extract_audio_track(
            episode=k_ep,
            edition=k_ed,
            force=force
        )

        # Read the input audio file
        channel_count, sample_rate, in_track, duration = read_audio_file(input_filepath)
        sample_rate = int(sample_rate / 1000)

        log.debug(f"{k_ep}: generate audio, settings:")
        log.debug(f" sample rate: {sample_rate}")
        log.debug(f" in_track: {in_track}")
        log.debug(f" duration: {duration}")
        log.debug(f" channels: {channel_count}")

        # Create output buffers
        out_left_channel = np.empty((0,0), dtype=np.int32)
        out_right_channel = np.empty((0,0), dtype=np.int32)
        if channel_count > 1:
            in_left_channel = in_track[:, 0]
            in_right_channel = in_track[:, 1]
        else:
            in_left_channel = in_track
        in_track_dtype = in_left_channel.dtype

        # Generate an output file
        ext = AUDIO_SETTINGS.format

        frame_count_prev: int = 0
        frame_count: int = 0
        samples_count: int = 0
        db_audio: dict[str, ChapterAudio]
        for k in EPISODE_CHAPTERS:
            ch_audio: ChapterAudio = db_audio[k]
            log.debug(f"Generate chapter: {k}")

            if not ch_audio.duration:
                continue

            log.debug(f"  {k}:")
            # Add silence for A/V sync
            if ch_audio.avsync > 0:
                samples_count = int(ch_audio.avsync * sample_rate)
                log.debug(f"\t  avsync: {ch_audio.avsync} -> {samples_count} (({ms_to_frame(samples_count/sample_rate, fps):.1f}f")
                out_left_channel = np.append(out_left_channel, np.full(abs(samples_count), 0, dtype=in_track_dtype))
                if channel_count > 1:
                    out_right_channel = np.append(out_right_channel, np.full(abs(samples_count), 0, dtype=in_track_dtype))

            if not ch_audio.segments:
                raise ValueError(f"{k}: duration={ch_audio.duration} but no audio segments: {ch_audio}")

            # Concatenate segments
            for s in ch_audio.segments:
                start = int(s.start * sample_rate)
                end = int(s.end * sample_rate)

                if s.k_ep:
                    # Import this segment from another episode
                    log.debug("Generate_audio_track: import from other episode")
                    tmp_filepath: Path = out_filepath.parent / f"{s.k_ep}_{k_ed}_audio.{ext}"
                    if not tmp_filepath.exists():
                        tmp_filepath = extract_audio_track(
                            episode=s.k_ep,
                            edition=k_ed,
                            force=force
                        )
                    log.debug("\n    ".join([
                        f"sample rate: {sample_rate}",
                        f"in_track: {in_track}",
                        f"duration: {duration}",
                        f"channels: {channel_count}",
                    ]))

                    channel_count, sample_rate_src, in_track, duration = read_audio_file(tmp_filepath)
                    if channel_count > 1:
                        in_left_channel_tmp = in_track[:, 0]
                        in_right_channel_tmp = in_track[:, 1]
                    else:
                        in_left_channel_tmp = in_track

                    sample_rate_src = int(sample_rate_src / 1000)
                    start = int(s.start * sample_rate_src)
                    end = int(s.end * sample_rate_src)
                    log.debug(" ".join([
                        f"    [{start} ... {end}] ({end-start})",
                        f"([{ms_to_frame(start/sample_rate_src, fps)}f",
                        f"... {ms_to_frame(end/sample_rate_src, fps)}f]",
                        f"({ms_to_frame((end-start)/sample_rate_src, fps)}f)",
                    ]))
                    out_left_channel = np.append(
                        out_left_channel,
                        in_left_channel_tmp[start:end]
                    )
                    if channel_count > 1:
                        out_right_channel = np.append(
                            out_right_channel,
                            in_right_channel_tmp[start:end]
                        )
                    continue

                else:
                    tmp_left = np.array(in_left_channel[start:end])
                    if channel_count > 1:
                        tmp_right = np.array(in_right_channel[start:end])

                if s.silence:
                    samples_count = frame_to_ms(ms_to_frame(int(s.silence, fps), fps) * sample_rate)
                    log.debug(f"\t\tsilence: {samples_count / sample_rate} ms")
                    out_left_channel = np.append(out_left_channel, np.full(samples_count, 0, dtype=in_track_dtype))
                    if channel_count > 1:
                        out_right_channel = np.append(out_right_channel, np.full(samples_count, 0, dtype=in_track_dtype))
                else:
                    # Append segment
                    log.debug("\t\t[%d ... %d] (%d) ([(%.1ff) ... (%.1ff)] (%.1ff))" % (
                            start, end, end-start,
                            ms_to_frame(start/sample_rate, fps),
                            ms_to_frame(end/sample_rate, fps),
                            ms_to_frame((end-start)/sample_rate, fps)
                    ))
                    out_left_channel = np.append(
                        out_left_channel,
                        tmp_left.astype(in_track.dtype)
                    )
                    if channel_count > 1:
                        out_right_channel = np.append(
                            out_right_channel,
                            tmp_right.astype(in_track.dtype)
                        )

            # Apply fadeout at the end of this part
            if ch_audio.fadeout:
                samples_count = int(ch_audio.fadeout * sample_rate)
                log.debug("\t\tfadeout: alg:%s, %d (%.1ff)" % (
                    ch_audio.fade_alg,
                    samples_count,
                    ms_to_frame(samples_count/sample_rate, fps)
                ))
                # https://www.hackaudio.com/digital-signal-processing/combining-signals/fade-inout/
                # https://github.com/spatialaudio/selected-topics-in-audio-signal-processing-exercises/blob/master/tools.py
                fade_curve = np.arange(samples_count) / samples_count

                if ch_audio.fade_alg == 'sin':
                    fade_curve = 1 - np.sin(fade_curve * np.pi / 2)
                elif ch_audio.fade_alg == 'cos':
                    fade_curve = 1 - ((1 - np.cos(fade_curve * np.pi)) / 2)
                else:
                    # logarithmic
                    fade_curve = np.power(0.1, fade_curve * 5)

                out_len = len(out_left_channel)
                log.debug(f" out_len(L): {out_len}")
                log.debug(f" out_len(R): {len(out_right_channel)}")
                out_left_channel[out_len - samples_count:] = out_left_channel[out_len - samples_count:] * fade_curve
                if channel_count > 1:
                    out_right_channel[out_len - samples_count:] = out_right_channel[out_len - samples_count:] * fade_curve

            # Add a silence between 2 chapters
            if ch_audio.silence > 0:
                # round to a number a frame
                samples_count = int(frame_to_ms(
                    ms_to_frame(int(ch_audio.silence), fps) * sample_rate,
                    fps
                ))
                # note, patch 'count' set only for debug
                # db_audio[k]['silence'] = ms_to_frame(samples_count/sample_rate)
                log.debug(f"\t\tsilence: {samples_count} ({ms_to_frame(samples_count/sample_rate, fps):.1f})")
                out_left_channel = np.append(
                    out_left_channel,
                    np.full(samples_count, 0, dtype=in_track_dtype)
                )
                if channel_count > 1:
                    out_right_channel = np.append(
                        out_right_channel,
                        np.full(samples_count, 0, dtype=in_track_dtype)
                    )

            frame_count = ms_to_frame(len(out_left_channel)/sample_rate, fps)
            log.debug(
                f"\t  total: {frame_count - frame_count_prev} frames (count={frame_count}, count_prev={frame_count_prev})"
            )
            frame_count_prev = frame_count


        log.debug(f" ->{out_filepath}")

        if channel_count > 1:
            out_track_stereo = np.ascontiguousarray(np.vstack((out_left_channel, out_right_channel)).transpose())
        else:
            # Create a stereo buffer (16bit)
            out_track_stereo = np.ascontiguousarray(
                np.vstack(
                    (out_left_channel.astype(np.int16), out_left_channel.astype(np.int16))
                ).transpose()
            )

        write_audio_file(out_filepath, out_track_stereo, sample_rate=sample_rate*1000)

    print(f"{lightcyan(target_str)}: {out_filepath}")



def _generate_audio_track_g(
    k_ch: Chapter,
    out_filepath: str,
    force: bool = False
) -> None:
    """Create the audio file for the 'generique'

    Args:
        db: the global database
        k_part_g: keyword for 'generique'

    Returns:
        None

    """
    if k_ch not in SHARED_CREDIT_CHAPTERS:
        sys.exit(red(f"Error: {__name__}: do not use this function for chapter {k_ch}"))

    log.info(f"{k_ch}: Generate audio track")

    # Source
    ch_audio: ChapterAudio = DB[k_ch]['audio']
    k_ed: str = ch_audio.src.k_ed
    k_ep: str = ch_audio.src.k_ep

    # Read audio file, extract audio file if needed
    in_filepath: str = extract_audio_track(
        episode=k_ep,
        chapter=k_ch,
        edition=k_ed,
        force=force
    )

    channel_count, sample_rate, in_track, duration = read_audio_file(in_filepath)
    sample_rate = int(sample_rate / 1000)

    log.debug("\n".join([
        f"extracted, generate:",
        f"\tsample rate: {sample_rate}",
        f"\tin_track: {in_track.shape}",
        f"\tduration: {duration}",
        f"\tchannels: {channel_count}",
    ]))

    # Generate an output buffer
    out_left_channel: np.ndarray = np.empty((0,0), dtype=np.int32)
    if channel_count > 1:
        in_left_channel: np.ndarray = in_track[:, 0]
        in_right_channel: np.ndarray = in_track[:, 1]
        out_right_channel: np.ndarray = np.empty((0,0), dtype=np.int32)

    else:
        in_left_channel: np.ndarray = in_track
    in_track_dtype = in_left_channel.dtype

    # Add the audio for this part
    start = int(ch_audio.start * sample_rate)
    end = int(ch_audio.end * sample_rate)

    # Add silence for A/V sync
    if ch_audio.avsync > 0:
        samples_count = int(ch_audio.avsync * sample_rate)
        log.debug(f"\t  avsync: ({samples_count})")
        out_left_channel = np.append(
            out_left_channel,
            np.full(abs(samples_count), 0, dtype=in_track_dtype)
        )
        if channel_count > 1:
            out_right_channel = np.append(
            out_right_channel,
            np.full(abs(samples_count), 0, dtype=in_track_dtype)
        )

    # Concatenate segments
    for s in ch_audio.segments:
        start: int = int(s.start * sample_rate)
        end: int = int(s.end * sample_rate)

        tmp_left: np.ndarray = np.array(in_left_channel[start:end])
        if channel_count > 1:
            tmp_right: np.ndarray = np.array(in_right_channel[start:end])

        # Apply gain
        if s.gain:
            gain = 10**(s.gain/10.0)
            tmp_left = gain * np.array(tmp_left)
            if channel_count > 1:
                tmp_right = gain * np.array(tmp_right)
            log.debug(f"\t\t[{start}... {end}], gain={s.gain:.1f}dB ({gain:.02f})   ({end-start}")

        # No effect
        elif end - start > 0:
            log.debug(f"\t\t[{start} ... {end}]   ({end-start})")

        # Append segment
        if (end-start) > 0:
            out_left_channel = np.append(out_left_channel, tmp_left.astype(in_track.dtype))
            if channel_count > 1:
                out_right_channel = np.append(out_right_channel, tmp_right.astype(in_track.dtype))

        # Append silence
        if s.silence:
            samples_count = int(s.silence * sample_rate)
            log.debug(f"\t\tsilence: ({samples_count})")
            out_left_channel = np.append(
                out_left_channel,
                np.full(samples_count, 0, dtype=in_track_dtype)
            )
            if channel_count > 1:
                out_right_channel = np.append(
                    out_right_channel, np.full(samples_count, 0, dtype=in_track_dtype)
                )

    # Add a silence between 2 chapters
    if ch_audio.silence:
        samples_count = int(ch_audio.silence * sample_rate)
        log.debug(f"\tsilence: ({samples_count})")
        out_left_channel = np.append(out_left_channel, np.full(samples_count, 0, dtype=in_track_dtype))
        if channel_count > 1:
            out_right_channel = np.append(out_right_channel, np.full(samples_count, 0, dtype=in_track_dtype))

    log.debug(f"\t->{out_filepath}")

    # Create a stereo buffer (16bit)
    if channel_count > 1:
        out_track_stereo = np.ascontiguousarray(
            np.vstack((out_left_channel, out_right_channel)).transpose()
        )
    else:
        out_track_stereo = np.ascontiguousarray(
            np.vstack((out_left_channel.astype(np.int16),
            out_left_channel.astype(np.int16))).transpose())

    # Save audio file as wav
    log.debug(f"output audio track: {type(out_track_stereo)}, shape: {out_track_stereo.shape}")
    write_audio_file(
        filepath=out_filepath,
        stereo_channels=out_track_stereo,
        sample_rate=sample_rate * 1000
    )
