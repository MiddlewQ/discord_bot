from discord.utils import escape_markdown

import src.messages.texts as msg
from src.messages.time_conversion import format_track_length
from src.player.track import Track
from src.player.track_queue import QueuedTrack

# Long enough for most titles, short enough to stay on one line beside the thumbnail on a computer
MAX_TITLE_LENGTH = 45

# The "Started playing" line has room for about this many characters of title and name together on
# a computer. It is an estimate, because letters differ in width: "W" takes more room than "i"
STARTED_LINE_ROOM = 38
MAX_NAME_LENGTH = 15
# The "was skipped" line has fewer words around the title, so more of the title fits
SKIPPED_LINE_ROOM = 50
# The vote line also shows the votes and the number, and its bold title is a little wider
VOTE_LINE_ROOM = 38


def shorten(text: str, max_length: int) -> str:
    """Cut a long text so it ends in "…" and is at most max_length characters."""
    if len(text) <= max_length:
        return text
    return text[:max_length - 1].rstrip() + "…"


def format_queue_line(queued: QueuedTrack) -> str:
    """One row of !queue. Shortens before escaping, so a cut can't split an escaped character."""
    return msg.QUEUE_LINE.format(
        number=queued.number,
        title=escape_markdown(shorten(queued.track.title, MAX_TITLE_LENGTH)),
        length=format_track_length(queued.track.duration),
    )


def format_started_line(queued: QueuedTrack) -> str:
    """The line posted when a queued track starts. The title gets the room the name leaves over."""
    name = shorten(queued.added_by.name, MAX_NAME_LENGTH)
    title = shorten(queued.track.title, STARTED_LINE_ROOM - len(name))
    return msg.TRACK_STARTED.format(
        title=escape_markdown(title),
        webpage_url=queued.track.webpage_url,
        name=escape_markdown(name),
    )


def format_skipped_line(track: Track) -> str:
    """The reply when a track is skipped."""
    return msg.SKIP_TRACK.format(
        title=escape_markdown(shorten(track.title, SKIPPED_LINE_ROOM)),
        webpage_url=track.webpage_url,
    )


def format_vote_line(queued: QueuedTrack, votes: int, needed: int) -> str:
    """The reply when a vote to remove a track is counted. The number is what the next person has to type."""
    return msg.REMOVE_VOTED.format(
        votes=votes,
        needed=needed,
        number=queued.number,
        title=escape_markdown(shorten(queued.track.title, VOTE_LINE_ROOM)),
    )
