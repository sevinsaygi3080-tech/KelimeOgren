import threading
import time

import src.ai_requests as ai_requests
from src.ai_requests import AIRequestCancelled, AIRequestMixin, _sleep_with_cancel


class _Dummy(AIRequestMixin):
    PROVIDER_REQUEST_METHODS = {"ollama": "_make_ollama_request", "groq": "_make_groq_request"}
    PROVIDER_FALLBACK_ORDER = ("ollama", "groq")

    def __init__(self):
        self.client_preference = "ollama"
        self.provider = "ollama"
        self.ollama_client = object()
        self.groq_client = object()
        self.max_tokens = 10
        self.temperature = 0.1
        self.last_request_time = 0
        self.request_delay = 0
        self._response_cache = {}
        self.calls = []

    def reset_provider_status(self):
        pass

    def _provider_request_order(self):
        return ["ollama", "groq"]

    def _make_ollama_request(self, prompt, max_tokens, temperature, timeout=None, system=None, cancel_event=None):
        self.calls.append(("ollama", cancel_event))
        return "ok"


class _DummyOllamaHttp(AIRequestMixin):
    def __init__(self):
        self.ollama_client = {"host": "https://example.test", "api_key": "k"}
        self.ollama_api_key = "k"
        self.ollama_model = "m"
        self.cohere_client = None
        self.client_preference = "ollama"
        self.provider = "ollama"

    def _is_model_error(self, exc):
        return False

    def _migrate_retired_ollama_model(self, exc):
        return False

    def _ollama_response_text(self, response):
        return ""


def test_make_request_returns_none_when_already_cancelled():
    d = _Dummy()
    ev = threading.Event()
    ev.set()
    result = d.make_request("p", cancel_event=ev)
    assert result is None
    assert d.calls == []


def test_make_request_stops_during_delay_without_dispatch():
    d = _Dummy()
    d.request_delay = 1.0
    d.last_request_time = time.time()
    ev = threading.Event()

    def cancel_soon():
        time.sleep(0.05)
        ev.set()

    t = threading.Thread(target=cancel_soon)
    t.start()
    started = time.monotonic()
    result = d.make_request("p", cancel_event=ev)
    elapsed = time.monotonic() - started
    t.join(timeout=1)
    assert result is None
    assert d.calls == []
    assert elapsed < 0.8


def test_make_request_does_not_fallback_after_cancelled_provider():
    d = _Dummy()

    def cancelled(_prompt, _max_tokens, _temperature, timeout=None, system=None, cancel_event=None):
        d.calls.append("ollama")
        raise AIRequestCancelled()

    d._make_ollama_request = cancelled
    d._make_groq_request = lambda *a, **k: d.calls.append("groq") or "fallback"
    ev = threading.Event()
    ev.set()
    result = d.make_request("p", cancel_event=ev)
    assert result is None
    assert d.calls == []


def test_sleep_with_cancel_returns_early():
    ev = threading.Event()
    started = time.monotonic()

    def cancel_soon():
        time.sleep(0.05)
        ev.set()

    t = threading.Thread(target=cancel_soon)
    t.start()
    _sleep_with_cancel(1.0, ev)
    elapsed = time.monotonic() - started
    t.join(timeout=1)
    assert elapsed < 0.8


def test_ollama_http_fallback_does_not_post_when_cancelled():
    d = _DummyOllamaHttp()
    called = {"post": 0}

    def fake_post(*args, **kwargs):
        called["post"] += 1
        raise AssertionError("post should not be called")

    old = ai_requests.requests.post
    ai_requests.requests.post = fake_post
    try:
        ev = threading.Event()
        ev.set()
        try:
            d._make_ollama_request("p", 10, 0.1, cancel_event=ev)
            assert False, "expected cancel"
        except AIRequestCancelled:
            pass
    finally:
        ai_requests.requests.post = old
    assert called["post"] == 0


def test_ollama_http_fallback_stops_reading_when_cancelled():
    d = _DummyOllamaHttp()
    ev = threading.Event()

    class FakeResponse:
        def __init__(self):
            self.closed = False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=8192, decode_unicode=True):
            yield '{"choices":[{"message":{"content":"par'
            ev.set()
            yield 'tial"}}]}'

        def close(self):
            self.closed = True

    fake = FakeResponse()

    def fake_post(*args, **kwargs):
        return fake

    old = ai_requests.requests.post
    ai_requests.requests.post = fake_post
    try:
        try:
            d._make_ollama_request("p", 10, 0.1, cancel_event=ev)
            assert False, "expected cancel"
        except AIRequestCancelled:
            pass
    finally:
        ai_requests.requests.post = old
    assert fake.closed is True
