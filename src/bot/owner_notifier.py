import logging

import discord
from discord.ext import commands

logger = logging.getLogger(__name__)


class OwnerNotifier:
    """Sends direct messages to the bot's owner: the Discord account the bot is registered to."""

    def __init__(self, bot: commands.Bot):
        self._bot = bot

    async def send(self, message: str) -> None:
        try:
            owner = await self._find_owner()
            await owner.send(embed=discord.Embed(description=message))
        # For example when the owner's privacy settings block direct messages
        except discord.HTTPException as error:
            logger.warning("Message to the owner failed: %s: %s", error, message)

    async def _find_owner(self) -> discord.User:
        info = await self._bot.application_info()

        # A bot can be registered to a team instead of one person. Discord then gives the team's
        # owner as a team member, which can't be messaged, so look up the user behind it.
        if info.team is not None and info.team.owner_id is not None:
            return await self._bot.fetch_user(info.team.owner_id)

        return info.owner
