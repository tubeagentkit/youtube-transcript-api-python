"""Unit tests for audio and video file transcripts (``/files``). No network: HTTP is mocked."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse

import pytest
import responses

from getyoutubetranscript import Client, GetYouTubeTranscriptError

BASE_URL = "https://getyoutubetranscript.com/api/v1"
TRANSCRIPT_ID = "0826c6a6-e526-4480-b5db-bea7e60b8c6c"
FILE_URL = "https://example.com/podcast/episode-12.mp3"


def _query(request) -> dict[str, list[str]]:
    return parse_qs(urlparse(request.url).query)


def _record(**overrides) -> dict:
    record = {
        "transcript_id": TRANSCRIPT_ID,
        "status": "done",
        "status_text": None,
        "source": "link",
        "title": "Episode 12",
        "language": "en",
        "duration_seconds": 1820,
        "credits_charged": 93,
        "created_at": "2026-12-23T06:56:54.626Z",
        "finished_at": "2026-12-23T06:58:11.579Z",
        "error": None,
        "text": "Welcome back to the show...",
    }
    record.update(overrides)
    return record


@pytest.fixture
def client() -> Client:
    return Client(api_key="sk_live_test_key")


@responses.activate
def test_transcribe_file_posts_json_body(client: Client):
    started = {"transcript_id": TRANSCRIPT_ID, "status": "queued"}
    responses.add(responses.POST, f"{BASE_URL}/files/transcribe", json={"success": True, "data": started}, status=202)

    result = client.transcribe_file(
        FILE_URL,
        title="Episode 12",
        language="en",
        callback_url="https://hooks.zapier.com/hooks/standard/1/abc",
    )

    assert result == started
    request = responses.calls[0].request
    assert urlparse(request.url).path == "/api/v1/files/transcribe"
    assert request.headers["Authorization"] == "Bearer sk_live_test_key"
    assert json.loads(request.body) == {
        "url": FILE_URL,
        "title": "Episode 12",
        "language": "en",
        "callback_url": "https://hooks.zapier.com/hooks/standard/1/abc",
    }


@responses.activate
def test_transcribe_file_omits_unset_options(client: Client):
    responses.add(
        responses.POST,
        f"{BASE_URL}/files/transcribe",
        json={"success": True, "data": {"transcript_id": TRANSCRIPT_ID, "status": "queued"}},
        status=202,
    )
    client.transcribe_file(FILE_URL)
    assert json.loads(responses.calls[0].request.body) == {"url": FILE_URL}


@responses.activate
def test_transcribe_file_bad_link_raises(client: Client):
    responses.add(
        responses.POST,
        f"{BASE_URL}/files/transcribe",
        json={"success": False, "code": "BAD_LINK", "message": "Use GET /transcript for YouTube links."},
        status=400,
    )
    with pytest.raises(GetYouTubeTranscriptError) as exc_info:
        client.transcribe_file("https://www.youtube.com/watch?v=jNQXAC9IVRw")
    assert exc_info.value.code == "BAD_LINK"
    assert exc_info.value.status_code == 400


@responses.activate
def test_get_file_transcript_sends_id_and_format(client: Client):
    record = _record(text="1\n00:00:00,000 --> 00:00:04,000\nWelcome back to the show...\n")
    responses.add(responses.GET, f"{BASE_URL}/files/transcript", json={"success": True, "data": record}, status=200)

    assert client.get_file_transcript(TRANSCRIPT_ID, format="srt") == record
    request = responses.calls[0].request
    assert urlparse(request.url).path == "/api/v1/files/transcript"
    assert _query(request) == {"id": [TRANSCRIPT_ID], "format": ["srt"]}
    assert request.headers["Authorization"] == "Bearer sk_live_test_key"


@responses.activate
def test_get_file_transcript_omits_format_by_default(client: Client):
    responses.add(
        responses.GET, f"{BASE_URL}/files/transcript", json={"success": True, "data": _record()}, status=200
    )
    client.get_file_transcript(TRANSCRIPT_ID)
    assert _query(responses.calls[0].request) == {"id": [TRANSCRIPT_ID]}


@responses.activate
def test_get_file_transcript_returns_failed_record_without_raising(client: Client):
    failed = _record(
        status="failed",
        duration_seconds=None,
        credits_charged=0,
        error={"code": "NO_SPEECH", "message": "No speech was found in this file."},
        text=None,
    )
    responses.add(responses.GET, f"{BASE_URL}/files/transcript", json={"success": True, "data": failed}, status=200)

    result = client.get_file_transcript(TRANSCRIPT_ID)
    assert result["status"] == "failed"
    assert result["error"]["code"] == "NO_SPEECH"
    assert result["text"] is None


@responses.activate
def test_get_file_transcript_not_found_raises(client: Client):
    responses.add(
        responses.GET,
        f"{BASE_URL}/files/transcript",
        json={"success": False, "code": "NOT_FOUND", "message": "No transcript with this id."},
        status=404,
    )
    with pytest.raises(GetYouTubeTranscriptError) as exc_info:
        client.get_file_transcript(TRANSCRIPT_ID)
    assert exc_info.value.code == "NOT_FOUND"
    assert exc_info.value.status_code == 404


@responses.activate
def test_list_file_transcripts_sends_filters(client: Client):
    data = {"transcripts": [_record()]}
    responses.add(responses.GET, f"{BASE_URL}/files", json={"success": True, "data": data}, status=200)

    assert client.list_file_transcripts(status="done", limit=10, include_text=True) == data
    request = responses.calls[0].request
    assert urlparse(request.url).path == "/api/v1/files"
    assert _query(request) == {"status": ["done"], "limit": ["10"], "include_text": ["true"]}
    assert request.headers["Authorization"] == "Bearer sk_live_test_key"


@responses.activate
def test_list_file_transcripts_sends_no_params_by_default(client: Client):
    data = {"transcripts": [_record(text=None)]}
    responses.add(responses.GET, f"{BASE_URL}/files", json={"success": True, "data": data}, status=200)

    assert client.list_file_transcripts() == data
    assert urlparse(responses.calls[0].request.url).query == ""
