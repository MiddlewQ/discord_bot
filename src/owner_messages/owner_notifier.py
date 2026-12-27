import logging

import discord
from discord.ext import commands

logger = logging.getLogger(__name__)


def merge_fields(old: discord.Embed, new: discord.Embed) -> discord.Embed:
    """The new card, plus the fields of the old card that the new one doesn't have."""
    merged = new.copy()
    names = {field.name for field in new.fields}

    for field in old.fields:
        if field.name not in names:
            merged.add_field(name=field.name, value=field.value, inline=field.inline)

    return merged


class OwnerNotifier:
    """Sends direct messages to the bot's owner: the Discord account the bot is registered to."""

    def __init__(self, bot: commands.Bot, enabled: bool):
        self._bot = bot
        self._enabled = enabled  # False when OWNER_MESSAGES=off in .env

    async def send(self, card: discord.Embed) -> None:
        if not self._enabled:
            return

        try:
            owner = await self._find_owner()
            await owner.send(embed=card)
        # For example when the owner's privacy settings block direct messages
        except discord.HTTPException as error:
            logger.warning("Message to the owner failed: %s: %s", error, card.title)

    async def send_or_update(self, card: discord.Embed) -> None:
        """Send a card, or edit the newest message if that is a card with the same title.

        Discord doesn't notify about edits, so repeated news of the same kind stays quiet.
        """
        if not self._enabled:
            return

        try:
            owner = await self._find_owner()
            last_card_message = await self._newest_message_with_title(owner, card.title)

            if last_card_message is None:
                await owner.send(embed=card)
            else:
                await last_card_message.edit(embed=merge_fields(last_card_message.embeds[0], card))
        except discord.HTTPException as error:
            logger.warning("Message to the owner failed: %s: %s", error, card.title)

    async def _newest_message_with_title(self, owner: discord.User, title: str | None) -> discord.Message | None:
        """The newest message in the DM, if the bot wrote it and its card has this title."""
        channel = await owner.create_dm()

        async for message in channel.history(limit=1):
            if message.author == self._bot.user and message.embeds and message.embeds[0].title == title:
                return message

        return None

    async def _find_owner(self) -> discord.User:
        info = await self._bot.application_info()

        # A bot can be registered to a team instead of one person. Discord then gives the team's
        # owner as a team member, which can't be messaged, so look up the user behind it.
        if info.team is not None and info.team.owner_id is not None:
            return await self._bot.fetch_user(info.team.owner_id)

        return info.owner
