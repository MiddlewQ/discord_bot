import asyncio
from typing import Any

import discord

from src.owner_messages.owner_notifier import OwnerNotifier, merge_fields


class FakeOwner:
    def __init__(self):
        self.received: list[str | None] = []

    async def create_dm(self) -> "FakeOwner":
        return self

    async def history(self, limit: int):
        for message in ():  # an empty conversation
            yield message

    async def send(self, embed: discord.Embed) -> None:
        self.received.append(embed.title)


class FakeAppInfo:
    team = None

    def __init__(self, owner: FakeOwner):
        self.owner = owner


class FakeBot:
    user = None

    def __init__(self, owner: FakeOwner):
        self._info = FakeAppInfo(owner)

    async def application_info(self) -> FakeAppInfo:
        return self._info


def received_when(enabled: bool) -> list[str | None]:
    async def scenario():
        owner = FakeOwner()
        bot: Any = FakeBot(owner)
        notifier = OwnerNotifier(bot, enabled=enabled)
        await notifier.send(discord.Embed(title="Added"))
        await notifier.send_or_update(discord.Embed(title="Upgraded"))
        return owner.received

    return asyncio.run(scenario())


def test_the_owner_gets_messages_when_enabled():
    assert received_when(enabled=True) == ["Added", "Upgraded"]


def test_the_owner_gets_nothing_when_disabled():
    assert received_when(enabled=False) == []


def card(**fields: str) -> discord.Embed:
    embed = discord.Embed(title="Upgraded")
    for name, value in fields.items():
        embed.add_field(name=name, value=value)
    return embed


def fields_of(embed: discord.Embed) -> dict[str | None, str | None]:
    return {field.name: field.value for field in embed.fields}


def test_a_newer_value_replaces_the_old_one():
    assert fields_of(merge_fields(card(ytdlp="1 to 2"), card(ytdlp="2 to 3"))) == {"ytdlp": "2 to 3"}


def test_other_fields_of_the_old_card_are_kept():
    merged = merge_fields(card(ytdlp="1 to 2"), card(bot="5 to 6"))

    assert fields_of(merged) == {"bot": "5 to 6", "ytdlp": "1 to 2"}
