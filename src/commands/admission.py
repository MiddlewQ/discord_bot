"""Who may run a command, and where. Only the rules: no discord, so they can be tested as a table."""

from dataclasses import dataclass
from enum import StrEnum, auto

from src.player.player_session import PlaybackState

# How many people must ask for it before a track that none of them added is removed
REMOVE_VOTES = 2


class Needs(StrEnum):
    SESSION_CHANNEL = auto()  # queue, playing, status: only the text channel rule
    SAME_VOICE = auto()       # pause, resume, skip, remove, clear: user and bot in one voice channel
    CAN_STOP = auto()         # stop: like SAME_VOICE, but allowed from anywhere when nobody is listening
    CAN_CONNECT = auto()      # join, play, multiplay: the bot may connect or move to the user


class Reject(StrEnum):
    WRONG_TEXT_CHANNEL = auto()
    USER_NOT_IN_VOICE = auto()
    BOT_NOT_IN_VOICE = auto()
    BOT_IN_OTHER_CHANNEL = auto()
    BOT_BUSY_ELSEWHERE = auto()


@dataclass(frozen=True)
class CommandRequest:
    """Everything the rules need to know about one command; new rules add fields here."""

    needs: Needs
    author_id: int
    text_channel_id: int
    user_voice_channel_id: int | None
    bot_voice_channel_id: int | None
    session_state: PlaybackState
    session_text_channel_id: int | None
    listeners: int  # people in the bot's voice channel, not counting bots


def check(request: CommandRequest) -> Reject | None:
    """Why the command may not run, or None if it may."""
    connected = request.session_state != PlaybackState.DISCONNECTED
    busy = request.session_state in (PlaybackState.STARTING, PlaybackState.PLAYING, PlaybackState.PAUSED)

    # Stopping a bot that plays to nobody bothers no one, so not even the text channel matters.
    # The bot's voice channel is only known in the server it plays in, so other servers can't stop it.
    if request.needs == Needs.CAN_STOP and request.bot_voice_channel_id is not None and request.listeners == 0:
        return None

    # The session text channel is locked while connected; a disconnected bot takes commands anywhere
    if (
        connected
        and request.session_text_channel_id is not None
        and request.text_channel_id != request.session_text_channel_id
    ):
        return Reject.WRONG_TEXT_CHANNEL

    if request.needs == Needs.SESSION_CHANNEL:
        return None

    if request.needs in (Needs.SAME_VOICE, Needs.CAN_STOP):
        if not connected or request.bot_voice_channel_id is None:
            return Reject.BOT_NOT_IN_VOICE
        if request.user_voice_channel_id is None:
            return Reject.USER_NOT_IN_VOICE
        if request.user_voice_channel_id != request.bot_voice_channel_id:
            return Reject.BOT_IN_OTHER_CHANNEL
        return None

    # CAN_CONNECT: an idle bot in another channel moves to the user, a busy one doesn't
    if request.user_voice_channel_id is None:
        return Reject.USER_NOT_IN_VOICE
    if busy and request.bot_voice_channel_id is None:
        return Reject.BOT_NOT_IN_VOICE
    if busy and request.user_voice_channel_id != request.bot_voice_channel_id:
        return Reject.BOT_BUSY_ELSEWHERE
    return None


def may_remove_alone(author_id: int, added_by_id: int, is_admin: bool) -> bool:
    """Whether someone may remove a waiting track without votes: their own, or any track if they are an admin.

    Not part of check(), which runs before the command has worked out which track is meant.
    """
    return is_admin or author_id == added_by_id
