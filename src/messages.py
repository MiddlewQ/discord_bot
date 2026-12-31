# Help messages
# -----------------------------------------------------------------------------------------------------------------

HELP_MESSAGES = {
    "help": "Displays help message for all commands or a specific command.",
    "join": "Connects the bot to your voice channel.",
    "play": "Searches YouTube and plays a track.",
    "multiplay": "Adds up to 8 tracks to the queue.",
    "testsongs": "Adds 3 short test tones to the queue. Only for the bot's owner.",
    "pause": "Pauses the current track.",
    "resume": "Resumes the current track.",
    "skip": "Skips the current track.",
    "queue": "Displays the current queue.",
    "playing": "Displays the currently playing track.",
    "remove": "Removes a track from the queue using its number; if that track is playing, skips it. Without a number, removes the last track you added. Removing a track that someone else added takes 2 people, or an admin.",
    "forceremove": "Removes a track from the queue using its number, no matter who added it and without votes.",
    "clear": "Clears the queue and stops the current track.",
    "clearmine": "Removes all tracks you added from the queue. The current track keeps playing.",
    "stop": "Disconnects the bot and clears the queue.",
    "status": "Displays the current audio status.",
}

HELP_USAGES = {
    "help": "!help, !help <command>",
    "join": "!join",
    "play": "!play <search/URL>",
    "multiplay": "!multiplay <search/URL> | <search/URL> | ...",
    "testsongs": "!testsongs",
    "pause": "!pause",
    "resume": "!resume",
    "skip": "!skip",
    "queue": "!queue",
    "playing": "!playing",
    "remove": "!remove, !remove <number>",
    "forceremove": "!forceremove <number>",
    "clear": "!clear",
    "clearmine": "!clearmine",
    "stop": "!stop",
    "status": "!status, !stat",
}

# Discord messages
# -----------------------------------------------------------------------------------------------------------------

# General voice/session messages
BOT_CHANNEL_CONNECTED               = ":gear: Connected to {channel}."
BOT_CHANNEL_MOVED                   = ":gear: Moved to {channel}."
FAIL_BOT_NOT_CONNECTED              = ":gear: I am not connected to a voice channel."
FAIL_USER_NOT_CONNECTED             = ":gear: You need to be connected to a voice channel."
FAIL_BOT_CONNECT_TO_VOICE_CHANNEL   = ":gear: Could not connect to voice channel."
FAIL_DIFFERENT_CHANNEL              = ":gear: You need to be in the same voice channel as me."
FAIL_BOT_BUSY_ELSEWHERE             = ":gear: I am already playing audio in {channel}. Join that voice channel to use me."

# Join
JOIN_FAIL_SAME_CHANNEL              = ":gear: I am already in this voice channel."

# Posted when a song that waited in the queue starts
TRACK_STARTED                       = ":notes: Started playing [{title}]({webpage_url}) · added by {name}"

# Play / Playing / Multiplay
PLAYING                             = ":gear: **Currently playing:** [{title}]({webpage_url})"
FAIL_PLAYBACK                       = ":gear: Could not play **{title}**: {reason}"

# Why a track could not be played: used as {reason} in FAIL_PLAYBACK
PLAYBACK_FAIL_FORBIDDEN             = "YouTube refused the stream (403 Forbidden)."
PLAYBACK_FAIL_UNAVAILABLE           = "The video is unavailable."
PLAYBACK_FAIL_DECODE                = "The audio could not be decoded."
PLAYBACK_FAIL_TIMEOUT               = "The stream did not start in time."
PLAYBACK_FAIL_UNKNOWN               = "Playback failed."
PLAY_FAIL_NO_ARGS                   = ":gear: No arguments were provided. Please specify a search term or URL."

# Failed searches: PLAY_FAIL_TRACK wraps one of the reasons below
PLAY_FAIL_TRACK                     = ":gear: Could not add **{query}**: {reason}"
PLAY_FAIL_VIDEO_NOT_FOUND           = "No video found."
PLAY_FAIL_VIDEO_TOO_LONG            = "The video is longer than {minutes} minutes."
PLAY_FAIL_VIDEO_UNAVAILABLE         = "The video is unavailable, private, or region-blocked."
PLAY_FAIL_VIDEO_AGE_RESTRICTED      = "The video is age-restricted and cannot be played without signing in."
PLAY_FAIL_YTDLP_RUNTIME             = "YouTube extraction is not fully configured on the bot."
PLAY_FAIL_YTDLP_ERROR               = "YouTube could not be read right now."

# Added to queue and Now playing cards
CARD_NUMBER                         = "Number"
CARD_ADDED_UP_NEXT                  = "Added to queue · up next"
CARD_ADDED_ONE_AHEAD                = "Added to queue · 1 song ahead"
CARD_ADDED_MANY_AHEAD               = "Added to queue · {ahead} songs ahead"

# Multiplay
MULTIPLAY_MAX_TRACKS                = ":gear: Max {number} tracks can be added at once. Adding the first {number}."
MULTIPLAY_SUMMARY                   = ":gear: Added {added} of {requested} tracks."

# Pause / Resume
PAUSED                              = ":gear: Paused."
RESUMED                             = ":gear: Resumed."
FAIL_BOT_ALREADY_PLAYING            = ":gear: I am already playing."
FAIL_BOT_ALREADY_PAUSED             = ":gear: I am already paused."
FAIL_BOT_NOT_PAUSED                 = ":gear: Nothing is paused."
FAIL_BOT_NOT_PLAYING                = ":gear: Nothing is playing."

# Skip
SKIP_TRACK                          = ":gear: [{title}]({webpage_url}) was skipped."
SKIP_FAIL_NOTHING_TO_SKIP           = ":gear: There's no track playing to skip."

# Queue / Clear
QUEUE_STATUS                        = ":gear: Track Queue | {channel_name}"
QUEUE_EMPTY                         = ":gear: Queue is empty."
QUEUE_CLEARED                       = ":gear: Queue cleared."
QUEUE_CLEARED_OWN                   = ":gear: Removed {number} of your tracks from the queue."
CLEAR_FAIL_EXTRA_WORDS              = ":gear: Nothing was removed. `{command}` removes every track, `{own_command}` only yours."
QUEUE_CURRENT                       = ":arrow_forward: `#{number}` [{title}]({webpage_url}) · {length}"
QUEUE_NOTHING_PLAYING               = "Nothing currently playing."
QUEUE_UP_NEXT                       = "\n**Up next**"
QUEUE_LINE                          = "`#{number}` {title} · {length}"
QUEUE_SUMMARY                       = "{tracks} in queue · {total} total"
PAGE_FOOTER                         = "Page {page}/{pages} · {summary}"
FAIL_QUEUE_EMPTY                    = ":gear: No tracks in queue."

# Remove
TRACK_REMOVED                       = ":gear: Track {number}, {title}, removed."
REMOVE_VOTED                        = ":gear: {votes} of {needed} votes to remove **{title}**. Someone else can vote with `{command}`. `{force_command}` removes it right away."
REMOVE_FAIL_NONE_YOURS              = ":gear: None of the waiting tracks were added by you."
TRACK_FORCE_REMOVED                 = ":gear: {name} removed **{title}**, added by {added_by}."
FORCEREMOVE_FAIL_NO_NUMBER          = ":gear: Which track? Give its number from the queue."
FAIL_INVALID_NUMBER                 = ":gear: No queued track has that number."

# Stop
STOP_BY_USER                        = ":gear: Stopped by user."

# Timeout
TIMEOUT_NO_HUMANS                   = ":gear: Leaving voice because there are no humans left in the channel."
TIMEOUT_PAUSED                      = ":gear: Leaving voice because playback has been paused for too long."
TIMEOUT_IDLE                        = ":gear: Leaving voice because nothing has been playing for a while."

# External/session issues
DISCONNECTED_FROM_VOICE             = ":gear: I was disconnected from voice. Queue cleared."
SHUTTING_DOWN                       = ":gear: Shutting down. Queue cleared."

# Direct messages to the bot's owner
OWNER_SERVER_ADDED                  = "Added to a server"
OWNER_SERVER_REMOVED                = "Removed from a server"
OWNER_PLAYBACK_BROKEN               = "Cannot play songs"
OWNER_PLAYBACK_BROKEN_DETAILS       = "{number} different songs in a row failed. The log says why."
OWNER_UPGRADED                      = "Upgraded"
OWNER_VERSION_CHANGE                = "`{old}` → `{new}`"
