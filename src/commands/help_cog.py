import logging

import discord
from discord.ext import commands

import src.messages.texts as msg
from src.messages.pagination import PaginationView

logger = logging.getLogger(__name__)

class HelpCog(commands.Cog):
    def __init__(self, bot):
        self.bot: commands.Bot = bot
        self.text_channel_list = []
        self.command_order = ['join', 'play', 'playing', 'multiplay', 'queue', 'pause', 'resume', 'skip', 'help', 'remove', 'forceremove', 'clear', 'clearmine', 'stop'] # used for ordering the help command

    @commands.Cog.listener()
    async def on_ready(self):
        bot_user = self.bot.user

        if bot_user is None:
            logger.warning("Bot is ready but self.bot.user is None")
            return
                
        logger.info("Logged in as %s (ID: %s)", bot_user, bot_user.id)
        
        
    async def show_command_help(self, ctx, command: str):
        cmd = self.bot.get_command(command)
        
        if not cmd:
            await ctx.send(embed=discord.Embed(title=":gear: Error", description="Command not found.", color=discord.Color.blue()))
            logger.info("Rejected !help from %s: no command named '%s'", ctx.author.name, command)
            return

        embed = discord.Embed(
            title=f"⚙️ {cmd.name.capitalize()}",
            description=cmd.help,
            color=discord.Color.blue()
        )
        embed.add_field(name="Usage", value=cmd.usage, inline=True)
        embed.add_field(name="Shortcut", value=", ".join(cmd.aliases) if cmd.aliases else "", inline=True)
        await ctx.send(embed=embed)

    @commands.command(name="ping")
    async def test_response_to_bot(self, ctx):
        await ctx.send("pong")
    
    @commands.command(name="help", aliases=["h"], help=msg.HELP_MESSAGES["help"], usage=msg.HELP_USAGES["help"])
    async def help(self, ctx, *, command:str | None = None):
        if command:
            await self.show_command_help(ctx, command=command)
            return
        
        data = {"fields": []}

        for command_name in self.command_order:
            cmd = self.bot.get_command(command_name)

            if cmd is None:
                continue

            data["fields"].append({
            "label": cmd.name,
            "item": cmd.help or "No help text available.",
            })

        pagination_view = PaginationView(
            data=data,
            title="📠 General Commands",
            description=(
                "Type `!<command>` to run any of the following commands.\n"
                "More detailed help can be found by typing `!help <command>`."
            ),
            timeout=None,
        )

        await pagination_view.send(ctx)
