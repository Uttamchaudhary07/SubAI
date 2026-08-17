from __future__ import annotations

import httpx
from abc import ABC, abstractmethod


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

    def translate(self, text, source, target):
        if not self.endpoint or target in ("auto", "original", source):
            return text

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


def make_provider(name, endpoint=""):
    if name == "libretranslate":
        return LibreTranslateProvider(endpoint)
    return IdentityProvider()
