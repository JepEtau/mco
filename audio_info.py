from argparse import ArgumentParser
import logging
import signal
import sys
from hytils import lightcyan, red
from parsers import (
    parse_database,
    logger,
    DB,
    Chapter,
    ep_key,
    get_frame_rate,
)
from utils.mco_types import (
    ChapterAudio,
)


def main():
    # Arguments
    parser = ArgumentParser(description="returns audio durations for each chapter of each episode")

    parser.add_argument(
        "--debug",
        action="store_true",
        required=False,
        help="debug"
    )

    parser.add_argument(
        "--en",
        action="store_true",
        required=False,
        help="English version"
    )

    arguments = parser.parse_args()

    if arguments.debug:
        logger.addHandler(logging.StreamHandler(sys.stdout))
        logger.setLevel("DEBUG")


    prec: dict[str, dict[Chapter, str | int]] = {}
    asuivre: dict[str, dict[Chapter, str | int]] = {}
    g_doc: dict[str, dict[Chapter, str | int]] = {}
    for ep_no in range(1, 40):
        k_ep = ep_key(ep_no)
        parse_database(
            episode=k_ep,
            language='fr',
            avsync_stats=True
        )

        # prec
        ch_audio: ChapterAudio = DB[k_ep]['audio']['prec']
        if 'count' in ch_audio and ch_audio['count'] != 0:
            prec[k_ep] = {
                'avsync': ch_audio['avsync'],
                'count': int(ch_audio['duration'] * get_frame_rate() / 1000),
            }
            if ch_audio['count'] != prec[k_ep]['count']:
                raise ValueError(red(f"Error: {k_ep}: {ch_audio['count']} vs {prec[k_ep]['count']}"))

            if ch_audio['avsync'] != 0:
                raise ValueError(red(f"Error: {k_ep}: avsync!=0 ({ch_audio['avsync']})"))

        # A suivre
        ch_audio: ChapterAudio = DB[k_ep]['audio']['asuivre']
        if 'count' in ch_audio and ch_audio['count'] != 0:
            asuivre[k_ep] = {
                'avsync': ch_audio['avsync'],
                'count': int(ch_audio['duration'] * get_frame_rate() / 1000),
            }
            if ch_audio['count'] != asuivre[k_ep]['count']:
                raise ValueError(red(f"Error: {k_ep}: {ch_audio['count']} vs {prec[k_ep]['count']}"))

            if ch_audio['avsync'] != 0:
                raise ValueError(red(f"Error: {k_ep}: avsync!=0 ({ch_audio['avsync']})"))


        # A suivre
        ch_audio: ChapterAudio = DB[k_ep]['audio']['g_doc']
        if 'count' in ch_audio and ch_audio['count'] != 0:
            g_doc[k_ep] = {
                'avsync': ch_audio['avsync'],
                'count': int(ch_audio['duration'] * get_frame_rate() / 1000),
            }


    print(lightcyan("prec"))
    for k, v in prec.items():
        print(f"{k}\t{v['count']}")

    print(lightcyan("\nasuivre"))
    for k, v in asuivre.items():
        print(f"{k}\t{v['count']}")


    print(lightcyan("\ng_doc"))
    for k, v in g_doc.items():
        print(f"{k}\t{v['count']}")
    g_doc_max = max(list([v['count'] for v in g_doc.values()]))
    print(f"-> {g_doc_max}")

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
