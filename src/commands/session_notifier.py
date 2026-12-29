import logging

import discord
from discord.ext import commands

import src.messages as msg
from src.player.player_session import EndReason
from src.player.track import Track
from src.player.track_queue import QueuedTrack

logger = logging.getLogger(__name__)

END_MESSAGES = {
    EndReason.NO_HUMANS: msg.TIMEOUT_NO_HUMANS,
    EndReason.IDLE: msg.TIMEOUT_IDLE,
    EndReason.PAUSED: msg.TIMEOUT_PAUSED,
    EndReason.STOPPED: msg.STOP_BY_USER,
    EndReason.DISCONNECTED: msg.DISCONNECTED_FROM_VOICE,
    EndReason.SHUTDOWN: msg.SHUTTING_DOWN,
}


class DiscordSessionNotifier:
    """SessionNotifier that posts session messages to the session text channel."""

    def __init__(self, bot: commands.Bot):
        self._bot = bot

    async def track_started(self, queued: QueuedTrack, text_channel_id: int | None) -> None:
        # silent: this comes with every song from the queue, so it should not notify anyone
        await self._send(text_channel_id, msg.TRACK_STARTED.format(
            title=discord.utils.escape_markdown(queued.track.title),
            webpage_url=queued.track.webpage_url,
            name=discord.utils.escape_markdown(queued.added_by.name),
        ), silent=True)

    async def track_failed(self, track: Track, reason: str | None, text_channel_id: int | None) -> None:
        await self._send(text_channel_id, msg.FAIL_PLAYBACK.format(
            title=discord.utils.escape_markdown(track.title),
            reason=reason or msg.PLAYBACK_FAIL_UNKNOWN,
        ))

    async def session_ended(self, reason: EndReason, text_channel_id: int | None) -> None:
        await self._send(text_channel_id, END_MESSAGES[reason])

    async def _send(self, text_channel_id: int | None, message: str, silent: bool = False) -> None:
        if text_channel_id is None:
            return

        channel = self._bot.get_channel(text_channel_id)

        if not isinstance(channel, discord.abc.Messageable):
            logger.warning("Session text channel %s not found, message not sent: %s", text_channel_id, message)
            return

        await channel.send(embed=discord.Embed(description=message), silent=silent)
