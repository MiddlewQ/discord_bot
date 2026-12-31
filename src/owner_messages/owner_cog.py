import logging

import discord
from discord.ext import commands

import src.messages.texts as msg
from src.owner_messages.owner_notifier import OwnerNotifier
from src.player.playback_health import FAILED_SONGS_LIMIT
from src.version_history import VersionChange, is_bot_patch

logger = logging.getLogger(__name__)

# The colour says how much the owner needs to care, so red stays reserved for things that need fixing
COLOR_PROBLEM = discord.Color.red()
COLOR_INFO = discord.Color.blue()
COLOR_GAINED = discord.Color.green()
COLOR_LOST = discord.Color.light_grey()


class OwnerCog(commands.Cog):
    """Tells the bot's owner about the few events worth a direct message."""

    def __init__(self, notifier: OwnerNotifier):
        self._notifier = notifier

    # Our own event, sent by main.py when the bot or yt-dlp has a new version since the last start
    @commands.Cog.listener()
    async def on_upgraded(self, changes: list[VersionChange]) -> None:
        # Small fixes to the bot are only logged
        news = [change for change in changes if not is_bot_patch(change)]
        if not news:
            return

        card = discord.Embed(title=msg.OWNER_UPGRADED, color=COLOR_INFO, timestamp=discord.utils.utcnow())
        for change in news:
            card.add_field(
                name=change.name,
                value=msg.OWNER_VERSION_CHANGE.format(old=change.old, new=change.new),
                inline=False,
            )
        await self._notifier.send_or_update(card)

    # Discord outages and normal startups don't trigger these two, only really joining or leaving does
    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild) -> None:
        logger.info("Added to server '%s'", guild.name)
        await self._notifier.send(discord.Embed(
            title=msg.OWNER_SERVER_ADDED,
            description=discord.utils.escape_markdown(guild.name),
            color=COLOR_GAINED,
        ))

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        logger.info("Removed from server '%s'", guild.name)
        await self._notifier.send(discord.Embed(
            title=msg.OWNER_SERVER_REMOVED,
            description=discord.utils.escape_markdown(guild.name),
            color=COLOR_LOST,
        ))

    # Our own event, sent by MusicCog when several different songs in a row have failed
    @commands.Cog.listener()
    async def on_playback_broken(self) -> None:
        await self._notifier.send(discord.Embed(
            title=msg.OWNER_PLAYBACK_BROKEN,
            description=msg.OWNER_PLAYBACK_BROKEN_DETAILS.format(number=FAILED_SONGS_LIMIT),
            color=COLOR_PROBLEM,
        ))
