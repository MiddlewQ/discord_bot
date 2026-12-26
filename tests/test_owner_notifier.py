import discord

from src.bot.owner_notifier import merge_fields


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
