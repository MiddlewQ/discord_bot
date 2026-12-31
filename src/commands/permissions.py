"""What Discord says a user may do. The rules that use it are in admission.py, which knows nothing of Discord."""

import discord
from discord.ext import commands


async def is_admin(ctx: commands.Context) -> bool:
    """Whether the user is the bot's owner, or may manage the channels or the server in Discord.

    For a command that only admins may use at all, put @commands.check(is_admin) above it.
    """
    # In a direct message the author is a User, who has no server permissions
    if isinstance(ctx.author, discord.Member):
        permissions = ctx.author.guild_permissions
        if permissions.manage_channels or permissions.manage_guild:
            return True

    return await ctx.bot.is_owner(ctx.author)
