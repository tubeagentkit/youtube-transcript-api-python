"""Python SDK for the GetYouTubeTranscript REST API.

    from getyoutubetranscript import Client

    client = Client(api_key="sk_live_...")
    transcript = client.get_transcript("https://www.youtube.com/watch?v=jNQXAC9IVRw")

See https://getyoutubetranscript.com/docs for the full API reference.
"""

from .client import Client, signup, verify_signup
from .exceptions import GetYouTubeTranscriptError
from .formatters import format_transcript, to_json, to_srt, to_text, to_timed_text, to_vtt
from .types import (
    BatchData,
    BatchItem,
    ChannelAbout,
    ChannelBanner,
    ChannelHistory,
    ChannelHistoryPoint,
    ChannelLink,
    ChannelPlaylist,
    ChannelPlaylistsPage,
    ChannelPost,
    ChannelPostsPage,
    ChannelSort,
    ChannelTab,
    FileTranscript,
    FileTranscriptError,
    FileTranscriptFormat,
    FileTranscriptList,
    FileTranscriptStarted,
    FileTranscriptStatus,
    RelatedVideo,
    RelatedVideosData,
    Segment,
    TikTokSegment,
    TikTokTranscript,
    TranscriptData,
    TranscriptJob,
    TranscriptJobResult,
    TranscriptLanguage,
    TranscriptLanguagesData,
    TranscriptMode,
    TranscriptResult,
    VideoComment,
    VideoCommentsPage,
    VideoDetails,
    VideoDislikesData,
)
from .webhooks import verify_webhook_signature

__version__ = "0.7.2"

__all__ = [
    "BatchData",
    "BatchItem",
    "ChannelAbout",
    "ChannelBanner",
    "ChannelHistory",
    "ChannelHistoryPoint",
    "ChannelLink",
    "ChannelPlaylist",
    "ChannelPlaylistsPage",
    "ChannelPost",
    "ChannelPostsPage",
    "ChannelSort",
    "ChannelTab",
    "Client",
    "FileTranscript",
    "FileTranscriptError",
    "FileTranscriptFormat",
    "FileTranscriptList",
    "FileTranscriptStarted",
    "FileTranscriptStatus",
    "GetYouTubeTranscriptError",
    "RelatedVideo",
    "RelatedVideosData",
    "Segment",
    "TikTokSegment",
    "TikTokTranscript",
    "TranscriptData",
    "TranscriptJob",
    "TranscriptJobResult",
    "TranscriptLanguage",
    "TranscriptLanguagesData",
    "TranscriptMode",
    "TranscriptResult",
    "VideoComment",
    "VideoCommentsPage",
    "VideoDetails",
    "VideoDislikesData",
    "format_transcript",
    "signup",
    "to_json",
    "to_srt",
    "to_text",
    "to_timed_text",
    "to_vtt",
    "verify_signup",
    "verify_webhook_signature",
    "__version__",
]
