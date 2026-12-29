"""Made-up songs for !testsongs: a plain tone from FFmpeg, so they start right away without YouTube."""

from src.player.track import Track

TONE_SONG_SECONDS = 20

# Each song and the pitch of its tone in Hz; different ones, so you can hear when the song changes.
# The links lead nowhere useful, but Discord refuses a card whose link is not a real web address.
TONE_SONGS = {
    Track("Test song 1 (low tone)", "https://example.com/test-song-1", TONE_SONG_SECONDS): 440,
    Track(
        "Test song 2 (middle tone) with a very long title, to see how the cards, the queue and the other "
        "messages wrap or shorten it when it does not fit on one line [Official Test Video] (Remastered)",
        "https://example.com/test-song-2",
        TONE_SONG_SECONDS,
    ): 660,
    Track("Test song 3 (high tone)", "https://example.com/test-song-3", TONE_SONG_SECONDS): 880,
}


def tone_command(hertz: int) -> list[str]:
    """The FFmpeg command that writes one song's tone to stdout, as a FLAC file."""
    # FFmpeg's sine tone is much quieter than music, so it is made 3 times as strong
    tone = f"sine=frequency={hertz}:duration={TONE_SONG_SECONDS}:sample_rate=48000,volume=3"
    # Not WAV: its header needs the file's length, which is unknown while streaming. The FFmpeg that
    # plays it would warn about that, and the bot counts any FFmpeg warning as a failed song.
    # -nostdin: FFmpeg would otherwise read what is typed in the terminal the bot runs in
    return ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", tone, "-f", "flac", "-"]
