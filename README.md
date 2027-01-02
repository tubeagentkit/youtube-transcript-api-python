# YouTube Transcript API: Python SDK

[![License](https://img.shields.io/badge/License-MIT-4CAF50?style=for-the-badge)](./LICENSE)
[![Website](https://img.shields.io/badge/Website-getyoutubetranscript.com-FF3B00?style=for-the-badge)](https://getyoutubetranscript.com)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)

The official Python SDK (`getyoutubetranscript`) for the [GetYouTubeTranscript](https://getyoutubetranscript.com) YouTube Transcript API. Get YouTube video transcripts, captions and subtitles (optionally with per-line timestamps) in Python without a Google API key, yt-dlp, or a headless browser. Get YouTube transcripts, search videos and channels, resolve channel handles, browse a channel's full upload history (videos, Shorts or live streams), list a channel's playlists and community posts, fetch its banner, About panel (lifetime views, join date, country, links) and daily subscriber and view history, search inside a channel, pull playlist contents, get video details, comments, related videos and estimated dislikes, get TikTok transcripts, transcribe your own audio and video files from a link, and check your credit balance, all with one typed client.

Export transcripts as plain text, timed text, JSON, SRT or WebVTT, from Python or the `getyoutubetranscript` command line. Getting `RequestBlocked` or `IpBlocked` from `youtube-transcript-api` on a cloud server? See [below](#getting-requestblocked-or-ipblocked).

[![PyPI](https://img.shields.io/pypi/v/getyoutubetranscript)](https://pypi.org/project/getyoutubetranscript/)

## Install

```bash
pip install getyoutubetranscript
```

Requires Python 3.9+.

## Quickstart

```python
from getyoutubetranscript import Client

client = Client(api_key="sk_live_...")

transcript = client.get_transcript("https://www.youtube.com/watch?v=jNQXAC9IVRw")
print(transcript["title"], transcript["word_count"])
print(transcript["transcript"])
```

## Getting an API key

Every request needs an API key. There are two ways to get one:

1. **Dashboard** - sign up at [getyoutubetranscript.com](https://getyoutubetranscript.com). See [pricing](https://getyoutubetranscript.com/pricing) for plans and credits.
2. **Self-serve, in code** - use the `signup`/`verify_signup` helpers below. No key required for either call.

```python
from getyoutubetranscript import signup, verify_signup

signup("you@example.com")          # sends a 6-digit code, valid 10 minutes
# ... read the code from your inbox ...
api_key = verify_signup("you@example.com", "123456")  # -> "sk_live_..."
```

The raw key is returned once by `verify_signup` and can't be retrieved again - store it yourself (env var, secret manager, etc).

## Usage

Every method costs 1 credit unless noted "free" below. Failed and rate-limited requests are never charged. All methods raise `GetYouTubeTranscriptError` on failure - see [Error handling](#error-handling).

### Transcripts

```python
client.get_transcript("jNQXAC9IVRw", language="en")
```

Pass `timestamps=True` to also get one entry per caption line in `segments` (same 1 credit). Without it, the response has no `segments` key.

```python
result = client.get_transcript("5e37ZT3SQbk", timestamps=True)
print(result["segments"][0])
# {"start": 3.96, "duration": 4.56, "text": "So, Reed, education, which a lot of"}
```

Each segment is `{"start", "duration", "text"}` with `start` and `duration` in seconds. The `Segment` and `TranscriptData` typed dicts are importable from `getyoutubetranscript`.

Every transcript also says where it came from:

| Field | Meaning |
|---|---|
| `language_code` | The caption track actually returned |
| `requested_language` | What you asked for. If it differs from `language_code`, YouTube didn't have that language |
| `original_language` | The language spoken in the video. If it differs from `language_code`, the text is a dub or a translation. Absent when YouTube doesn't say, or when the choice of captions didn't depend on it |
| `automatic_caption_languages` | Present only when the text is automatic captions and the video has them in several languages, so it is probably dubbed |
| `translated_to` | The language you passed in `translate`. Present only when you used it |
| `caption_type` | `"manual"` (uploaded by the creator), `"auto"` (YouTube speech recognition), `"ai"` (an AI transcript, see below), or `None` if unknown |
| `cached` | `True` when served from the stored copy rather than fetched from YouTube just now. Absent on AI transcripts |
| `fetched_at` | ISO 8601 time it was fetched from YouTube |

Pass `translate` to machine-translate the transcript into another language (same 1 credit). Each caption line is translated in place, so `segments` timings stay aligned. The result adds `translated_to`; `language_code` stays the source track. It can't be combined with `mode="generate"` or `mode="auto"`.

```python
result = client.get_transcript("jNQXAC9IVRw", translate="es", timestamps=True)
print(result["translated_to"], result["language_code"])  # "es en"
```

Not sure which languages a video has? `get_transcript_languages` lists them (1 credit per call) before you fetch a transcript:

```python
langs = client.get_transcript_languages("kJQP7kiw5Fk")
print(langs["default_language_code"])  # what get_transcript returns with no language
for lang in langs["languages"]:
    print(lang["language_code"], lang["caption_type"], lang["name"])  # "es manual Spanish"
```

An empty `languages` list means the video has captions turned off.

### The language spoken in the video

The default is English, so a Spanish talk with English captions comes back as the English translation, and a dubbed video as the dub. Pass `"original"` to get the speaker's own words without knowing the language:

```python
talk = client.get_transcript("NPE7i8wuupk", language="original")
print(talk["language_code"])  # "es"; without language it is "en"
```

It works in batches too. If the spoken language has no captions, you get the best track there is, so check `language_code`.

### AI transcripts for videos without captions

Pass `mode` to get an AI speech-to-text transcript when a video has no captions:

- `"native"` (default): captions only, 1 credit.
- `"auto"`: captions if the video has any (1 credit), otherwise an AI transcript.
- `"generate"`: always an AI transcript.

An AI transcript costs 3 credits per minute of video, rounded up, minimum 3 (videos up to 4 hours). Reading your own AI transcript again within 24 hours costs 0, and credits are refunded automatically if it fails. With an AI mode, `language` is the language spoken; leave it out to use the video's own audio language.

```python
t = client.get_transcript("jNQXAC9IVRw", mode="auto")
print(t["caption_type"], t.get("source"), t.get("duration_seconds"))  # "ai" "ai" 19 when the video had no captions
```

A long video can take a while. When the API answers `202` with a job, `get_transcript` polls it (free, every 5 seconds) until the transcript is ready, for up to 30 minutes by default (`wait_timeout=` to change it). It raises `TimeoutError` if the job isn't done by then; the job keeps running.

To handle the job yourself, use `start_transcript`. It makes one call and returns `{"data", "job", "credits_charged"}`: `data` is the transcript, or `None` with a `job` to poll.

```python
result = client.start_transcript("dQw4w9WgXcQ", mode="generate")
print("cost:", result["credits_charged"])  # X-Credits-Charged header

if result["data"] is None:
    job = result["job"]
    status = client.get_transcript_job(job["job_id"])  # {"data": None, "job": {"status": "running", ...}} until done
    transcript = client.wait_for_transcript(job)       # or poll until done
```

A failed job raises its error (`AI_FAILED`, `AUDIO_UNAVAILABLE`, or `UPSTREAM_UNAVAILABLE` when the audio could not be downloaded); its credits are refunded. Other AI errors: `LIVE_STREAM` and `TOO_LONG` (422), `TOO_MANY_JOBS` (429, 5 already in progress), and `PAYMENT_REQUIRED` (402) with `e.credits_required` set to what the transcript needs.

### Batch: many videos at once

Queue up to 100 videos in one call; transcripts are fetched in the background. Submitting is free, each video that returns a transcript costs 1 credit, and failed videos are never charged (10 videos where 2 have no captions = 8 credits).

```python
batch = client.create_batch(["jNQXAC9IVRw", "https://youtu.be/dQw4w9WgXcQ"], language="en")
result = client.wait_for_batch(batch["batch_id"])  # polls, then collects every page

for item in result["items"]:
    if item["status"] == "succeeded":
        print(item["video_id"], item["caption_type"], item["transcript"][:80])
    else:
        print(item["video_id"], "failed:", item["error_code"])  # e.g. TRANSCRIPT_DISABLED
print("credits used:", result["credits_charged"])
```

`get_batch(batch_id, offset=0, limit=20)` returns the status and one page if you'd rather poll yourself. Pass `idempotency_key="..."` to `create_batch` so a retried call returns the same batch instead of queuing a second one. Batches are kept for 7 days, and an account can have 5 unfinished batches at a time.

To be notified instead of polling, pass `webhook_url` (public https). The response includes a `webhook_secret` (shown once); each delivery is signed, so check it before trusting the body:

```python
from getyoutubetranscript import verify_webhook_signature

# Flask example: use the raw body, not re-serialized JSON
@app.post("/hooks/transcripts")
def transcripts_done():
    if not verify_webhook_signature(request.get_data(), request.headers.get("X-GYT-Signature"), WEBHOOK_SECRET):
        abort(401)
    event = request.get_json()  # {"event": "batch.completed", "batch_id": ..., "results_url": ...}
    ...
```

### Formats: text, timed text, JSON, SRT, WebVTT

Turn a transcript into a file format with the formatters. Timed text, SRT and WebVTT need per-line timing, so fetch with `timestamps=True` (same 1 credit).

```python
from getyoutubetranscript import Client, to_srt, to_vtt, to_timed_text, to_json, to_text

result = client.get_transcript("5e37ZT3SQbk", timestamps=True)

open("video.srt", "w", encoding="utf-8").write(to_srt(result))   # SubRip subtitles
open("video.vtt", "w", encoding="utf-8").write(to_vtt(result))   # WebVTT subtitles
print(to_timed_text(result))  # "[0:03] So, Reed, education, ..." one line per caption
print(to_json(result))        # metadata, transcript and segments
print(to_text(result))        # one block of plain text
```

`format_transcript(result, "srt")` does the same with the format as a string (`"text"`, `"timed"`, `"json"`, `"srt"`, `"vtt"`).

### Search

```python
first_page = client.search("lofi beats", type="video", limit=10)

# Pagination: pass continuation_token back as page_token
if first_page.get("continuation_token"):
    page2 = client.search(page_token=first_page["continuation_token"])
```

### Channels

```python
client.resolve_channel("@mkbhd")            # 1 credit - handle/URL -> channel ID
client.get_channel_latest("@mkbhd")         # 1 credit - metadata + latest uploads
client.search_channel("@mkbhd", "iphone")   # search within a channel
client.list_channel_videos("@mkbhd")        # full paginated upload history
client.list_channel_playlists("@mkbhd")     # 1 credit - the channel's playlists
client.list_channel_posts("@mkbhd")         # 1 credit - community posts
client.get_channel_banner("@mkbhd")         # 1 credit - banner and avatar image URLs
client.get_channel_about("@mkbhd")          # 1 credit - lifetime views, video count, join date, country, links
client.get_channel_history("@mkbhd", days=30)  # 1 credit - daily subscribers, views and video count

# Pagination (search_channel and the list_channel_* methods all work the same way)
page = client.list_channel_videos("@mkbhd")
while page["has_more"]:
    page = client.list_channel_videos(continuation=page["continuation_token"])
```

`list_channel_videos` also takes `tab` (`"videos"`, `"shorts"` or `"streams"` for the Live tab) and `sort` (`"latest"`, `"popular"` or `"oldest"`). Both apply to the first page only; a `continuation` token already carries them.

```python
shorts = client.list_channel_videos("@mkbhd", tab="shorts", sort="popular")
```

Each playlist in `list_channel_playlists` has an `id` you can pass to `get_playlist`. `get_channel_banner` returns `has_banner`, `avatar`, and a `banner` with the `original` and `largest` URLs plus every crop in `sizes` (width, height, url).

`get_channel_about` returns `total_views` and `videos` as exact integers, `subscribers` as YouTube's rounded number, `joined_date` as `YYYY-MM-DD` (UTC), plus `joined_text`, `country` and `links`; the numbers are `None` when the channel hides them. `get_channel_history` returns `tracking_since` and one point per UTC day, oldest first. Tracking starts the first time anyone looks a channel up: for a channel not tracked before, the call records today's numbers as the first point, and one point is added per day from then on.

```python
history = client.get_channel_history("@mkbhd", days=90)
for point in history["points"]:
    print(point["date"], point["subscribers"], point["total_views"], point["videos"])
```

### Videos

```python
related = client.get_related_videos("dQw4w9WgXcQ")   # 1 credit - the videos YouTube suggests next
for video in related["related"]:
    print(video["id"], video["title"], video["channel"]["name"])

stats = client.get_video_dislikes("dQw4w9WgXcQ")     # 1 credit
print(stats["likes"], stats["dislikes"], stats["rating"])
```

Dislikes are estimates: YouTube no longer publishes them, so `estimated` is always `True` and the numbers will not match any official count.

```python
details = client.get_video_details("dQw4w9WgXcQ")    # 1 credit - title, description, channel, stats, tags
print(details["title"], details["views"], details["likes"], details["duration"])

page = client.get_video_comments("dQw4w9WgXcQ")      # 1 credit per page - top comments first
for comment in page["comments"]:
    print(comment["channel"]["handle"], comment["likes"], comment["text"])

# Pagination: pass the same video AND the continuation token
while page["has_more"]:
    page = client.get_video_comments("dQw4w9WgXcQ", continuation=page["continuation_token"])
```

To read the replies to a comment, pass its `replies_next_page_token` as `continuation`. You get the first ones, up to 10, for 1 credit:

```python
page = client.get_video_comments("dQw4w9WgXcQ")
top = next((c for c in page["comments"] if c.get("replies_next_page_token")), None)
if top:
    replies = client.get_video_comments("dQw4w9WgXcQ", continuation=top["replies_next_page_token"])
    for reply in replies["comments"]:
        print(reply["channel"]["handle"], reply["text"])
```

In `get_video_details`, `views` is the exact count as a digit string, while `likes` and the channel's `subscribers` are the rounded labels YouTube shows (e.g. `"19M"`). Unlike the channel lists, `get_video_comments` needs the video on every page: the continuation token does not replace it. A `GetYouTubeTranscriptError` with `code="COMMENTS_DISABLED"` (HTTP 404) means comments are turned off or the video does not exist.

### Playlists

```python
page = client.get_playlist("PLillGF-RfqbYE6Ik_EuXA2iZFcE082B3s")
while page["has_more"]:
    page = client.get_playlist(continuation=page["continuation_token"])
```

### TikTok

```python
tiktok = client.get_tiktok_transcript("https://www.tiktok.com/@thedailybugleofficial/video/7039900146041343278")  # 1 credit
print(tiktok["author"], tiktok["language"], tiktok["auto_generated"])  # thedailybugleofficial eng-US True
for segment in tiktok["segments"]:
    print(segment["start"], segment["text"])  # first line: 4.525 In your book, you revealed that the name spider man was your idea.
```

`get_tiktok_transcript` takes a full video URL, a short link (`vm.tiktok.com/...`) or the numeric video ID. Each segment has `start` (seconds) and `text`, but no `duration`. `description` is the video's caption, cut to 500 characters. A `GetYouTubeTranscriptError` with `code="TRANSCRIPT_NOT_FOUND"` (HTTP 404) means the video has no captions or does not exist; that call is not charged.

### Your audio and video files

```python
import time

started = client.transcribe_file("https://example.com/podcast/episode-12.mp3", title="Episode 12")
record = client.get_file_transcript(started["transcript_id"])  # free
while record["status"] in ("queued", "running"):
    time.sleep(10)
    record = client.get_file_transcript(started["transcript_id"])

if record["status"] == "done":
    print(record["duration_seconds"], record["credits_charged"], record["text"][:80])
else:
    print(record["error"]["code"], record["error"]["message"])  # e.g. NO_SPEECH, TOO_LONG, BAD_LINK

client.list_file_transcripts(status="done", limit=10, include_text=True)  # free, {"transcripts": [...]}
```

`transcribe_file` takes a direct https link to an audio or video file (not a web page, and not a YouTube link: use `get_transcript` for those), up to 2 GB or 4 hours. It answers at once with a `transcript_id`. The transcript costs 3 credits per minute of audio, rounded up, charged when it is done; a failed transcript is not charged. `language` is detected when left out.

`get_file_transcript` returns the record with `status` `"queued"`, `"running"`, `"done"` or `"failed"` (an upload started on the website or through the MCP connector shows `"awaiting_upload"` or `"uploading"` until its file arrives). Every key is always present, with `None` for empty values, and `text` is filled in once the status is `"done"` (`format="timestamps"`, `"srt"` or `"vtt"` to change how it is written). A failed transcript does not raise: it comes back with `status="failed"` and `error` set. An id that is not on your account raises `GetYouTubeTranscriptError` with `code="NOT_FOUND"` (HTTP 404).

`list_file_transcripts` lists every file transcript on the account (from any key, the website and the MCP connector), newest first. With `status="done"` it lists finished ones only, most recently finished first. `limit` is 1-100 (default 20), at most 10 with `include_text=True`.

### Account

```python
client.get_credits()  # free - plan_credits_left, topup_credits_left, total_credits_left (the two combined), plan, rate_limit_per_minute
```

## Command line

Installing the package also installs a `getyoutubetranscript` command.

```bash
export GETYOUTUBETRANSCRIPT_API_KEY=sk_live_...

getyoutubetranscript https://youtu.be/5e37ZT3SQbk                 # plain text
getyoutubetranscript 5e37ZT3SQbk --format srt > video.srt          # SRT subtitles
getyoutubetranscript 5e37ZT3SQbk --format timed --language en      # [m:ss] lines
getyoutubetranscript VIDEO_1 VIDEO_2 --format json                 # one JSON list
getyoutubetranscript VIDEO_1 VIDEO_2 --format vtt --output-dir subs # subs/<video_id>.vtt
```

Formats: `text` (default), `timed`, `json`, `srt`, `vtt`. Videos can be URLs or IDs. If one video fails, the rest still run and the command exits with status 1. `python -m getyoutubetranscript` works too.

## Error handling

Every non-2xx or `{"success": false}` response raises `GetYouTubeTranscriptError` with the API's parsed error shape:

```python
from getyoutubetranscript import Client, GetYouTubeTranscriptError

client = Client(api_key="sk_live_...")

try:
    client.get_transcript("VIDEO_ID")  # say, a video with captions turned off
except GetYouTubeTranscriptError as e:
    print(e.code)          # e.g. "TRANSCRIPT_DISABLED"
    print(e.message)       # human-readable message from the API
    print(e.status_code)   # 400 / 401 / 402 / 404 / 429 / 503 / 504, or 0 for a local network failure
    print(e.response_body) # full parsed error body, e.g. {"creditsLeft": 0} on PAYMENT_REQUIRED
```

`UPSTREAM_UNAVAILABLE` (503, a temporary problem reaching YouTube) and `UPSTREAM_TIMEOUT` (504, YouTube did not answer within 25 seconds) are safe to retry with back-off. The API sends no `Retry-After` header for them, and they are never charged. The SDK does not retry for you.

`UPSTREAM_RATE_LIMITED` (429) is a temporary capacity limit on our side, unrelated to your key's plan limit. It shares the 429 status with `RATE_LIMITED` (your plan's per-minute limit), so branch on `e.code`, not `e.status_code`. Retry it with back-off; it sends no `Retry-After` header (only `RATE_LIMITED` does) and is never charged.

### Videos that cannot be read

When a video has no transcript to return, the API answers 404 with a stable `code`, and the request is not charged:

| The video | `e.code` |
| --- | --- |
| has no captions, or has them turned off | `TRANSCRIPT_DISABLED` |
| is a live stream or premiere that has not ended | `TRANSCRIPT_DISABLED`, with a `reason` |
| is age-restricted, private, members-only or removed | `VIDEO_UNAVAILABLE` |

`VIDEO_UNAVAILABLE` is one code for all of those cases. When YouTube states the cause, the error body also has a `reason` field, `e.response_body.get("reason")`: `private`, `age_restricted`, `members_only` or `removed`. It is missing when the cause is not stated (region-blocked videos, for example).

A stream that has not ended has the same field: `live_now` or `upcoming`. Try it again after it has ended. New captions can take hours: [how long they took on streams we measured](https://github.com/tubeagentkit/awesome-youtube-transcripts#how-long-does-youtube-take-to-add-automatic-captions-to-a-new-video-or-live-stream).

`e.message` is written for people and may be reworded, so branch on `e.code` and `reason`, and log or show `e.message`:

```python
try:
    transcript = client.get_transcript(video_id)
except GetYouTubeTranscriptError as e:
    if e.code in ("TRANSCRIPT_DISABLED", "VIDEO_UNAVAILABLE"):
        print(f"skipping {video_id}: {e.message}")  # retrying right away will not help
    else:
        raise
```

A list of every code, with the matching `youtube-transcript-api` exception, is in [YouTube transcript API errors explained](https://getyoutubetranscript.com/blog/youtube-transcript-api-errors-explained).

## Getting RequestBlocked or IpBlocked?

If you use the open source `youtube-transcript-api` library, you have probably seen `RequestBlocked` or `IpBlocked` once your code runs on a server. YouTube blocks most IP addresses that belong to cloud providers (AWS, Google Cloud, Azure and others), and can also block a home IP that makes many requests. That library's own docs recommend rotating residential proxies as the workaround. With `WebshareProxyConfig` a block arrives as a `requests` error instead: [errors your except clause can miss](https://github.com/tubeagentkit/youtube-transcript-errors#errors-your-except-clause-can-miss).

This SDK calls the GetYouTubeTranscript API instead of YouTube, so YouTube never sees your server's IP. There are no proxies to buy, rotate or debug, and the same code works on your laptop, a VPS, a serverless function or a CI job:

```python
from getyoutubetranscript import Client

client = Client(api_key="sk_live_...")
result = client.get_transcript("https://www.youtube.com/watch?v=jNQXAC9IVRw", timestamps=True)
```

The trade-off: it is a paid API (each request uses credits, see [pricing](https://getyoutubetranscript.com/pricing)), while `youtube-transcript-api` is free to run if you handle the blocking yourself.

## Coming from youtube-transcript-api

The segment shape is the same (`text`, `start`, `duration`, in seconds), so most code ports directly. Staying with the free library, but an old script fails with `has no attribute 'get_transcript'`? See [the one-line fix](https://github.com/tubeagentkit/youtube-transcript-errors#errors-from-code-written-for-an-older-version).

| youtube-transcript-api | getyoutubetranscript |
| --- | --- |
| `YouTubeTranscriptApi().fetch(video_id)` | `client.get_transcript(video, timestamps=True)` |
| `fetched.to_raw_data()` | `result["segments"]` (already a list of dicts) |
| `fetch(video_id, languages=["de"])` | `get_transcript(video, language="de")` |
| Video ID only | Video ID or any YouTube URL (watch, youtu.be, Shorts, live) |
| `SRTFormatter()`, `WebVTTFormatter()`, `TextFormatter()`, `JSONFormatter()` | `to_srt`, `to_vtt`, `to_text`, `to_json` |
| CLI: `youtube_transcript_api VIDEO_ID --format json` | CLI: `getyoutubetranscript VIDEO --format json` |
| Proxies for cloud servers | Not needed |

```python
# before
from youtube_transcript_api import YouTubeTranscriptApi
segments = YouTubeTranscriptApi().fetch("jNQXAC9IVRw").to_raw_data()

# after
from getyoutubetranscript import Client
segments = Client(api_key="sk_live_...").get_transcript("jNQXAC9IVRw", timestamps=True)["segments"]
```

Not covered here: a list of preferred fallback languages, listing every available caption track, YouTube's machine translation of captions, and `preserve_formatting`. Request one language at a time with `language=`.

The response also includes the video title, channel name, channel URL, thumbnail and word count, which `youtube-transcript-api` does not return.

## Development

```bash
pip install -e ".[dev]"

# Unit tests - mocked HTTP, no network or API key needed, always safe to run
pytest tests -v --ignore=tests/live

# Live integration tests - hits the real API, spends credits, needs a key
GYT_API_KEY=sk_live_... pytest tests/live -v
```

## Links

- [Full API docs](https://getyoutubetranscript.com/docs)
- [OpenAPI spec](https://getyoutubetranscript.com/openapi.json)
- [MCP server](https://getyoutubetranscript.com/youtube-mcp-server) - if you want an AI agent to call this API directly instead of via Python

## Related projects

Other ways to use the [GetYouTubeTranscript API](https://getyoutubetranscript.com):

- [youtube-transcript-api](https://github.com/tubeagentkit/youtube-transcript-api): YouTube Transcript API docs, endpoint reference, OpenAPI spec and examples in curl, Python, JavaScript, Go and PHP
- [youtube-transcript-api-node](https://github.com/tubeagentkit/youtube-transcript-api-node): YouTube Transcript API SDK for Node.js / TypeScript
- [youtube-channel-transcript-downloader](https://github.com/tubeagentkit/youtube-channel-transcript-downloader): save every transcript from a YouTube channel or playlist, one file per video (`pip install youtube-channel-transcripts`)
- [youtube-mcp](https://github.com/tubeagentkit/youtube-mcp): Remote YouTube MCP server for Claude, ChatGPT, Cursor and VS Code
- [youtube-transcript-skills](https://github.com/tubeagentkit/youtube-transcript-skills): YouTube transcript Agent Skill for Claude Code, Cursor, Codex and OpenClaw
- [youtube-transcript-cursor-plugin](https://github.com/tubeagentkit/youtube-transcript-cursor-plugin): YouTube Transcript Cursor plugin bundling the MCP server, skills, commands and a research agent
- [n8n-nodes-getyoutubetranscript](https://github.com/tubeagentkit/n8n-nodes-getyoutubetranscript): YouTube transcript n8n community node, also usable as an AI Agent tool

Requests carry the package name and version in the `User-Agent` header, for example `getyoutubetranscript-python/0.8.3`; a `User-Agent` set on your own `requests.Session` is kept. The package sends no other usage data.

## License

MIT - see [LICENSE](./LICENSE).
