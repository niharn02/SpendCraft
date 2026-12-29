"""Tell the frontend whether Clarry's LLM service (Groq) is usable."""

import os
import time

import requests

MODELS_URL = "https://api.groq.com/openai/v1/models"
CACHE_SECONDS = 10

_online = False
_valid_until = 0.0


def mark_offline(seconds=30):
    """Force the offline state, for example after Groq rejects a chat call."""
    global _online, _valid_until
    _online, _valid_until = False, time.monotonic() + seconds


def is_online():
    """Listing models checks network, key and service without using tokens."""
    global _online, _valid_until

    if time.monotonic() < _valid_until:
        return _online

    api_key = os.getenv("GROQ_API_KEY")
    online = False
    if api_key:
        try:
            response = requests.get(
                MODELS_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=4,
            )
            online = response.status_code == 200
        except requests.RequestException:
            online = False

    _online, _valid_until = online, time.monotonic() + CACHE_SECONDS
    return online
