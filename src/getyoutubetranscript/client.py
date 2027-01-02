"""HTTP client for the GetYouTubeTranscript REST API.

API reference: https://getyoutubetranscript.com/docs
OpenAPI spec:  https://getyoutubetranscript.com/openapi.json
"""

from __future__ import annotations

import time
from typing import Any, Literal, Optional, Sequence, Union

import requests

from .exceptions import GetYouTubeTranscriptError
from .types import (
    BatchData,
    BatchItem,
    ChannelAbout,
    ChannelBanner,
    ChannelHistory,
    ChannelPlaylistsPage,
    ChannelPostsPage,
    ChannelSort,
    ChannelTab,
    FileTranscript,
    FileTranscriptFormat,
    FileTranscriptList,
    FileTranscriptStarted,
    RelatedVideosData,
    TikTokTranscript,
    TranscriptData,
    TranscriptJob,
    TranscriptJobResult,
    TranscriptLanguagesData,
    TranscriptMode,
    TranscriptResult,
    VideoCommentsPage,
    VideoDetails,
    VideoDislikesData,
)

DEFAULT_BASE_URL = "https://getyoutubetranscript.com/api/v1"
DEFAULT_TIMEOUT = 30.0


def _int_or_none(value: Optional[str]) -> Optional[int]:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


def _clean(params: dict[str, Any]) -> dict[str, Any]:
    """Drop ``None`` values so optional query params are omitted entirely."""
    return {k: v for k, v in params.items() if v is not None}


def _send(
    session: requests.Session,
    method: str,
    url: str,
    *,
    headers: Optional[dict[str, str]] = None,
    params: Optional[dict[str, Any]] = None,
    json_body: Optional[dict[str, Any]] = None,
    timeout: float,
) -> dict[str, Any]:
    """Send one HTTP request and return the parsed JSON body (see :func:`_send_full`)."""
    payload, _response = _send_full(
        session, method, url, headers=headers, params=params, json_body=json_body, timeout=timeout
    )
    return payload


def _user_agent(session: requests.Session) -> dict[str, str]:
    """Name this package in our server logs, unless the caller's session already names itself."""
    from . import __version__

    if session.headers.get("User-Agent") != requests.utils.default_user_agent():
        return {}
    return {"User-Agent": f"getyoutubetranscript-python/{__version__}"}


def _send_full(
    session: requests.Session,
    method: str,
    url: str,
    *,
    headers: Optional[dict[str, str]] = None,
    params: Optional[dict[str, Any]] = None,
    json_body: Optional[dict[str, Any]] = None,
    timeout: float,
) -> tuple[dict[str, Any], requests.Response]:
    """Send one HTTP request and return the parsed JSON body and the response.

    Shared by :class:`Client` (authenticated endpoints) and the module-level
    ``signup``/``verify_signup`` helpers (no API key needed), so request
    sending and error parsing live in exactly one place.

    Raises:
        GetYouTubeTranscriptError: on any network failure, non-2xx status, or
            a 2xx response whose body is ``{"success": false, ...}``.
    """
    try:
        response = session.request(
            method,
            url,
            headers={**_user_agent(session), **(headers or {})},
            params=params,
            json=json_body,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise GetYouTubeTranscriptError(
            code="NETWORK_ERROR",
            message=str(exc),
            status_code=0,
        ) from exc

    try:
        payload = response.json()
    except ValueError:
        payload = None

    if not response.ok or not isinstance(payload, dict) or payload.get("success") is False:
        code = "UNKNOWN_ERROR"
        message = f"Request failed with HTTP status {response.status_code}"
        if isinstance(payload, dict):
            code = payload.get("code", code)
            message = payload.get("message", message)
        raise GetYouTubeTranscriptError(
            code=code,
            message=message,
            status_code=response.status_code,
            response_body=payload if isinstance(payload, dict) else None,
        )

    return payload, response


class Client:
    """Authenticated client for the GetYouTubeTranscript API.

    Args:
        api_key: Your API key (``sk_live_...``). Create one at
            https://getyoutubetranscript.com/dashboard, or call
            :func:`signup` then :func:`verify_signup` from this module to
            create an account and key by email (no key needed for either).
        base_url: Override the API base URL. Defaults to the production
            endpoint; mainly useful for testing against a local/staging copy.
        timeout: Per-request timeout in seconds.
        session: Bring your own ``requests.Session`` (e.g. for connection
            pooling or custom retry/adapter configuration). One is created
            for you otherwise.

    Every method costs 1 credit unless its docstring says "free" - failed
    and rate-limited requests are never charged. Every method raises
    :class:`~getyoutubetranscript.GetYouTubeTranscriptError` on failure.
    """

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        session: Optional[requests.Session] = None,
    ) -> None:
        if not api_key:
            raise ValueError("api_key is required")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = session or requests.Session()

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        payload, _response = self._get_full(path, params)
        return payload

    def _get_full(self, path: str, params: dict[str, Any]) -> tuple[dict[str, Any], requests.Response]:
        return _send_full(
            self._session,
            "GET",
            f"{self.base_url}{path}",
            headers=self._headers(),
            params=_clean(params),
            timeout=self.timeout,
        )

    def _post(
        self, path: str, body: dict[str, Any], *, extra_headers: Optional[dict[str, str]] = None
    ) -> dict[str, Any]:
        return _send(
            self._session,
            "POST",
            f"{self.base_url}{path}",
            headers={**self._headers(), **(extra_headers or {})},
            json_body=_clean(body),
            timeout=self.timeout,
        )

    # -- transcript -----------------------------------------------------

    def get_transcript(
        self,
        video: str,
        *,
        language: Optional[str] = None,
        timestamps: bool = False,
        translate: Optional[str] = None,
        mode: Optional[TranscriptMode] = None,
        poll_interval: Optional[float] = None,
        wait_timeout: float = 1800.0,
    ) -> TranscriptData:
        """Get a YouTube video's transcript, plus title/author/thumbnail. 1 credit.

        Args:
            video: Full or short YouTube video URL, or an 11-character video ID.
            language: Caption language code (e.g. ``"en"``, ``"es"``). Defaults
                to the API's default of ``"en"`` when omitted. ``"original"``
                gets the language spoken in the video, not a dub or a
                translation. With an AI
                ``mode``, the language spoken in the video; omit it to use the
                video's own audio language.
            timestamps: When ``True``, also return per-line timing in
                ``segments``. Same 1 credit. The query param is only sent when
                this is ``True``.
            translate: Language code to machine-translate the transcript into
                (e.g. ``"es"``, ``"de"``, ``"zh-CN"``). Each caption line is
                translated in place, so ``segments`` timings stay aligned. The
                result adds ``translated_to``; ``language_code`` stays the
                source track. Same 1 credit. Cannot be combined with
                ``mode="generate"`` or ``mode="auto"``. Only sent when given.
            mode: ``"native"`` (the API default: captions only, 1 credit),
                ``"auto"`` (captions if the video has any, otherwise an AI
                speech-to-text transcript) or ``"generate"`` (always AI). An
                AI transcript costs 3 credits per minute of video, rounded up,
                minimum 3; reading your own again within 24 hours costs 0.
                Only sent when given.
            poll_interval: Seconds between job polls when an AI transcript is
                still being made. Defaults to the job's
                ``poll_interval_seconds`` (5).
            wait_timeout: Give up waiting for an AI transcript job after this
                many seconds (default 30 minutes). The job keeps running; use
                :meth:`start_transcript` to get the job without waiting.

        Returns:
            dict with keys ``video_id``, ``language_code`` (the caption track
            actually returned), ``requested_language``, ``caption_type``
            (``"manual"`` for creator captions, ``"auto"`` for speech
            recognition, ``"ai"`` for an AI transcript, ``None`` if unknown),
            ``title``, ``author_name``, ``author_url``, ``thumbnail_url``,
            ``transcript`` (one block of text), ``word_count``, ``cached`` and
            ``fetched_at``. With ``timestamps=True`` it also has ``segments``,
            a list of ``{"start": float, "duration": float, "text": str}``
            (seconds), one per caption line. AI transcripts also have
            ``source`` (``"ai"``) and ``duration_seconds``, and no ``cached``.
            With ``translate`` it also has ``translated_to``. When known, it
            has ``original_language``, the language spoken in the video, and
            for videos with automatic captions in several languages
            ``automatic_caption_languages``.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                the video has no transcript/captions available. With an AI
                mode also ``PAYMENT_REQUIRED`` (402, with ``credits_required``),
                ``LIVE_STREAM`` / ``TOO_LONG`` / ``AUDIO_UNAVAILABLE`` (422),
                ``TOO_MANY_JOBS`` (429) and ``AI_FAILED`` (502). Credits for a
                failed AI transcript are refunded automatically. With
                ``translate`` also ``UPSTREAM_RATE_LIMITED`` (429, a temporary
                capacity limit; safe to retry with back-off).
            TimeoutError: if an AI transcript job isn't done within
                ``wait_timeout``.
        """
        result = self.start_transcript(
            video, language=language, timestamps=timestamps, translate=translate, mode=mode
        )
        if result["data"] is not None:
            return result["data"]
        job = result.get("job")
        if not job:
            raise GetYouTubeTranscriptError(
                code="UNKNOWN_ERROR", message="Answer had no transcript and no job", status_code=0
            )
        return self.wait_for_transcript(
            job, timestamps=timestamps, poll_interval=poll_interval, timeout=wait_timeout
        )

    def start_transcript(
        self,
        video: str,
        *,
        language: Optional[str] = None,
        timestamps: bool = False,
        translate: Optional[str] = None,
        mode: Optional[TranscriptMode] = None,
    ) -> TranscriptResult:
        """Make one ``GET /transcript`` call without waiting for an AI job.

        Takes the same arguments and costs the same as :meth:`get_transcript`.

        Returns:
            dict with ``data`` (the transcript, or ``None`` while an AI
            transcript is still being made), ``job`` (present on a 202, to
            poll with :meth:`get_transcript_job` or
            :meth:`wait_for_transcript`) and ``credits_charged`` (the
            ``X-Credits-Charged`` header, sent on ``mode="auto"|"generate"``
            answers; ``None`` when absent).
        """
        payload, response = self._get_full(
            "/transcript",
            {
                "v": video,
                "language": language,
                "timestamps": "true" if timestamps else None,
                "translate": translate,
                "mode": mode,
            },
        )
        result: TranscriptResult = {
            "data": payload.get("data"),
            "credits_charged": _int_or_none(response.headers.get("X-Credits-Charged")),
        }
        if payload.get("job"):
            result["job"] = payload["job"]
        return result

    def get_transcript_job(self, job_id: str, *, timestamps: bool = False) -> TranscriptJobResult:
        """Status or result of an AI transcript job. Free.

        Only the account that started the job can read it. Jobs are kept 7 days.

        Args:
            job_id: The ``job_id`` from a 202 answer of :meth:`start_transcript`.
            timestamps: Include ``segments`` in the finished transcript.

        Returns:
            dict with ``data`` (the transcript, or ``None`` while the job is
            ``"queued"`` or ``"running"``) and ``job``.

        Raises:
            GetYouTubeTranscriptError: the job's own error if it failed (e.g.
                ``AI_FAILED``, ``AUDIO_UNAVAILABLE``, ``UPSTREAM_UNAVAILABLE``
                (503); credits are refunded),
                or ``JOB_NOT_FOUND`` (HTTP 404).
        """
        payload = self._get(
            "/transcript/jobs", {"id": job_id, "timestamps": "true" if timestamps else None}
        )
        return {"data": payload.get("data"), "job": payload["job"]}

    def wait_for_transcript(
        self,
        job: Union[str, TranscriptJob],
        *,
        timestamps: bool = False,
        poll_interval: Optional[float] = None,
        timeout: float = 1800.0,
    ) -> TranscriptData:
        """Poll an AI transcript job until it is done and return the transcript. Free.

        Args:
            job: The ``job`` dict from :meth:`start_transcript`, or its ``job_id``.
            timestamps: Include ``segments`` in the transcript.
            poll_interval: Seconds between polls. Defaults to the job's
                ``poll_interval_seconds`` (5).
            timeout: Give up after this many seconds (default 30 minutes).

        Raises:
            GetYouTubeTranscriptError: the job's error if it failed.
            TimeoutError: if the job isn't done within ``timeout``. The job
                keeps running and can be polled again later.
        """
        job_id = job if isinstance(job, str) else job["job_id"]
        interval = poll_interval
        if interval is None:
            interval = 5.0 if isinstance(job, str) else float(job.get("poll_interval_seconds") or 5)
        deadline = time.monotonic() + timeout
        while True:
            result = self.get_transcript_job(job_id, timestamps=timestamps)
            if result["data"] is not None:
                return result["data"]
            current = result["job"]
            if current.get("status") == "failed":
                error = current.get("error") or {}
                raise GetYouTubeTranscriptError(
                    code=error.get("code") or "AI_FAILED",
                    message=error.get("message") or "The AI transcript could not be made. Credits are refunded.",
                    status_code=0,
                    response_body={"success": False, "job": current},
                )
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    f"AI transcript job {job_id} not done after {timeout:g}s "
                    f"(status {current.get('status')}). Poll it later with get_transcript_job()."
                )
            time.sleep(min(interval, remaining))

    def get_transcript_languages(self, video: str) -> TranscriptLanguagesData:
        """List the caption languages a video offers, before fetching one. Costs 1 credit.

        Args:
            video: Full or short YouTube video URL, or an 11-character video ID.

        Returns:
            dict with ``video_id``, ``default_language_code`` (what
            :meth:`get_transcript` returns with no ``language``; ``None``
            without captions) and ``languages``: one
            ``{"language_code", "name", "caption_type"}`` per language and
            caption type (``"manual"`` or ``"auto"``). Empty when the video has
            captions turned off.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="VIDEO_UNAVAILABLE"`` (HTTP
                404) for a private or removed video.
        """
        payload = self._get("/transcript/languages", {"v": video})
        return payload["data"]

    # -- batch --------------------------------------------------------------

    def create_batch(
        self,
        videos: Sequence[str],
        *,
        language: Optional[str] = None,
        timestamps: bool = False,
        webhook_url: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> BatchData:
        """Queue transcripts for up to 100 videos in one call. Free to submit.

        Returns immediately; transcripts are fetched in the background. 1
        credit is charged per video that returns a transcript, and failed
        videos are never charged. Duplicate videos are fetched once. Follow
        with :meth:`wait_for_batch` (or :meth:`get_batch`), or pass
        ``webhook_url`` to be notified when it finishes.

        Args:
            videos: 1-100 video URLs or 11-character IDs.
            language: Caption language code for every video, or ``"original"``
                for the language spoken in each. Defaults to ``"en"``.
            timestamps: Include per-line ``segments`` in the results.
            webhook_url: Public https URL (port 443) that receives a signed
                ``batch.completed`` POST. Check it with
                :func:`~getyoutubetranscript.verify_webhook_signature` and the
                ``webhook_secret`` returned here.
            idempotency_key: Sent as the ``Idempotency-Key`` header: retrying
                with the same key returns the original batch instead of
                creating (and charging for) a second one.

        Returns:
            dict with ``batch_id``, ``status`` (``"queued"``), counts,
            ``results_url``, and ``webhook_secret`` when ``webhook_url`` was
            given (shown once).

        Raises:
            ValueError: if ``videos`` is empty.
            GetYouTubeTranscriptError: e.g. ``code="TOO_MANY_BATCHES"`` (HTTP
                429) with 5 batches still running, ``code="PAYMENT_REQUIRED"``
                (HTTP 402) with no credits left.
        """
        if not videos:
            raise ValueError("create_batch() requires at least one video")
        payload = self._post(
            "/batch",
            {
                "videos": list(videos),
                "language": language,
                "timestamps": True if timestamps else None,
                "webhook_url": webhook_url,
            },
            extra_headers={"Idempotency-Key": idempotency_key} if idempotency_key else None,
        )
        return payload["data"]

    def get_batch(self, batch_id: str, *, offset: int = 0, limit: int = 20) -> BatchData:
        """Get a batch's status and one page of its results. Free.

        Args:
            batch_id: The ``batch_id`` from :meth:`create_batch`.
            offset: Number of items to skip.
            limit: Items per page, 1-50.

        Returns:
            dict with ``status``, counts, ``credits_charged``, ``items`` (in
            submission order; succeeded items have the same fields as
            :meth:`get_transcript` minus ``cached``, failed items an
            ``error_code``), and ``next_offset`` (``None`` on the last page).

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="NOT_FOUND"`` (HTTP 404) for
                an unknown id or a batch older than 7 days.
        """
        payload = self._get("/batch", {"id": batch_id, "offset": offset, "limit": limit})
        return payload["data"]

    def wait_for_batch(
        self,
        batch_id: str,
        *,
        poll_interval: float = 3.0,
        timeout: float = 900.0,
        page_size: int = 50,
    ) -> BatchData:
        """Poll until a batch completes, then return it with every item. Free.

        Args:
            batch_id: The ``batch_id`` from :meth:`create_batch`.
            poll_interval: Seconds between status checks.
            timeout: Give up after this many seconds.
            page_size: Items fetched per request once complete, 1-50.

        Returns:
            The batch dict from :meth:`get_batch`, with ``items`` holding all
            items and ``next_offset`` set to ``None``.

        Raises:
            TimeoutError: if the batch hasn't completed within ``timeout``.
            GetYouTubeTranscriptError: on API failure.
        """
        deadline = time.monotonic() + timeout
        batch = self.get_batch(batch_id, limit=1)
        while batch["status"] != "completed":
            if time.monotonic() >= deadline:
                raise TimeoutError(f"batch {batch_id} not completed after {timeout:g}s ({batch['pending']} pending)")
            time.sleep(poll_interval)
            batch = self.get_batch(batch_id, limit=1)

        items: list[BatchItem] = []
        offset: Optional[int] = 0
        while offset is not None:
            page = self.get_batch(batch_id, offset=offset, limit=page_size)
            items.extend(page["items"])
            offset = page["next_offset"]
            batch = page
        return {**batch, "items": items, "next_offset": None}

    # -- search -----------------------------------------------------------

    def search(
        self,
        query: Optional[str] = None,
        *,
        page_token: Optional[str] = None,
        type: Optional[str] = None,
        country: Optional[str] = None,
        language: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> dict[str, Any]:
        """Search YouTube for videos or channels. 1 credit.

        Args:
            query: Search query. Required for a first page unless
                ``page_token`` is given.
            page_token: The ``continuation_token`` from a previous response,
                to fetch the next page. Treat as opaque - don't construct it
                yourself. Expires after 24 hours.
            type: Restrict results to ``"video"`` (default) or ``"channel"``.
                Never mixes both kinds in one response.
            country: Two-letter region code, e.g. ``"us"``.
            language: Result language hint, e.g. ``"en"``.
            limit: Max results to return for this page.

        Returns:
            dict with ``query``, and either ``video_results`` or
            ``channel_results`` depending on ``type``, plus
            ``continuation_token`` for the next page (missing or ``None`` when
            there are no more pages, so read it with ``.get()``).

        Raises:
            ValueError: if neither ``query`` nor ``page_token`` is given.
            GetYouTubeTranscriptError: on API failure.
        """
        if not query and not page_token:
            raise ValueError("search() requires either 'query' or 'page_token'")
        payload = self._get(
            "/search",
            {
                "q": query,
                "page_token": page_token,
                "type": type,
                "country": country,
                "language": language,
                "limit": limit,
            },
        )
        return payload["data"]

    # -- channels -----------------------------------------------------------

    def resolve_channel(self, handle: str) -> dict[str, Any]:
        """Resolve a channel @handle, URL, or ``UC...`` id to its channel ID. Costs 1 credit.

        Args:
            handle: Channel ``@handle``, a channel URL, or an existing
                ``UC...`` channel id.

        Returns:
            dict with ``channel_id``, ``title``, ``handle``, ``resolved_via``.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                no channel matches.
        """
        payload = self._get("/resolve", {"handle": handle})
        return payload["data"]

    def get_channel_latest(self, channel: str) -> dict[str, Any]:
        """Get a channel's details plus its 15 newest uploads. Costs 1 credit.

        For the complete, paginated upload history use
        :meth:`list_channel_videos` instead.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id.

        Returns:
            dict with ``channel`` (id, title, handle, description, subscribers,
            videos, avatar) and ``videos_sections`` (the 15 newest uploads).
            The field set may grow over time - treat it as loosely typed.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                the channel doesn't exist.
        """
        payload = self._get("/channel/latest", {"channel": channel})
        return payload["data"]

    def search_channel(
        self,
        channel: Optional[str] = None,
        query: Optional[str] = None,
        *,
        continuation: Optional[str] = None,
    ) -> dict[str, Any]:
        """Search within one channel's videos. 1 credit.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id. Required for a
                first page unless ``continuation`` is given.
            query: Query to search within the channel. Required for a first
                page unless ``continuation`` is given.
            continuation: Continuation token from a previous response's
                ``continuation_token``, to fetch the next page.

        Returns:
            dict with ``videos`` (list), ``has_more`` (bool), and
            ``continuation_token`` (present when ``has_more`` is true).

        Raises:
            ValueError: if ``continuation`` is not given and either
                ``channel`` or ``query`` is missing.
            GetYouTubeTranscriptError: on API failure.
        """
        if not continuation and (not channel or not query):
            raise ValueError(
                "search_channel() requires either 'continuation', or both "
                "'channel' and 'query'"
            )
        payload = self._get(
            "/channel/search",
            {"channel": channel, "q": query, "continuation": continuation},
        )
        return payload["data"]

    def _get_channel_page(
        self,
        method: str,
        path: str,
        channel: Optional[str],
        continuation: Optional[str],
        **first_page_params: Optional[str],
    ) -> Any:
        """Shared by the paged channel lists. ``first_page_params`` are dropped
        when continuing, because the continuation token already carries them."""
        if not channel and not continuation:
            raise ValueError(f"{method}() requires either 'channel' or 'continuation'")
        params: dict[str, Any] = {"channel": channel, "continuation": continuation}
        if not continuation:
            params.update(first_page_params)
        return self._get(path, params)["data"]

    def list_channel_videos(
        self,
        channel: Optional[str] = None,
        *,
        continuation: Optional[str] = None,
        tab: Optional[ChannelTab] = None,
        sort: Optional[ChannelSort] = None,
    ) -> dict[str, Any]:
        """List every video a channel has ever uploaded (paginated). 1 credit.

        By default this is the channel's full ``/videos`` tab - not just the 15
        newest uploads :meth:`get_channel_latest` returns. Use ``tab`` for its
        Shorts or Live streams, and ``sort`` for its most popular or oldest.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id. Required for a
                first page unless ``continuation`` is given.
            continuation: Continuation token from a previous response's
                ``continuation_token``, to fetch the next page.
            tab: ``"videos"`` (default), ``"shorts"``, or ``"streams"`` (the
                Live tab). First page only; ignored with ``continuation``.
            sort: ``"latest"`` (default), ``"popular"``, or ``"oldest"``. First
                page only; ignored with ``continuation``.

        Returns:
            dict with ``videos`` (list), ``has_more`` (bool), and
            ``continuation_token`` (present when ``has_more`` is true).

        Raises:
            ValueError: if neither ``channel`` nor ``continuation`` is given.
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                the channel doesn't exist.
        """
        return self._get_channel_page(
            "list_channel_videos", "/channel/videos", channel, continuation, tab=tab, sort=sort
        )

    def list_channel_playlists(
        self, channel: Optional[str] = None, *, continuation: Optional[str] = None
    ) -> ChannelPlaylistsPage:
        """List a channel's playlists (paginated). 1 credit.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id. Required for a
                first page unless ``continuation`` is given.
            continuation: Continuation token from a previous response's
                ``continuation_token``, to fetch the next page.

        Returns:
            dict with ``playlists`` (each with ``id``, ``title``, ``link``,
            ``video_count`` and more), ``has_more`` (bool), and
            ``continuation_token`` (``None`` on the last page). Pass an
            ``id`` to :meth:`get_playlist` to list its videos.

        Raises:
            ValueError: if neither ``channel`` nor ``continuation`` is given.
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                the channel doesn't exist.
        """
        return self._get_channel_page(
            "list_channel_playlists", "/channel/playlists", channel, continuation
        )

    def list_channel_posts(
        self, channel: Optional[str] = None, *, continuation: Optional[str] = None
    ) -> ChannelPostsPage:
        """List a channel's community posts (paginated). 1 credit.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id. Required for a
                first page unless ``continuation`` is given.
            continuation: Continuation token from a previous response's
                ``continuation_token``, to fetch the next page.

        Returns:
            dict with ``posts`` (each with ``id``, ``url``, ``text``,
            ``links``, ``published_time``, ``likes``, ``comments`` and, when
            present, an ``attachment``), ``has_more`` (bool), and
            ``continuation_token`` (``None`` on the last page).

        Raises:
            ValueError: if neither ``channel`` nor ``continuation`` is given.
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                the channel doesn't exist.
        """
        return self._get_channel_page("list_channel_posts", "/channel/posts", channel, continuation)

    def get_channel_banner(self, channel: str) -> ChannelBanner:
        """Get a channel's banner and avatar image URLs. 1 credit.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id.

        Returns:
            dict with ``channel_id``, ``handle``, ``title``, ``avatar``,
            ``has_banner`` and, when the channel has one, ``banner`` holding
            the ``original`` and ``largest`` URLs plus every crop in ``sizes``.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                the channel doesn't exist.
        """
        return self._get("/channel/banner", {"channel": channel})["data"]

    def get_channel_about(self, channel: str) -> ChannelAbout:
        """Get a channel's About panel. 1 credit.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id.

        Returns:
            dict with ``channel_id``, ``handle``, ``subscribers`` (rounded by
            YouTube), ``total_views`` (exact lifetime views), ``videos`` (exact
            count), ``joined_date`` (``YYYY-MM-DD``, as YouTube shows it in
            UTC), ``joined_text`` (e.g. ``"Joined Mar 21, 2008"``), ``country``
            and ``links`` (each ``{title, url}``). The numbers and
            ``joined_date`` are ``None`` when hidden.

        Raises:
            GetYouTubeTranscriptError: ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP
                404) if the channel doesn't exist. Not charged.
        """
        return self._get("/channel/about", {"channel": channel})["data"]

    def get_channel_history(self, channel: str, days: Optional[int] = None) -> ChannelHistory:
        """Get a channel's daily subscribers, total views and video count. 1 credit.

        Tracking starts the first time anyone looks a channel up: for a
        channel not tracked before, this call records today's numbers as the
        first point, and one point is added per day from then on.

        Args:
            channel: Channel ``@handle``, URL, or ``UC...`` id.
            days: How many days back to return, 1-3650. The API defaults to 365.

        Returns:
            dict with ``channel_id``, ``tracking_since`` (first tracked day,
            ``YYYY-MM-DD``)
            and ``points``: one ``{date, subscribers, total_views, videos}``
            per UTC day, oldest first.

        Raises:
            GetYouTubeTranscriptError: e.g. HTTP 404 if the channel doesn't
                exist.
        """
        return self._get("/channel/history", {"channel": channel, "days": days})["data"]

    # -- videos -------------------------------------------------------------

    def get_related_videos(self, video: str) -> RelatedVideosData:
        """Get the videos YouTube suggests next to a video. 1 credit.

        Args:
            video: Full or short YouTube video URL, or an 11-character video ID.

        Returns:
            dict with ``video_id`` and ``related``, a list of videos each with
            ``id``, ``title``, ``link``, ``channel``, ``views``,
            ``published_time``, ``length`` and ``thumbnail``.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="VIDEO_UNAVAILABLE"`` (HTTP
                404) for a private or removed video.
        """
        return self._get("/video/related", {"v": video})["data"]

    def get_video_dislikes(self, video: str) -> VideoDislikesData:
        """Get estimated likes and dislikes for a video. 1 credit.

        YouTube no longer publishes dislikes, so every number here is an
        estimate (``estimated`` is always ``True``).

        Args:
            video: Full or short YouTube video URL, or an 11-character video ID.

        Returns:
            dict with ``video_id``, ``likes``, ``dislikes``, ``rating`` (out of
            5), ``view_count``, ``raw_likes``, ``raw_dislikes``, ``deleted``,
            ``estimated`` and ``source``.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="VIDEO_UNAVAILABLE"`` (HTTP
                404) for a private or removed video.
        """
        return self._get("/video/dislikes", {"v": video})["data"]

    def get_video_details(self, video: str) -> VideoDetails:
        """Get a video's title, description, channel, stats and tags. 1 credit.

        Args:
            video: Full or short YouTube video URL, or an 11-character video ID.

        Returns:
            dict with ``video_id``, ``title``, ``description``, ``channel``
            (``id``, ``name``, ``subscribers``, ``thumbnail``), ``views`` (exact
            digit string), ``likes`` (rounded label such as ``"19M"``),
            ``upload_date``, ``duration`` (seconds), ``duration_formatted``,
            ``thumbnails``, ``is_live``, ``is_private`` and ``keywords``.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="VIDEO_UNAVAILABLE"`` (HTTP
                404) for a private or removed video.
        """
        return self._get("/video", {"v": video})["data"]

    def get_video_comments(
        self, video: str, continuation: Optional[str] = None
    ) -> VideoCommentsPage:
        """Get a page of a video's top comments (paginated). 1 credit per page.

        Unlike the channel lists, the next page needs the same ``video`` as
        well as ``continuation``: the token does not replace it.

        Args:
            video: Full or short YouTube video URL, or an 11-character video ID.
                Required on every page.
            continuation: Continuation token from a previous response's
                ``continuation_token``, to fetch the next page, or a comment's
                ``replies_next_page_token``, to read its first replies (up to 10).

        Returns:
            dict with ``video_id``, ``comments`` (each with ``comment_id``,
            ``link``, ``channel``, ``published_date``, ``text``, ``likes``,
            ``replies`` and, when it has replies,
            ``replies_next_page_token``), ``has_more`` (bool), and ``continuation_token``
            (``None`` on the last page).

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="COMMENTS_DISABLED"`` (HTTP
                404) when comments are turned off or the video doesn't exist,
                or ``code="CURSOR_EXPIRED"`` (HTTP 400) for a token older than
                24 hours.
        """
        return self._get("/video/comments", {"v": video, "continuation": continuation})["data"]

    # -- playlists -----------------------------------------------------------

    def get_playlist(
        self, list_id: Optional[str] = None, *, continuation: Optional[str] = None
    ) -> dict[str, Any]:
        """List every video in a playlist (paginated). 1 credit.

        Args:
            list_id: Playlist ID or URL. Required for a first page unless
                ``continuation`` is given.
            continuation: Continuation token from a previous response's
                ``continuation_token``, to fetch the next page.

        Returns:
            dict with ``playlist_id``, ``title``, ``videos`` (list),
            ``has_more`` (bool), and ``continuation_token`` (present when
            ``has_more`` is true).

        Raises:
            ValueError: if neither ``list_id`` nor ``continuation`` is given.
            GetYouTubeTranscriptError: e.g. ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404) if
                the playlist is missing, private, or deleted.
        """
        if not list_id and not continuation:
            raise ValueError("get_playlist() requires either 'list_id' or 'continuation'")
        payload = self._get("/playlist", {"list": list_id, "continuation": continuation})
        return payload["data"]

    # -- tiktok --------------------------------------------------------------

    def get_tiktok_transcript(self, url: str) -> TikTokTranscript:
        """Get a TikTok video's captions with timestamps. 1 credit.

        Args:
            url: TikTok video URL, a short link such as
                ``https://vm.tiktok.com/...``, or the numeric video ID.

        Returns:
            dict with ``video_id``, ``author`` (handle without the ``@``),
            ``description`` (up to 500 characters), ``language`` (e.g.
            ``"eng-US"``), ``auto_generated`` (bool), and ``segments`` (each
            with ``start`` in seconds and ``text``; no ``duration``).

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="INVALID_URL"`` (HTTP 400)
                for something that isn't a TikTok video, or
                ``code="TRANSCRIPT_NOT_FOUND"`` (HTTP 404, not charged) when
                the video has no captions or doesn't exist.
        """
        return self._get("/tiktok/transcript", {"url": url})["data"]

    # -- your audio and video files --------------------------------------

    def transcribe_file(
        self,
        url: str,
        *,
        title: Optional[str] = None,
        language: Optional[str] = None,
        callback_url: Optional[str] = None,
    ) -> FileTranscriptStarted:
        """Start a speech-to-text transcript of an audio or video file from a link.

        Returns at once (HTTP 202); read the result with
        :meth:`get_file_transcript`. Costs 3 credits per minute of audio,
        rounded up, charged when the transcript is done. A failed transcript
        is not charged. Files up to 2 GB or 4 hours.

        Args:
            url: Direct https link to the audio or video file. Not a web page
                and not a YouTube link (use :meth:`get_transcript` for YouTube).
            title: Up to 200 characters. Defaults to the file name in the link.
            language: Language code such as ``"en"``. Detected when omitted.
            callback_url: A Zapier callback address
                (``https://hooks.zapier.com/...`` only). The finished or failed
                record is POSTed there once, in the same shape as
                :meth:`get_file_transcript` returns.

        Returns:
            dict with ``transcript_id`` and ``status`` (``"queued"``).

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="BAD_LINK"`` (HTTP 400) for
                a link that isn't https, is a web page or is a YouTube link,
                ``code="BAD_REQUEST"`` (HTTP 400), or
                ``code="PAYMENT_REQUIRED"`` (HTTP 402) with no credits left.
        """
        payload = self._post(
            "/files/transcribe",
            {"url": url, "title": title, "language": language, "callback_url": callback_url},
        )
        return payload["data"]

    def get_file_transcript(
        self, transcript_id: str, *, format: Optional[FileTranscriptFormat] = None
    ) -> FileTranscript:
        """Status and text of one file transcript. Free.

        Args:
            transcript_id: The ``transcript_id`` from :meth:`transcribe_file`,
                or of any file transcript on the account.
            format: How ``text`` is written: ``"text"`` (the API default, one
                block), ``"timestamps"``, ``"srt"`` or ``"vtt"``. Only sent
                when given.

        Returns:
            dict with ``transcript_id``, ``status`` (``"queued"``,
            ``"running"``, ``"done"`` or ``"failed"``), ``status_text``,
            ``source`` (``"upload"`` or ``"link"``), ``title``, ``language``,
            ``duration_seconds``, ``credits_charged``, ``created_at``,
            ``finished_at``, ``error`` and ``text``. Every key is present;
            empty ones are ``None``. ``text`` is a string once ``status`` is
            ``"done"``. A failed transcript is returned, not raised: ``status``
            is ``"failed"`` and ``error`` is ``{"code", "message"}`` (e.g.
            ``NO_SPEECH``, ``TOO_LONG`` or ``BAD_LINK``).

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="NOT_FOUND"`` (HTTP 404)
                when no transcript with this id is on the account.
        """
        payload = self._get("/files/transcript", {"id": transcript_id, "format": format})
        return payload["data"]

    def list_file_transcripts(
        self,
        *,
        status: Optional[Literal["done"]] = None,
        limit: Optional[int] = None,
        include_text: bool = False,
    ) -> FileTranscriptList:
        """List the account's file transcripts, newest first. Free.

        Covers transcripts started from any key, the website and the MCP
        connector.

        Args:
            status: ``"done"`` for finished transcripts only, most recently
                finished first. Only sent when given.
            limit: 1-100 (the API default is 20), at most 10 with
                ``include_text``. Only sent when given.
            include_text: Fill in each record's ``text``. The query param is
                only sent when this is ``True``.

        Returns:
            dict with ``transcripts``, a list of the same records as
            :meth:`get_file_transcript` returns (``text`` is ``None`` unless
            ``include_text``).

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="BAD_REQUEST"`` (HTTP 400)
                for invalid parameters.
        """
        payload = self._get(
            "/files",
            {"status": status, "limit": limit, "include_text": "true" if include_text else None},
        )
        return payload["data"]

    # -- account -----------------------------------------------------------

    def get_credits(self) -> dict[str, Any]:
        """Check the remaining credit balance and plan for this API key. Free.

        Returns:
            dict with ``plan_credits_left`` (this period's plan allowance),
            ``topup_credits_left`` (purchased top-ups, spent only once the
            plan allowance is 0), ``total_credits_left`` (the two combined -
            check this one, not ``plan_credits_left`` alone, for the real
            spendable balance), ``plan`` (the plan slug, e.g. ``"free"``,
            ``"monthly"``, ``"starter"`` or ``"lifetime"``; new plans can
            appear, so don't treat it as a closed list), and
            ``rate_limit_per_minute``.

        Raises:
            GetYouTubeTranscriptError: e.g. ``code="MISSING_API_KEY"``
                (HTTP 401) if no API key is provided.
        """
        payload = self._get("/credits", {})
        return payload["data"]


# -- self-serve signup, no API key required --------------------------------


def signup(
    email: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
    session: Optional[requests.Session] = None,
) -> str:
    """Request a 6-digit email OTP to create or access an API key. Free, no key needed.

    Step 1 of the self-serve signup flow. Follow with :func:`verify_signup`
    once the caller has the code from their inbox. The code is valid for 10
    minutes.

    Args:
        email: Address to send the one-time code to.
        base_url: Override the API base URL.
        timeout: Request timeout in seconds.
        session: Optional ``requests.Session`` to reuse.

    Returns:
        The confirmation message string from the API.

    Raises:
        GetYouTubeTranscriptError: e.g. ``code="BAD_REQUEST"`` (HTTP 400) if
            the email is missing or malformed.
    """
    payload = _send(
        session or requests.Session(),
        "POST",
        f"{base_url.rstrip('/')}/signup",
        json_body={"email": email},
        timeout=timeout,
    )
    return payload.get("message", "")


def verify_signup(
    email: str,
    otp: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
    session: Optional[requests.Session] = None,
) -> str:
    """Verify the OTP from :func:`signup` and mint a fresh API key. Free, no key needed.

    Step 2 of the self-serve signup flow. Creates the account if it doesn't
    exist yet, or signs in an existing one, either way returning a freshly
    minted API key.

    Args:
        email: The same address passed to :func:`signup`.
        otp: The 6-digit code the caller received by email.
        base_url: Override the API base URL.
        timeout: Request timeout in seconds.
        session: Optional ``requests.Session`` to reuse.

    Returns:
        The raw API key string (``sk_live_...``). It is shown once here and
        cannot be retrieved again - the caller is responsible for storing it.

    Raises:
        GetYouTubeTranscriptError: e.g. ``code="BAD_REQUEST"`` (HTTP 400) if
            fields are missing or the code is invalid/expired.
    """
    payload = _send(
        session or requests.Session(),
        "POST",
        f"{base_url.rstrip('/')}/signup/verify",
        json_body={"email": email, "otp": otp},
        timeout=timeout,
    )
    return payload["api_key"]
