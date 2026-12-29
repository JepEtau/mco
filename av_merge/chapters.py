from pathlib import Path
from hytils import lightcyan, lightgreen
from parsers import (
    DB,
    ep_key,
    TaskName,
    get_frame_rate,
    DIRECTORIES,
    AUDIO_SETTINGS,
)
from utils.mco_utils import run_simple_command
from denc import frame_to_sexagesimal, ms_to_frame
from utils.tools import mkvmerge_exe
from utils.logger import main_logger as log



CHAPTER_NAMES: dict[str, tuple[str]] = {
    'en': [
        "Opening credits",
        "Previously...",
        "Episode",
        "To follow...",
        "Documentary",
        "End credits",
    ],
    'fr': [
        "Générique de début",
        "Précédemment...",
        "Episode",
        "A suivre...",
        "Documentaire",
        "Générique de fin",
    ],
}



def add_chapters(
    k_ep: str,
    task: TaskName,
    simulate:bool=False
) -> None:
    k_ep: str = ep_key(k_ep)
    fps = get_frame_rate()

    # Add chapters to the video file
    language = AUDIO_SETTINGS.language
    lang_str = "" if language == 'fr' or task=='final' else f"_{language}"
    suffix = "" if not task or task == 'final' else f"_{task}"

    cache_directory: Path = DB[k_ep]['cache_path']
    input_filepath = cache_directory / f"{k_ep}_no_chapters{suffix}{lang_str}.mkv"

    output_directory: Path = DIRECTORIES.outputs
    output_directory.mkdir(parents=True, exist_ok=True)
    final_filepath = output_directory / f"{k_ep}{suffix}{lang_str}.mkv"

    log.info(lightgreen(f"Add chapters:"), lightcyan(f"{k_ep}"))
    log.info(f"    Final file: {final_filepath}")

    # Create file for chapters
    chapters_filepath = cache_directory / "concat" / f"{k_ep}_chapters{lang_str}.txt"
    chapters_file = open(chapters_filepath, "w")

    index: str = 0
    count: str = 0

    chapters_file.write(f"CHAPTER0{index}=00:00:00.000\n")
    chapters_file.write(f"CHAPTER0{index}NAME={CHAPTER_NAMES[language][0]}\n")
    count += DB['g_debut']['audio']['count']

    k_ch = 'prec'
    if DB[k_ep]['audio'][k_ch]['duration'] > 0:
        index += 1
        chapters_file.write(f"CHAPTER0{index}={frame_to_sexagesimal(count, fps)}0\n")
        chapters_file.write(f"CHAPTER0{index}NAME={CHAPTER_NAMES[language][1]}\n")

        video_count = DB[k_ep]['video']['target'][k_ch]['avsync']
        video_count += DB[k_ep]['video']['target'][k_ch]['count']
        # video_count += ms_to_frame(db['g_debut']['audio'][chapter]['silence'], fps)
        count += video_count

    k_ch = 'episode'
    # print(f"{chapter}: {count}")
    index += 1
    chapters_file.write(f"CHAPTER0{index}={frame_to_sexagesimal(count, fps)}0\n")
    chapters_file.write(f"CHAPTER0{index}NAME={CHAPTER_NAMES[language][2]}\n")
    video_count = DB[k_ep]['video']['target'][k_ch]['avsync']
    video_count += DB[k_ep]['video']['target'][k_ch]['count']
    video_count += ms_to_frame(DB[k_ep]['audio'][k_ch]['silence'], fps)
    count += video_count

    k_ch = 'asuivre'
    # print(f"{chapter}: {count}")
    if DB[k_ep]['audio'][k_ch]['duration'] > 0:
        index += 1
        chapters_file.write(f"CHAPTER0{index}={frame_to_sexagesimal(count, fps)}0\n")
        chapters_file.write(f"CHAPTER0{index}NAME={CHAPTER_NAMES[language][3]}\n")

        audio_duration = DB[k_ep]['audio']['g_'+k_ch]['avsync']
        audio_duration += DB[k_ep]['audio']['g_'+k_ch]['duration']
        audio_duration += DB[k_ep]['audio'][k_ch]['duration']
        audio_duration += DB[k_ep]['audio'][k_ch]['silence']
        count += ms_to_frame(audio_duration, fps)

    k_ch = 'doc'
    # print(f"{chapter}: {count}")
    index += 1
    chapters_file.write(f"CHAPTER0{index}={frame_to_sexagesimal(count, fps)}0\n")
    chapters_file.write(f"CHAPTER0{index}NAME={CHAPTER_NAMES[language][4]}\n")

    audio_duration = DB[k_ep]['audio']['g_'+k_ch]['avsync']
    audio_duration += DB[k_ep]['audio']['g_'+k_ch]['duration']
    audio_duration += DB[k_ep]['audio'][k_ch]['duration']
    audio_duration += DB[k_ep]['audio'][k_ch]['silence']
    count += ms_to_frame(audio_duration, fps)

    index += 1
    k_ch = 'g_fin'
    # print(f"{chapter}: {count}")
    chapters_file.write(f"CHAPTER0{index}={frame_to_sexagesimal(count, fps)}0\n")
    chapters_file.write(f"CHAPTER0{index}NAME={CHAPTER_NAMES[language][5]}\n")

    chapters_file.close()

    mkvmerge_command: list[str] = [
        mkvmerge_exe,
        '--quiet',
        '--chapters', str(chapters_filepath),
        '--output', str(final_filepath),
        str(input_filepath)
    ]

    log.debug(' '.join(mkvmerge_command))
    if not simulate:
        run_simple_command(mkvmerge_command)


