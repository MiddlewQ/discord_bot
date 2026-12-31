# Roadmap

Planned features for the bot, in rough order. Each item should be built in small steps, one kind of
change per commit. Read an item's open questions before starting it, and settle them with the owner
first.

Update `Now` and mark an item `(done)` only once it is finished. Done items stay here, cut down to
what is still useful to know.

## Now

Item 10, Slimmer music cog, not started.

## 1. Stable track numbers (done)

Positions shift as tracks play, which made `!remove` unreliable. Every track now keeps one number
until it has played, and `!queue` and `!remove` use it.

- Numbers restart at 1 for each new session; `!clear` does not reset them.
- The number is the only `#` on the cards, so nobody uses the place in line with `!remove` by
  mistake. The place in line is shown in the header instead (up next, X songs ahead).
- `!remove <number>` on the current track acts like `!skip`.

## 2. Queue view redesign (done)

`!queue` is now one compact text list, 10 tracks per page, with one `#number` per row. The current
track stays on every page with its number, and buttons only appear when there is more than one page.

## 3. Logging cleanup (done)

Everything goes to one file, `logs/bot.log`, which survives restarts. The console shows INFO and up.
Log texts are short and written where they are logged; `CLAUDE.md` says when to use each level.

- DEBUG explains timeout decisions, what was searched and picked, the yt-dlp command, and how long
  searches and streams took to start. `LOG_LEVEL=INFO` in `.env` turns it off.
- Each file keeps its own `logging.getLogger(__name__)`, so every line shows where it came from.

## 4. Keep the owner informed (done)

The bot now sends its owner a Discord DM when something important happens, so problems are noticed
without reading the log. The colour shows how much it matters:

- Red: the bot cannot play songs.
- Blue: the bot or yt-dlp was upgraded.
- Green and grey: the bot was added to or removed from a server.

DMs are kept rare so they are worth reading. One bad song, a wrong link, a restart or a small fix is
only logged. `OWNER_MESSAGES=off` turns the DMs off.

## 5. Clearer folders (done)

The folders are now named after what the bot does: `commands/`, `sources/`, `player/`, `voice/` and
`owner_messages/`. `CLAUDE.md` says what belongs in each.

- There is no `utils/`: a helper sits next to the code that uses it, or directly in `src/` if several
  folders do.
- `sources/audio_stream.py` hands `voice/` the running yt-dlp process. A class around it can wait until
  item 15.
- `DiscordSessionNotifier` is in `commands/` for now, and moves on in item 10.
- `main.py` checks for new versions and announces an upgrade with an event, so `owner_messages/` only
  tells.

## 6. Show what is playing (done)

A song that waited in the queue used to start without any message. The bot now posts one line when it
starts, like "Started playing Dua Lipa - Houdini · added by viktor".

- A song that `!play` starts right away only gets its "Now playing" card.
- Old lines stay in the chat. Deleting them was tried and dropped: it took a lot of code for little use.
- It is a silent message, so nobody gets a notification for every song.
- Long titles and names are cut to fit one line on a computer. On a phone they may take two.
- The artist is not shown separately. It is usually in the title, and yt-dlp only knows it for some
  videos.

## 7. Test command (done)

Testing in Discord was slow, because every song has to be searched and started. `!testsongs` adds 3
made-up songs of 20 seconds that start right away: tones from FFmpeg, a different one for each song.

- They go through the real queue and player, so `!skip`, `!queue`, `!clear` and the messages behave as
  usual. One has a very long title, to see how messages wrap.
- Only the bot's owner can use it, and the `!help` list leaves it out.
- Changes to searching or streaming still need a test with a real song.

## 8. Faster starts (done)

yt-dlp looked up every video twice, once to search and once to play it. The search's details now stay
with the track and are used to play it. On a computer, a first song starts in about 10 seconds instead
of 14. After a skip the next song starts in about 1 second instead of 9, on the Pi 5 too.

- The audio links in the details work for 6 hours. If the search is more than 4 hours old, or YouTube
  refuses the links, the video is looked up again, which takes as long as before.
- Fetching the next song's audio in advance was dropped: it would save only about 1 second per song.

## 9. Permissions (done)

Everyone can still get rid of a bad song, but not remove someone else's by mistake. No setup in Discord
is needed.

- Anyone may skip, also with `!remove <number>` on the current track.
- A waiting track is removed right away by whoever added it, the bot's owner, or someone with Manage
  Channels or Manage Server. Anyone else needs a second person to type the same `!remove`.
- `!forceremove <number>` skips the votes and is open to everyone. Its reply names both people.
- `!clear` stays open to everyone. `!clearmine` removes only the waiting tracks the user added.
- With nobody in the voice channel, `!stop` works from any text channel in the server.
- Numbers keep counting when the queue runs empty. Restarting at 1 would make old cards in the chat
  point at the wrong song.

## 10. Slimmer music cog

`music_cog.py` does too many jobs. Afterwards `commands/` only holds the ways in from Discord, and who
may use them. A command checks the request, makes one call to the part that does the work, and shows
the result. Nothing changes for users.

Build it in three rounds. The bot works after each one, so it is fine to stop in between.

1. **What users see** moves to a new folder, `messages/`: the cards, the `!queue`, `!playing` and
   `!status` messages, `queue_text.py`, `pagination.py`, `time_conversion.py` and
   `DiscordSessionNotifier`. `src/messages.py` moves in as `texts.py`.
   - The folder is given finished facts, like the wait in seconds, and never asks the player for them.
   - Fixed texts like "Paused." all go through one `reply()` helper. A message only gets its own
     function if there is something to build.
2. **Removing songs**: the rules behind `!skip`, `!remove` and `!forceremove` move to `player/`, next to
   the queue and its votes. They return what happened, like removed or needs another vote.
3. **Adding songs**: the player gets one `add()` for one song. It asks for the search, joins if needed,
   queues the song and starts it if nothing is playing, and returns what happened.
   - `!play` calls it once, `!multiplay` once per song. `!testsongs` skips the search.
   - It can then be tested, for example with a `!stop` during a search.
   - `LookupFailure` moves to `player/`, because `player/` must not import the yt-dlp code it sits next
     to now. Joining the voice channel (`ensure_voice_client()`) moves to `voice/`.
   - `main.py` creates the player and the search, instead of `MusicCog`.

`admit()`, the listeners, `admission.py` and `permissions.py` stay in `commands/`, and so do simple
commands like `!pause`.

Open question: two likely timing bugs, found by reading the code. `!join` while a `!play` is still
connecting may use a half-connected voice client, and a `!stop` while the bot moves to another channel
may leave the session with a dead connection. Fix them here or later?

## 11. Playlists

- A separate command queues a YouTube playlist, built on the player's `add()` from item 10.
- Post one card for the whole playlist. Discord allows about 5 messages in 5 seconds per channel, so one
  card per song would hold up every other reply.
- A normal link in `!play` keeps adding only that one video.
- While a song plays, look up the next one if its search details are missing or more than 4 hours old
  (see item 8). Looking up a whole playlist at once would be slow and could make YouTube block the bot,
  and without details every song starts slowly.

Open questions:

- How many tracks at most? Multiplay's limit of 8 is probably too low.
- Test how `!play` handles a pure playlist link; so far only the no-playlist options have been
  confirmed, not real behaviour.

## 12. Auto-pause

Pause when the last person leaves, resume when someone joins.

Open question: how does this combine with the no-humans timeout? For example, pause first and leave
later.

## 13. Several servers at once

The bot has one `PlayerSession`, so it can only be active in one server.

- One session per server. One bot process can serve many servers, so spawning separate bots isn't
  needed.
- After item 10, `main.py` creates the one session and its helpers. Create them per server instead.
- Needed before per-server stats.

Open question: should logs (not stats) be kept per server?

## 14. Stats that survive restarts

Fun numbers on what gets played, kept across restarts.

- Storage: a permanent database on the Pi rather than reading Discord history. SQLite is the likely
  fit. If it lives in a named Docker volume, `docker system prune --volumes` would delete it, so
  prefer a bind mount or document this.
- Write each event as it happens (started, finished, skipped, removed), so a power cut or crash
  loses as little as possible.
- Per server by default, with an option to see more. Exclude the test server.
- Interesting numbers: top played songs, top artist, genre, average length, top adder, top skips,
  top removes, top "non-songs".

Genre and "non-songs" need outside metadata or some analysis, so they can come later.

Open question: should old Discord history be imported once, so the stats don't start from zero?

## 15. Cache

Keep often-played tracks locally. They then start faster, also on the Pi's bad internet, and the bot
depends less on yt-dlp.

So far, `voice/` only accepts audio from a running process. Let it accept saved files too, for example
with an `AudioStream` class that can be read, closed, and asked why it failed. If `player/` gets the
audio from `sources/` and hands it to `voice/`, then `voice/` no longer needs to import `sources/`.

Requirements:

1. Don't save junk: a track someone queued by mistake or skipped shouldn't be kept. For example,
   only save after several complete plays.
2. Don't let the cache pick the wrong song: "Houdini" must not always mean Eminem over Dua Lipa.
   Store by YouTube video ID, never by title, so the search still decides which song is meant and
   only the download is skipped. This means search still needs YouTube.
3. The bot decides what to keep, without upkeep from users. Users may also choose to keep a track.
4. Respect storage: a size limit, dropping the least-played tracks first.
5. Off by default, because it would be a problem on devices with little storage.
6. Document it clearly in the README, since it can affect users a lot.
7. Warn when space runs low, through the owner messages in item 4.

## 16. Other providers

YouTube has almost everything, but not quite.

- SoundCloud gets its own command, `!soundcloud` (`!sc`), which searches with yt-dlp's `scsearch1:`.
  No automatic fallback from YouTube, because users could get a cover without noticing.
- Links to other sites may already work in `!play`, since every link goes straight to yt-dlp. Test it.
- Bandcamp: check whether yt-dlp can search it, or only play links.
- Keep YouTube first. Jockie, a bot without YouTube, almost always played covers.
- Spotify audio can't be streamed. Bots that "play Spotify" search YouTube for the title, which is
  where the covers come from.

## 17. Tell the owner about new versions

People who run the bot don't always follow the project, and could miss a security fix.

- Check GitHub now and then, and send a DM when a newer version is available, patch versions included.
- Only tell, never update by itself: a mistake in a new version would otherwise reach every bot.
- Needs versions to be published on GitHub, for example as releases.

## 18. README

List all features and settings. Also fix "both is available" in Notes.

## Smaller items

- Bug: when everyone leaves, the 2-minute timeout starts, but the next track starting cancels it, so
  the bot keeps playing to an empty channel. The cause is `_start_first_playable` in
  `player_session.py`, which cancels the timeout without checking whether anyone is there.
- FFmpeg warnings can make the bot report a good song as failed. `voice_connection.py` asks FFmpeg for
  errors only (`-v error`), but discord.py adds `-loglevel warning` after it, which wins, and the bot
  counts any FFmpeg text as a failure.
- Make playback failures an enum in `player/`, like `LookupFailure`, and turn them into text where they
  are shown. Then `sources/` and `voice/` don't need `messages.py`.
- Restart once a day while idle, because yt-dlp is only updated when the container starts.
- Install from `uv.lock` in Docker too, and drop `requirements.txt`. A build now gets the newest
  libraries, so one that was never tested can break the bot, like `davey` 0.2 did. yt-dlp should still
  update on every start.
- Start the bot even if the yt-dlp update fails. The Docker CMD joins the two with `&&`, so without
  internet or with PyPI down the bot never starts.
- A wrong link gets the reply "YouTube could not be read right now", even if it has nothing to do with
  YouTube. Say "This link could not be opened" instead.
- Send yt-dlp's own warnings to `logs/bot.log`. Now they are only printed in the terminal, so a
  missing Deno shows up in the log as a 403 and nothing else. A missing Deno should be an ERROR.
- Pressing Ctrl+C twice made shutdown take 30 seconds and log a "Session is closed" traceback. A
  second signal should be ignored while the bot is already closing.
- For the few seconds a track is starting, `!clear` empties the queue but the starting track still
  plays.
- Drop mistaken duplicates: if separate commands add the same YouTube video within about 2 seconds,
  from the same person or different people, only the first adds it, and the bot says so. Compare by
  video URL, not title. Measure from when the commands were typed, because searches take seconds.
  One command may repeat a song (`!mp houdini | houdini | houdini`), and repeats more than 2 seconds
  apart are always allowed.
- "Starts in" counts the full current song, not the time left in it, so estimates run high. Fixing
  it means tracking when the song started and how long it was paused.
- `!status` is missing from `!help`'s `command_order`.
- Help texts hardcode `!`, although the prefix comes from `.env`.
- Unused code: `text_channel_list` in `help_cog.py`, and `time_to_seconds_format`. `!ping` is
  undocumented.
- `.dockerignore` lists `venv/` but not `.venv/`.
- Add `SIGHUP` to the shutdown signals if the bot ever runs directly in an SSH shell.
- Maybe silence the replies to mistyped input: `!play` with no song, `!remove` with a bad position,
  `!help` with an unknown command. Note that a silent `!remove 99` gives the user no feedback.
