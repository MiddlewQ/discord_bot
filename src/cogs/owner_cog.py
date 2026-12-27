import logging
from importlib.metadata import version

import discord
from discord.ext import commands

import src.utils.message as msg
from src.audio.playback_health import FAILED_SONGS_LIMIT
from src.bot.owner_notifier import OwnerNotifier
from src.utils.version_history import BOT_NAME, is_bot_patch, read_bot_version, record_versions

logger = logging.getLogger(__name__)


class OwnerCog(commands.Cog):
    """Tells the bot's owner about the few events worth a direct message."""

    def __init__(self, notifier: OwnerNotifier):
        self._notifier = notifier

    # Also runs after reconnects, but then the versions are already saved and nothing is sent
    @commands.Cog.listener()
    async def on_ready(self) -> None:
        changes = record_versions({BOT_NAME: read_bot_version(), "yt-dlp": version("yt-dlp")})
        if not changes:
            return

        logger.info("Upgraded: %s", ", ".join(f"{change.name} {change.old} -> {change.new}" for change in changes))

        # Small fixes to the bot are only logged
        news = [change for change in changes if not is_bot_patch(change)]
        if not news:
            return

        card = discord.Embed(title=msg.OWNER_UPGRADED, color=discord.Color.blue(), timestamp=discord.utils.utcnow())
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
        await self._notifier.send(msg.OWNER_SERVER_ADDED.format(server=discord.utils.escape_markdown(guild.name)))

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        logger.info("Removed from server '%s'", guild.name)
        await self._notifier.send(msg.OWNER_SERVER_REMOVED.format(server=discord.utils.escape_markdown(guild.name)))

    # Our own event, sent by AudioCog when several different songs in a row have failed
    @commands.Cog.listener()
    async def on_playback_broken(self) -> None:
        await self._notifier.send(msg.OWNER_PLAYBACK_BROKEN.format(number=FAILED_SONGS_LIMIT))
