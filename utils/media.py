import denc
from denc import (
    MediaStream
)

# Specific to MCO
def extract_media_info_mco(media_filepath: str) -> MediaStream | None:
    try:
        media_info: MediaStream = denc.open(media_filepath)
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


