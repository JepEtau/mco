from denc import (
    MediaStream,
    VideoCodec,
    open as open_media,
)
from parsers import VideoSettings
from .mco_types import Scene



def extract_media_info_mco(media_filepath: str) -> MediaStream:
    try:
        media_info: MediaStream = open_media(media_filepath)
    except:
        return None

    # Patch metadata
    #   to remove "comment_" when the codec is DNxHD/DNxHR
    metadata: dict[str, str] = media_info.video.metadata
    for k in list(metadata.keys()).copy():
        k_lower = k.lower()
        if k_lower.startswith('comment_'):
            metadata[k_lower.replace("comment_", "")] = metadata[k]
        else:
            metadata[k_lower] = metadata[k]
        del metadata[k]

    return media_info



def ffmpeg_metadata(scene: Scene) -> list[str]:
    """Returns a list of params to be added to the FFmpeg
    command line"""
    has_effects: bool = (
        'effects' in scene.keys()
        and scene['effects'].has_effects()
    )
    vsettings: VideoSettings = scene['task'].video_settings

    metadata: list[str] = []
    if vsettings.codec == VideoCodec.DNXHR:
        metadata.extend(["-map_metadata", "-1"])
        if len(vsettings.metadata.keys()):
            for k, v in vsettings.metadata.items():
                if not k.startswith("comment_"):
                    k = f"comment_{k}"
                metadata.extend(["-metadata", f"{k}={v}"])

    else:
        if not has_effects:
            metadata.extend(["-map_metadata", "-1"])

        if len(vsettings.metadata.keys()):
            metadata.extend(["-movflags", "use_metadata_tags"])
            for k, v in vsettings.metadata.items():
                if k.startswith("comment_"):
                    k = k.replace("comment_", "")
                metadata.extend(["-metadata:s:v:0", f"{k}={v}"])
    return metadata

