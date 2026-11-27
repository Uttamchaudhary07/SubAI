from __future__ import annotations

import concurrent.futures
import httpx
from abc import ABC, abstractmethod

# Single shared executor for all translation requests.  One thread is enough
# because translation is low-frequency (one call per subtitle event, not per
# audio chunk).
_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="translation")

# Maximum time we will wait for a translation response before giving up and
# returning the original text.  This protects the ASR inference loop from
# blocking on a slow or unavailable LibreTranslate server.
_TRANSLATE_TIMEOUT_S = 1.5


class TranslationProvider(ABC):
    @abstractmethod
    def translate(self, text, source, target):
        ...


class IdentityProvider(TranslationProvider):
    def translate(self, text, source, target):
        return text


class LibreTranslateProvider(TranslationProvider):
    def __init__(self, endpoint):
        self.endpoint = endpoint.rstrip("/")

    def _request(self, text, source, target):
        response = httpx.post(
            self.endpoint + "/translate",
            json={
                "q": text,
                "source": source,
                "target": target,
                "format": "text",
            },
            timeout=httpx.Timeout(2.0, connect=1.0),
        )
        response.raise_for_status()
        return response.json().get("translatedText", text)

    def translate(self, text, source, target):
        if not self.endpoint or target in ("auto", "original", source):
            return text

        # Submit the request to the background thread and wait at most
        # _TRANSLATE_TIMEOUT_S.  If translation is unavailable or slow, return
        # the original text so the ASR inference loop is never blocked (F-11).
        future = _EXECUTOR.submit(self._request, text, source, target)
        try:
            return future.result(timeout=_TRANSLATE_TIMEOUT_S)
        except concurrent.futures.TimeoutError:
            future.cancel()
            return text
        except Exception:
            return text


def make_provider(name, endpoint=""):
    if name == "libretranslate":
        return LibreTranslateProvider(endpoint)
    return IdentityProvider()
