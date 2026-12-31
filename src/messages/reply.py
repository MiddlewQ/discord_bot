import discord
from discord.ext import commands


async def reply(ctx: commands.Context, text: str, silent: bool = False) -> None:
    """Answer a command with a short text. silent: nobody gets a notification for it."""
    await ctx.send(embed=discord.Embed(description=text), silent=silent)
