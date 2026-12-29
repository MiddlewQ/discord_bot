import asyncio
import logging
import os
import signal
import sys
from importlib.metadata import version

import discord
from discord.ext import commands

from dotenv import load_dotenv

from src.commands.help_cog import HelpCog
from src.commands.music_cog import MusicCog
from src.owner_messages.owner_cog import OwnerCog
from src.owner_messages.owner_notifier import OwnerNotifier

from src.logging_config import setup_logging
from src.version_history import BOT_NAME, read_bot_version, record_versions

# Not __name__: this file runs with python -m, which makes its __name__ "__main__"
logger = logging.getLogger("src.main")


async def run_bot(prefix, token, owner_messages: bool):
    intents = discord.Intents.default()
    intents.message_content = True

    bot = commands.Bot(command_prefix=prefix, intents=intents)
    bot.remove_command("help")

    # Replaces discord.py's default handler, which logs every typo as an ERROR with a traceback
    @bot.event
    async def on_command_error(ctx: commands.Context, error: commands.CommandError) -> None:
        channel = getattr(ctx.channel, "name", "a direct message")

        if isinstance(error, commands.CommandNotFound):
            logger.info("Rejected unknown command from %s in '%s': '%s'", ctx.author.name, channel, ctx.message.content)
            return

        # Commands in direct messages, and !testsongs from someone who is not the owner
        if isinstance(error, commands.CheckFailure):
            logger.info("Rejected !%s from %s in '%s': not allowed", ctx.command, ctx.author.name, channel)
            return

        cause = error.original if isinstance(error, commands.CommandInvokeError) else error
        logger.error("!%s from %s failed", ctx.command, ctx.author.name, exc_info=cause)

    # discord.py waits for this before running the command, so the log shows the command before its result
    @bot.before_invoke
    async def log_command(ctx: commands.Context) -> None:
        logger.info("%s typed !%s in '%s'", ctx.author.name, ctx.command, ctx.channel)

    # Also runs after reconnects, but then the versions are already saved and nothing is announced
    @bot.listen("on_ready")
    async def announce_upgrades() -> None:
        changes = record_versions({BOT_NAME: read_bot_version(), "yt-dlp": version("yt-dlp")})
        if not changes:
            return

        logger.info("Upgraded: %s", ", ".join(f"{change.name} {change.old} -> {change.new}" for change in changes))
        # dispatch() sends out an event of our own, which OwnerCog listens for as on_upgraded
        bot.dispatch("upgraded", changes)

    # Ctrl+C and Docker's stop signal both close the bot cleanly: leave voice, then disconnect
    loop = asyncio.get_running_loop()
    shutdown_tasks: set[asyncio.Task] = set()  # asyncio only keeps weak references to tasks

    def on_signal(sig: signal.Signals) -> None:
        task = asyncio.create_task(shutdown(bot, sig))
        shutdown_tasks.add(task)
        task.add_done_callback(shutdown_tasks.discard)

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, on_signal, sig)

    async with bot:

        await bot.add_cog(HelpCog(bot))
        logger.info("HelpCog added to the bot")

        await bot.add_cog(MusicCog(bot))
        logger.info("MusicCog added to the bot")

        await bot.add_cog(OwnerCog(OwnerNotifier(bot, enabled=owner_messages)))
        logger.info("OwnerCog added to the bot, messages to the owner: %s", "on" if owner_messages else "off")
        
        await bot.start(token)

async def shutdown(bot: commands.Bot, sig: signal.Signals) -> None:
    if bot.is_closed():
        return

    logger.info("Received %s, shutting down", sig.name)
    await bot.close()


async def main():
    load_dotenv()
    setup_logging(os.getenv("LOG_LEVEL") or "DEBUG")

    token = os.getenv("DISCORD_TOKEN")
    prefix = os.getenv("COMMAND_PREFIX")
    owner_messages = (os.getenv("OWNER_MESSAGES") or "on").strip().lower() != "off"
    
    if prefix is None:
        print("No prefix found in environment file.", file=sys.stderr)
        sys.exit(1)
        
    if token is None:
        print("No discord bot token provided.", file=sys.stderr)
        sys.exit(1)

    await run_bot(prefix, token, owner_messages)
    logger.info("Bot shut down")

if __name__ == "__main__":
    asyncio.run(main())
