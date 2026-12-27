# discord_bot

A Discord music bot: users type commands like `!play`, the bot searches YouTube with yt-dlp and
streams the audio into a voice channel through FFmpeg. It runs in Docker on a Raspberry Pi; one
owner maintains it.

## Commands

```bash
uv sync                      # install dependencies
uv run python -m src.main    # run locally (needs .env, see .env.example)
uv run pytest                # tests
npx -y pyright src tests     # type check; keep it at 0 errors
```

On the Pi: `git pull && docker compose build && docker compose up -d`, logs with
`docker compose logs -f`.

Don't run the bot locally while the Pi runs it: both log in with the same token and every command
gets answered twice.

## Layout

Each folder answers one question. Put new code where its question fits.

- `src/cogs/`: what users can type, and which Discord events the bot reacts to. Commands and
  listeners only.
- `src/bot/`: how the bot does it on Discord. `admission.py` (who may run a command, and where),
  `playback.py` (yt-dlp into FFmpeg into voice), `track_resolver.py` (YouTube search),
  `owner_notifier.py` (direct messages to the bot's owner). May import discord and yt-dlp.
- `src/audio/`: what the bot does, ignoring Discord: Track, TrackQueue, VoiceSession,
  PlaybackHealth (can the bot play songs at all). Must not import discord or yt-dlp, which is what
  keeps it testable; it reaches the outside through the Protocols in `voice_session.py`,
  implemented in `bot/playback.py`.
- `src/utils/`: `message.py` (user-facing text), `queue_text.py` (rows of `!queue`), `logging_config.py`,
  `time_conversion.py`, `pagination.py` and `version_history.py` (what was upgraded since last start).

`!play` flows: `cogs/audio_cog.py` → `bot/admission.py` (may it run here?) → `bot/track_resolver.py`
(find the track) → `audio/voice_session.py` (queue and play it) → `bot/playback.py` (make Discord
play it).

One `VoiceSession` exists for the whole bot (on `AudioCog`), so it can only play in one server at a
time.

## Conventions

- **Commit subjects use lowercase prefixes**: `add:`, `update:`, `fix:`, `refactor:`, `chore:`.
  `chore:` commits get a subject only.
- **The bot's version is in `pyproject.toml`**. Raise the minor number (0.6.0 to 0.7.0) when a roadmap
  item is finished, which sends the owner a DM, and the patch number (0.6.0 to 0.6.1) for fixes in
  between, which is only logged. Run `uv lock` afterwards, and commit it as a `chore:` of its own.
- **User-facing text goes in `src/utils/message.py`**, filled in with `.format()`. Delete constants
  once nothing uses them.
- **Log lines are written where they are logged**, so the level and the text are seen together.
  Short, with no period at the end, and the user's name where it is known:
  - INFO: what happened ("viktor paused"), or a request the bot refused on purpose ("Rejected !pause
    from viktor: already paused").
  - WARNING: something broke, but the bot carries on. ERROR: the owner needs to look at it. Only these
    two say "failed".
  - DEBUG: details for finding out why something happened, as `name=value` where it fits.
- **Failure reasons are enums**, turned into text by a dict next to where they are shown:
  `REJECT_REPLIES` and `LOOKUP_REASONS` in the cog, `END_MESSAGES` in `playback.py`. Follow this for
  new failure cases.
- **Domain terms are explained in docstrings and comments** where they live. No GLOSSARY.md or
  ARCHITECTURE.md.
- **Tests cover the logic, not Discord**: plain pytest with hand-written fakes, no mocks.
  `src/audio/` fully; the pure parts of `src/bot/` (admission table, resolver with a fake yt-dlp,
  stream helpers). Cogs and the discord.py adapters are checked by hand in Discord.
- Prefer methods over functions nested inside functions, except where a callback needs to capture a
  few locals.

## Product rules

- **Quiet outside the session**: while connected, the bot only accepts commands from the session
  text channel and ignores others silently. Unknown commands get no reply either. `!help` is never
  locked.
- **Every audio command goes through `admit()` first**, and `VoiceSession.end()` is the only way a
  session ends.
- **Running commands hold the session's timeouts**, so the bot never leaves in the middle of one.
- **Failures are always told** ("Could not add …", "Could not play …"), and "Now playing" only
  appears once audio actually started.

## Known pitfalls

- **yt-dlp must stay current**, and needs Deno for YouTube. The Docker image has Deno and updates
  yt-dlp on every start; locally run `uv lock --upgrade-package yt-dlp && uv sync`.
- **Don't hand FFmpeg a YouTube URL**; keep the yt-dlp pipe in `playback.py` (see the comment there
  for why).
- **The Docker CMD must keep `exec`**, so Python receives SIGTERM and can leave voice on
  `docker compose stop`.
- **Dependencies live in two places**: `requirements.txt` (Docker, pip) and
  `pyproject.toml`/`uv.lock` (local, uv). Add new ones to both.
- **Logging starts when `main()` calls `setup_logging()`**, not on import, so tests write no log
  files. It writes to the relative path `logs/bot.log`, so run from the repo root. Each file gets its
  logger with `logging.getLogger(__name__)`.

## Roadmap

Planned features, their order and open questions are in `ROADMAP.md`. Read the item before starting
work on it.

- One session is for one roadmap item, however many commits it takes.
- At the start, suggest `/rename <item name>` to the owner.
- Don't touch `ROADMAP.md` while an item is part way done.
- When the item is finished, without being asked, mark it `(done)` in `ROADMAP.md` and point `Now`
  at the next item, as the last commit. Keep the item in the file, as the project's one history of
  finished features, but cut details that no longer matter so it doesn't bloat context.
