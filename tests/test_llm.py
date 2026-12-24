"""Tests for strathmark/llm.py — Ollama connection management + Gemini fallback."""

import threading
import time
from unittest import mock

import requests

from strathmark.llm import call_ollama, check_ollama_connection, reset_ollama_status


def test_slow_headers_have_total_deadline_and_retain_bounded_admission(monkeypatch):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import strathmark.llm as llm

    release = threading.Event()
    received = []

    class SlowHeaders(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(self.path)
            self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n")
            self.wfile.flush()
            release.wait(5)
            try:
                self.wfile.write(b'Content-Length: 17\r\n\r\n{"response":"ok"}')
                self.wfile.flush()
            except OSError:
                pass

        def log_message(self, *_):
            pass

    capacity = threading.BoundedSemaphore(2)
    monkeypatch.setattr(llm, "_ollama_capacity", capacity)
    monkeypatch.setattr(llm, "_OLLAMA_TOTAL_SECONDS", 0.1)
    monkeypatch.setattr(llm, "_call_gemini", lambda **_: None)
    server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHeaders)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    url = f"http://127.0.0.1:{server.server_port}/api/generate"
    try:
        for _ in range(2):
            reset_ollama_status()
            started = time.monotonic()
            assert call_ollama("synthetic", ollama_url=url) is None
            assert time.monotonic() - started < 1
        assert len(received) == 2
        reset_ollama_status()
        assert call_ollama("synthetic", ollama_url=url) is None
        assert len(received) == 2  # no replacement worker while timed-out I/O persists
    finally:
        release.set()
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=2)
        # Ensure real workers have closed responses and returned both permits.
        assert capacity.acquire(timeout=2)
        assert capacity.acquire(timeout=2)
        capacity.release()
        capacity.release()
        reset_ollama_status()


class TestOllamaConnection:
    def test_check_returns_bool(self):
        result = check_ollama_connection()
        assert isinstance(result, bool)

    def test_cached_check_fast(self):
        """Second call within 60s should use cache."""
        first = check_ollama_connection()
        second = check_ollama_connection()
        assert first == second

    def test_force_bypasses_cache(self):
        result = check_ollama_connection(force=True)
        assert isinstance(result, bool)

    def test_reset_clears_cache(self):
        check_ollama_connection()
        reset_ollama_status()
        # After reset, next check should re-query (still returns bool)
        result = check_ollama_connection()
        assert isinstance(result, bool)

    def test_bad_url_returns_false(self):
        reset_ollama_status()
        result = check_ollama_connection(base_url="http://localhost:99999", force=True)
        assert result is False

    def test_disabled_kill_switch_short_circuits(self, monkeypatch):
        """OLLAMA_HOST="disabled" must skip the network call entirely."""
        monkeypatch.delenv("STRATHMARK_OLLAMA_URL", raising=False)
        monkeypatch.setenv("OLLAMA_HOST", "disabled")
        reset_ollama_status()
        with mock.patch("strathmark.llm.requests.get") as mocked:
            assert check_ollama_connection(force=True) is False
            mocked.assert_not_called()


class TestCallOllamaFailFast:
    """Race-day fail-fast guarantees on call_ollama()."""

    def setup_method(self):
        reset_ollama_status()

    def test_no_retry_on_connection_error(self, monkeypatch):
        """One attempt only — no retry loop."""
        monkeypatch.delenv("STRATHMARK_OLLAMA_URL", raising=False)
        monkeypatch.delenv("OLLAMA_HOST", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with mock.patch(
            "strathmark.llm.requests.post",
            side_effect=requests.exceptions.ConnectionError(),
        ) as mocked:
            result = call_ollama("hello")
            assert result is None
            assert mocked.call_count == 1

    def test_no_retry_on_timeout(self, monkeypatch):
        monkeypatch.delenv("STRATHMARK_OLLAMA_URL", raising=False)
        monkeypatch.delenv("OLLAMA_HOST", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with mock.patch(
            "strathmark.llm.requests.post",
            side_effect=requests.exceptions.Timeout(),
        ) as mocked:
            result = call_ollama("hello")
            assert result is None
            assert mocked.call_count == 1

    def test_connection_refused_returns_none(self, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with mock.patch("strathmark.llm.requests.post", side_effect=ConnectionRefusedError()):
            assert call_ollama("hello") is None

    def test_explicit_timeout_tuple_passed_to_requests(self, monkeypatch):
        """Verify the (CONNECT, READ) tuple is what reaches requests.post."""
        monkeypatch.delenv("STRATHMARK_OLLAMA_URL", raising=False)
        monkeypatch.delenv("OLLAMA_HOST", raising=False)
        captured: dict = {}

        def fake_post(url, json=None, timeout=None, stream=False):
            assert stream is True
            captured["timeout"] = timeout
            raise requests.exceptions.ConnectionError()

        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with mock.patch("strathmark.llm.requests.post", side_effect=fake_post):
            call_ollama("hello")
        assert isinstance(captured["timeout"], tuple)
        assert len(captured["timeout"]) == 2
        # Default budget: 3s connect, 15s read
        assert captured["timeout"][0] == 3
        assert captured["timeout"][1] == 15

    def test_disabled_skips_ollama_entirely(self, monkeypatch):
        """OLLAMA_HOST="disabled" must skip the network call."""
        monkeypatch.delenv("STRATHMARK_OLLAMA_URL", raising=False)
        monkeypatch.setenv("OLLAMA_HOST", "disabled")
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with mock.patch("strathmark.llm.requests.post") as mocked:
            result = call_ollama("hello")
            assert result is None
            mocked.assert_not_called()

    def test_total_latency_under_5s_when_ollama_down(self, monkeypatch):
        """Race-day budget: dead Ollama must cost <5s wall-clock."""
        monkeypatch.delenv("STRATHMARK_OLLAMA_URL", raising=False)
        monkeypatch.delenv("OLLAMA_HOST", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with mock.patch(
            "strathmark.llm.requests.post",
            side_effect=requests.exceptions.ConnectionError(),
        ):
            t0 = time.monotonic()
            call_ollama("hello")
            elapsed = time.monotonic() - t0
        assert elapsed < 5.0, f"call_ollama took {elapsed:.2f}s (race-day budget is 5s)"


class TestGeminiFallback:
    """Tier 2 cloud fallback discipline."""

    def setup_method(self):
        reset_ollama_status()
        # Reset the module-level warning flags so tests are isolated.
        import strathmark.llm as llm_mod

        llm_mod._gemini_warned_no_key = False
        llm_mod._gemini_warned_no_pkg = False

    def test_gemini_skipped_when_key_unset(self, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with mock.patch(
            "strathmark.llm.requests.post",
            side_effect=requests.exceptions.ConnectionError(),
        ):
            assert call_ollama("hello") is None

    def test_gemini_invoked_when_ollama_down_and_key_set(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

        # Build a fake google.generativeai module so the lazy import succeeds.
        fake_module = mock.MagicMock()
        fake_response = mock.MagicMock()
        fake_response.text = "GEMINI_RESPONSE_OK"
        fake_model = mock.MagicMock()
        fake_model.generate_content.return_value = fake_response
        fake_module.GenerativeModel.return_value = fake_model

        # Mock both the `google` parent namespace and the submodule so that
        # `import google.generativeai` resolves cleanly in CI environments
        # where neither is installed.
        fake_parent = mock.MagicMock()
        fake_parent.generativeai = fake_module

        with (
            mock.patch(
                "strathmark.llm.requests.post",
                side_effect=requests.exceptions.ConnectionError(),
            ),
            mock.patch.dict(
                "sys.modules",
                {"google": fake_parent, "google.generativeai": fake_module},
            ),
        ):
            result = call_ollama("hello")

        assert result == "GEMINI_RESPONSE_OK"
        fake_module.configure.assert_called_once_with(api_key="fake-key")
        fake_model.generate_content.assert_called_once()

    def test_gemini_failure_returns_none(self, monkeypatch):
        """Gemini exceptions must fall through cleanly to ML/Baseline."""
        monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

        fake_module = mock.MagicMock()
        fake_module.GenerativeModel.side_effect = RuntimeError("quota exceeded")
        fake_parent = mock.MagicMock()
        fake_parent.generativeai = fake_module

        with (
            mock.patch(
                "strathmark.llm.requests.post",
                side_effect=requests.exceptions.ConnectionError(),
            ),
            mock.patch.dict(
                "sys.modules",
                {"google": fake_parent, "google.generativeai": fake_module},
            ),
        ):
            result = call_ollama("hello")

        assert result is None

    def test_gemini_missing_package_returns_none(self, monkeypatch):
        """Missing google-generativeai package must be a graceful no-op."""
        monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

        # Force ImportError by stubbing the module to None.
        with (
            mock.patch(
                "strathmark.llm.requests.post",
                side_effect=requests.exceptions.ConnectionError(),
            ),
            mock.patch.dict("sys.modules", {"google.genai": None, "google.generativeai": None}),
        ):
            result = call_ollama("hello")

        assert result is None

    def test_google_genai_sdk_invoked_when_present(self, monkeypatch):
        """Modern google-genai SDK is preferred when installed."""
        monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

        fake_genai = mock.MagicMock()
        fake_client = mock.MagicMock()
        fake_response = mock.MagicMock()
        fake_response.text = "GENAI_SDK_OK"
        fake_client.models.generate_content.return_value = fake_response
        fake_genai.Client.return_value = fake_client

        fake_parent = mock.MagicMock()
        fake_parent.genai = fake_genai

        with (
            mock.patch(
                "strathmark.llm.requests.post",
                side_effect=requests.exceptions.ConnectionError(),
            ),
            mock.patch.dict(
                "sys.modules",
                {"google": fake_parent, "google.genai": fake_genai},
            ),
        ):
            result = call_ollama("hello")

        assert result == "GENAI_SDK_OK"
        fake_genai.Client.assert_called_once_with(
            api_key="fake-key",
            http_options={"timeout": 15000},
        )
        fake_client.models.generate_content.assert_called_once()


class TestBoundedOllamaReadAndLockSafety:
    def setup_method(self):
        reset_ollama_status()

    def test_bounded_ollama_json_uses_chunked_reads_and_enforces_limits(self, monkeypatch):
        import pytest

        import strathmark.llm as llm

        observed_chunk_sizes: list[int] = []

        class FakeResponse:
            def __init__(self, chunks, headers=None):
                self._chunks = chunks
                self.headers = headers or {}
                self.closed = False

            def iter_content(self, chunk_size=1):
                observed_chunk_sizes.append(chunk_size)
                yield from self._chunks

            def close(self):
                self.closed = True

        ok_response = FakeResponse([b'{"response": ', b'"hello"}'])
        parsed = llm._bounded_ollama_json(ok_response, started_at=time.monotonic())
        assert parsed == {"response": "hello"}
        assert ok_response.closed is True
        assert observed_chunk_sizes == [8192]

        oversized = FakeResponse([b"x" * 600_000, b"y" * 600_000])
        with pytest.raises(ValueError, match="byte budget"):
            llm._bounded_ollama_json(oversized, started_at=time.monotonic())
        assert oversized.closed is True

        monkeypatch.setattr(llm, "_OLLAMA_TOTAL_SECONDS", 0.0)
        expired = FakeResponse([b"{}"])
        with pytest.raises(TimeoutError, match="deadline"):
            llm._bounded_ollama_json(expired, started_at=time.monotonic() - 1.0)
        assert expired.closed is True

    def test_call_ollama_concurrent_status_updates_hold_lock(self, monkeypatch):
        import strathmark.llm as llm

        monkeypatch.delenv("STRATHMARK_OLLAMA_URL", raising=False)
        monkeypatch.delenv("OLLAMA_HOST", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)

        lock_acquisitions = 0
        real_lock = threading.Lock()

        class TrackingLock:
            def __enter__(self):
                nonlocal lock_acquisitions
                real_lock.acquire()
                lock_acquisitions += 1
                return self

            def __exit__(self, exc_type, exc, tb):
                real_lock.release()
                return False

        monkeypatch.setattr(llm, "_ollama_lock", TrackingLock())
        monkeypatch.setattr(llm, "_ollama_capacity", threading.BoundedSemaphore(8))
        reset_ollama_status()

        barrier = threading.Barrier(6)
        errors: list[BaseException] = []

        def worker():
            try:
                barrier.wait(timeout=2)
                result = call_ollama("concurrent-check")
                assert result is None
            except BaseException as exc:
                errors.append(exc)

        with mock.patch(
            "strathmark.llm.requests.post",
            side_effect=requests.exceptions.ConnectionError("refused"),
        ):
            threads = [threading.Thread(target=worker) for _ in range(6)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=5)

        assert not errors
        assert lock_acquisitions >= 6
        assert llm._ollama_status["available"] is False
        assert llm._ollama_status["error_shown"] is True

    def test_dripping_non_chunked_ollama_body_respects_total_deadline(self, monkeypatch):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        import strathmark.llm as llm

        stop_drip = threading.Event()

        class DrippingHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = b'{"response":"' + b"a" * 2000 + b'"}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                for idx in range(0, len(body), 8):
                    if stop_drip.is_set():
                        break
                    try:
                        self.wfile.write(body[idx : idx + 8])
                        self.wfile.flush()
                    except OSError:
                        break
                    stop_drip.wait(0.03)

            def log_message(self, *_):
                pass

        capacity = threading.BoundedSemaphore(2)
        monkeypatch.setattr(llm, "_ollama_capacity", capacity)
        monkeypatch.setattr(llm, "_OLLAMA_TOTAL_SECONDS", 0.15)
        monkeypatch.setattr(llm, "_call_gemini", lambda **_: None)
        server = ThreadingHTTPServer(("127.0.0.1", 0), DrippingHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/api/generate"
        try:
            reset_ollama_status()
            started = time.monotonic()
            assert call_ollama("drip-test", ollama_url=url) is None
            assert time.monotonic() - started < 1.0
            # Worker must have exited promptly on deadline and released its permit.
            assert capacity.acquire(timeout=1.0)
            assert capacity.acquire(timeout=1.0)
            capacity.release()
            capacity.release()
        finally:
            stop_drip.set()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
            reset_ollama_status()
