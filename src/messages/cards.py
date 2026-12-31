"""The larger messages: song cards, the !queue list and !status. Given the facts, they never ask the player for them."""

from collections.abc import Sequence

import discord

import src.messages.texts as msg
from src.messages.pagination import LinePaginationView
from src.messages.queue_text import format_queue_line
from src.messages.time_conversion import format_track_length, format_wait
from src.player.track import Track
from src.player.track_queue import QueuedTrack

QUEUE_TRACKS_PER_PAGE = 10


def now_playing_card(
    track: Track, number: int, requester: discord.Member, bot_user: discord.ClientUser | None,
) -> discord.Embed:
    """Posted when a requested track starts right away."""
    return _song_card("Now playing", track, number, requester, bot_user)


def queued_card(
    track: Track,
    number: int,
    songs_ahead: int,
    wait_seconds: int,
    requester: discord.Member,
    bot_user: discord.ClientUser | None,
) -> discord.Embed:
    """Posted when a track is queued behind others. songs_ahead leaves out the one playing now."""
    return _song_card(queued_card_header(songs_ahead), track, number, requester, bot_user, wait_seconds)


def queued_card_header(songs_ahead: int) -> str:
    if songs_ahead == 0:
        return msg.CARD_ADDED_UP_NEXT
    return msg.CARD_ADDED_ONE_AHEAD if songs_ahead == 1 else msg.CARD_ADDED_MANY_AHEAD.format(ahead=songs_ahead)


def _song_card(
    header: str,
    track: Track,
    number: int,
    requester: discord.Member,
    bot_user: discord.ClientUser | None,
    wait_seconds: int | None = None,
) -> discord.Embed:
    card = discord.Embed(title=track.title, url=track.webpage_url, color=discord.Color.blue())
    card.set_author(name=header, icon_url=bot_user.display_avatar.url if bot_user is not None else None)

    card.add_field(name="Length", value=format_track_length(track.duration), inline=True)
    if wait_seconds is not None:
        card.add_field(name="Starts in", value=format_wait(wait_seconds), inline=True)
    # The only "#" on the card, so nobody mistakes the place in line for the number !remove needs
    card.add_field(name=msg.CARD_NUMBER, value=f"#{number}", inline=True)

    if track.thumbnail:
        card.set_thumbnail(url=track.thumbnail)
    card.set_footer(text=f"requested by {str(requester).capitalize()}", icon_url=requester.display_avatar.url)
    return card


def text_with_picture(text: str, track: Track) -> discord.Embed:
    """A short text beside the track's picture, if it has one."""
    card = discord.Embed(description=text)
    if track.thumbnail:
        card.set_thumbnail(url=track.thumbnail)
    return card


def queue_list(
    channel_name: str, current: QueuedTrack | None, upcoming: Sequence[QueuedTrack], total_seconds: int,
) -> LinePaginationView:
    """The !queue list: the current track on every page, and the waiting tracks spread over the pages."""
    if current is not None:
        description = msg.QUEUE_CURRENT.format(
            number=current.number,
            title=discord.utils.escape_markdown(current.track.title),
            webpage_url=current.track.webpage_url,
            length=format_track_length(current.track.duration),
        )
    else:
        description = msg.QUEUE_NOTHING_PLAYING

    if upcoming:
        description += msg.QUEUE_UP_NEXT

    return LinePaginationView(
        data={
            "thumbnail": current.track.thumbnail if current is not None else None,
            "fields": [format_queue_line(queued) for queued in upcoming],
            "summary": msg.QUEUE_SUMMARY.format(
                tracks=len(upcoming) + (1 if current is not None else 0),
                total=format_wait(total_seconds),
            ),
        },
        title=msg.QUEUE_STATUS.format(channel_name=channel_name),
        description=description,
        timeout=None,
        sep=QUEUE_TRACKS_PER_PAGE,
    )


def status_card(
    *,
    is_playing: bool,
    is_paused: bool,
    current: Track | None,
    upcoming: Sequence[Track],
    total_seconds: int,
    voice_channel: str | None,
    text_channel: str | None,
) -> discord.Embed:
    return discord.Embed(
        title=":gear: Bot Status :gear:",
        description=(
            f"Playing: {is_playing}\n"
            f"Paused: {is_paused}\n"
            f"Current Track: {current.title if current is not None else None}\n"
            f"Queue: {', '.join(track.title for track in upcoming)}\n"
            f"Queue Duration: {total_seconds}\n"
            f"Voice Channel: {voice_channel}\n"
            f"Text Channel: {text_channel}"
        ),
        color=discord.Color.blue(),
    )
