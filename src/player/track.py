from dataclasses import dataclass, field


@dataclass(frozen=True)
class Track:
    """One playable YouTube video, as found by a search or URL."""

    title: str        # "Unknown title" if yt-dlp gave none
    webpage_url: str  # page URL, not the address of the audio itself
    duration: int     # seconds, 0 if unknown
    thumbnail: str | None = None
    # What the search found out about the video, as JSON text for yt-dlp; only sources/ reads it.
    # Its links differ between searches, so it is left out when tracks are compared.
    stream_details: str | None = field(default=None, compare=False, repr=False)
