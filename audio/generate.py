import numpy as np
from pathlib import Path
import sys
from denc import (
    ms_to_frame,
    frame_to_ms,
)
from hytils import lightcyan, lightgreen, red
from parsers import (
    DB,
    AUDIO_SETTINGS,
    Chapter,
    get_frame_rate,
    ep_key,
    parsers_logger,
    main_chapter_keys,
)
from .extract import extract_audio_track
from .helpers import (
    read_audio,
    write_audio,
    get_output_filepath,
)


def generate_audio_track(
    episode: str | int | None = None,
    chapter: Chapter = None,
    force: bool = False,
) -> None:
    """Create an audio file for a specific episode. It will be merged
    with the video track of this episode (openening and end credits are excluded)
    """
    k, out_filepath = get_output_filepath(episode, chapter)

    fps = get_frame_rate()
    db_audio = DB[k]['audio']

    target_str: str = f"{k}:{chapter}" if episode and chapter else f"{k}"
    if out_filepath.exists() and not force:
        print(f"{lightcyan(target_str)}: audio track already exist: {out_filepath}")
        return

    # Use a specific function for opening and closing credits
    if k in ('g_debut', 'g_fin'):
        _generate_audio_track_g(
            k_ch=k,
            out_filepath=out_filepath,
            force=force,
        )

    else:
        parsers_logger.info(f"{episode}:{chapter}: Generate audio track")
        # Source
        k_ed, k_ep = db_audio['src']['k_ed'], ep_key(episode)
        parsers_logger.debug(f"extract audio from {k_ed}:{k_ep}")

        # Extract audio file if needed
        input_filepath = extract_audio_track(
            episode=k_ep,
            edition=k_ed,
            force=force
        )

        # Read the input audio file
        channel_count, sample_rate, in_track, duration = read_audio(
            input_filepath,
        )
        sample_rate = int(sample_rate / 1000)

        parsers_logger.debug(f"{k_ep}: generate audio, settings:")
        parsers_logger.debug(f" sample rate: {sample_rate}")
        parsers_logger.debug(f" in_track: {in_track}")
        parsers_logger.debug(f" duration: {duration}")
        parsers_logger.debug(f" channels: {channel_count}")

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
        for k in main_chapter_keys():
            if db_audio[k]['duration'] == 0:
                continue

            parsers_logger.debug(f"  {k}:")
            # Add silence for A/V sync
            if db_audio[k]['avsync'] > 0:
                samples_count = int(db_audio[k]['avsync'] * sample_rate)
                parsers_logger.debug(f"\t  avsync: {db_audio[k]['avsync']} -> {samples_count} (({ms_to_frame(samples_count/sample_rate, fps):.1f}f")
                out_left_channel = np.append(out_left_channel, np.full(abs(samples_count), 0, dtype=in_track_dtype))
                if channel_count > 1:
                    out_right_channel = np.append(out_right_channel, np.full(abs(samples_count), 0, dtype=in_track_dtype))

            # Concatenate segments
            for s in db_audio[k]['segments']:
                start = int(s['start'] * sample_rate)
                end = int(s['end'] * sample_rate)

                if 'k_ep' in s.keys():
                    # Import this segment from another episode
                    parsers_logger.debug("Generate_audio_track: import from other episode")
                    k_ep_src = s['k_ep']
                    tmp_filepath: Path = out_filepath.parent / f"{k_ep_src}_{k_ed}_audio.{ext}"
                    if not tmp_filepath.exists():
                        tmp_filepath = extract_audio_track(
                            episode=k_ep_src,
                            edition=k_ed,
                            force=force
                        )
                    parsers_logger.debug("\n    ".join([
                        f"sample rate: {sample_rate}",
                        f"in_track: {in_track}",
                        f"duration: {duration}",
                        f"channels: {channel_count}",
                    ]))

                    channel_count, sample_rate_src, in_track, duration = read_audio(tmp_filepath)
                    if channel_count > 1:
                        in_left_channel_tmp = in_track[:, 0]
                        in_right_channel_tmp = in_track[:, 1]
                    else:
                        in_left_channel_tmp = in_track

                    sample_rate_src = int(sample_rate_src / 1000)
                    start = int(s['start'] * sample_rate_src)
                    end = int(s['end'] * sample_rate_src)
                    parsers_logger.debug(" ".join([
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

                if 'silence' in s:
                    samples_count = frame_to_ms(ms_to_frame(int(s['silence'], fps), fps) * sample_rate)
                    parsers_logger.debug("\t\tsilence: %d ms" % (samples_count / sample_rate))
                    out_left_channel = np.append(out_left_channel, np.full(samples_count, 0, dtype=in_track_dtype))
                    if channel_count > 1:
                        out_right_channel = np.append(out_right_channel, np.full(samples_count, 0, dtype=in_track_dtype))
                else:
                    # Append segment
                    parsers_logger.debug("\t\t[%d ... %d] (%d) ([(%.1ff) ... (%.1ff)] (%.1ff))" % (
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
            if db_audio[k]['fadeout'] != 0:
                samples_count = int(db_audio[k]['fadeout'] * sample_rate)
                parsers_logger.debug("\t\tfadeout: alg:%s, %d (%.1ff)" % (
                    db_audio[k]['fade_alg'],
                    samples_count,
                    ms_to_frame(samples_count/sample_rate, fps)
                ))
                # https://www.hackaudio.com/digital-signal-processing/combining-signals/fade-inout/
                # https://github.com/spatialaudio/selected-topics-in-audio-signal-processing-exercises/blob/master/tools.py
                fade_curve = np.arange(samples_count) / samples_count

                if db_audio[k]['fade_alg'] == 'sin':
                    fade_curve = 1 - np.sin(fade_curve * np.pi / 2)
                elif db_audio[k]['fade_alg'] == 'cos':
                    fade_curve = 1 - ((1 - np.cos(fade_curve * np.pi)) / 2)
                else:
                    # logarithmic
                    fade_curve = np.power(0.1, fade_curve * 5)

                out_len = len(out_left_channel)
                parsers_logger.debug(f" out_len(L): {out_len}")
                parsers_logger.debug(f" out_len(R): {len(out_right_channel)}")
                out_left_channel[out_len - samples_count:] = out_left_channel[out_len - samples_count:] * fade_curve
                if channel_count > 1:
                    out_right_channel[out_len - samples_count:] = out_right_channel[out_len - samples_count:] * fade_curve

            # Add a silence between 2 chapters
            if db_audio[k]['silence'] != 0:
                # round to a number a frame
                samples_count = int(frame_to_ms(
                    ms_to_frame(int(db_audio[k]['silence']), fps) * sample_rate,
                    fps
                ))
                # note, patch 'count' set only for debug
                # db_audio[k]['silence'] = ms_to_frame(samples_count/sample_rate)
                parsers_logger.debug("\t\tsilence: %d (%.1ff)" % (
                    samples_count, ms_to_frame(samples_count/sample_rate, fps))
                )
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
            parsers_logger.debug(
                f"\t  total: {frame_count - frame_count_prev} frames (count={frame_count}, count_prev={frame_count_prev})"
            )
            frame_count_prev = frame_count


        parsers_logger.debug(f" ->{out_filepath}")

        if channel_count > 1:
            out_track_stereo = np.ascontiguousarray(np.vstack((out_left_channel, out_right_channel)).transpose())
        else:
            # Create a stereo buffer (16bit)
            out_track_stereo = np.ascontiguousarray(
                np.vstack(
                    (out_left_channel.astype(np.int16), out_left_channel.astype(np.int16))
                ).transpose()
            )

        write_audio(out_filepath, out_track_stereo, sample_rate=sample_rate*1000)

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
    if k_ch not in ('g_debut', 'g_fin'):
        sys.exit(red(f"Error: {__name__}: do not use this function for chapter {k_ch}"))

    parsers_logger.info(f"{k_ch}: Generate audio track")

    # Source
    ch_audio: dict = DB[k_ch]['audio']
    k_ed: str = ch_audio['src']['k_ed']
    k_ep: str = ch_audio['src']['k_ep']

    # Read audio file, extract audio file if needed
    in_filepath: str = extract_audio_track(
        episode=k_ep,
        chapter=k_ch,
        edition=k_ed,
        force=force
    )

    channel_count, sample_rate, in_track, duration = read_audio(in_filepath)
    sample_rate = int(sample_rate / 1000)

    parsers_logger.debug("\n".join([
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
    start = int(DB[k_ch]['audio']['start'] * sample_rate)
    end = int(DB[k_ch]['audio']['end'] * sample_rate)

    # Add silence for A/V sync
    if ch_audio['avsync'] > 0:
        samples_count = int(ch_audio['avsync'] * sample_rate)
        parsers_logger.debug(f"\t  avsync: ({samples_count})")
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
    for s in ch_audio['segments']:
        start: int = int(s['start'] * sample_rate)
        end: int = int(s['end'] * sample_rate)

        tmp_left: np.ndarray = np.array(in_left_channel[start:end])
        if channel_count > 1:
            tmp_right: np.ndarray = np.array(in_right_channel[start:end])

        # Apply gain
        if 'gain' in s.keys():
            gain = 10**(s['gain']/10.0)
            tmp_left = gain * np.array(tmp_left)
            if channel_count > 1:
                tmp_right = gain * np.array(tmp_right)
            parsers_logger.debug(f"\t\t[{start}... {end}], gain={s['gain']:.1f}dB ({gain:.02f})   ({end-start}")

        # No effect
        elif end - start > 0:
            parsers_logger.debug(f"\t\t[{start} ... {end}]   ({end-start})")

        # Append segment
        if (end-start) > 0:
            out_left_channel = np.append(out_left_channel, tmp_left.astype(in_track.dtype))
            if channel_count > 1:
                out_right_channel = np.append(out_right_channel, tmp_right.astype(in_track.dtype))

        # Append silence
        if 'silence' in s:
            samples_count = int(s['silence'] * sample_rate)
            parsers_logger.debug("\t\tsilence: (%d)" % (samples_count))
            out_left_channel = np.append(
                out_left_channel,
                np.full(samples_count, 0, dtype=in_track_dtype)
            )
            if channel_count > 1:
                out_right_channel = np.append(
                    out_right_channel, np.full(samples_count, 0, dtype=in_track_dtype)
                )

    # Add a silence between 2 chapters
    if 'silence' in ch_audio and ch_audio['silence'] != 0:
        samples_count = int(ch_audio['silence'] * sample_rate)
        parsers_logger.debug(f"\tsilence: ({samples_count})")
        out_left_channel = np.append(out_left_channel, np.full(samples_count, 0, dtype=in_track_dtype))
        if channel_count > 1:
            out_right_channel = np.append(out_right_channel, np.full(samples_count, 0, dtype=in_track_dtype))

    parsers_logger.debug(f"\t->{out_filepath}")

    # Create a stereo buffer (16bit)
    if channel_count > 1:
        out_track_stereo = np.ascontiguousarray(np.vstack((out_left_channel, out_right_channel)).transpose())
    else:
        out_track_stereo = np.ascontiguousarray(
            np.vstack((out_left_channel.astype(np.int16),
            out_left_channel.astype(np.int16))).transpose())

    # Save audio file as wav
    parsers_logger.debug(f"output audio track: {type(out_track_stereo)}, shape: {out_track_stereo.shape}")
    write_audio(
        filepath=out_filepath,
        stereo_channels=out_track_stereo,
        sample_rate=sample_rate * 1000
    )
