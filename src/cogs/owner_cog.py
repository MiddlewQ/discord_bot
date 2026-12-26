import logging

import discord
from discord.ext import commands

import src.utils.message as msg
from src.audio.playback_health import FAILED_SONGS_LIMIT
from src.bot.owner_notifier import OwnerNotifier

logger = logging.getLogger(__name__)


class OwnerCog(commands.Cog):
    """Tells the bot's owner about the few events worth a direct message."""

    def __init__(self, notifier: OwnerNotifier):
        self._notifier = notifier

    # Discord outages and normal startups don't trigger these two, only really joining or leaving does
    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild) -> None:
        logger.info("Added to server '%s'", guild.name)
        await self._notifier.send(msg.OWNER_SERVER_ADDED.format(server=discord.utils.escape_markdown(guild.name)))

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        logger.info("Removed from server '%s'", guild.name)
        await self._notifier.send(msg.OWNER_SERVER_REMOVED.format(server=discord.utils.escape_markdown(guild.name)))

    # Our own event, sent by AudioCog when several different songs in a row have failed
    @commands.Cog.listener()
    async def on_playback_broken(self) -> None:
        await self._notifier.send(msg.OWNER_PLAYBACK_BROKEN.format(number=FAILED_SONGS_LIMIT))
