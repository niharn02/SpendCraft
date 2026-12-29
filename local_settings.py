"""Your name and Groq API key, editable from Settings (browser and desktop)."""

import os
from pathlib import Path

import requests
from dotenv import dotenv_values
from flask import Blueprint, abort, jsonify, request

from chatbot import status

settings_bp = Blueprint("local_settings", __name__)

BASE_DIR = Path(__file__).resolve().parent
DATA = Path(os.getenv("SPENDCRAFT_DATA_DIR") or BASE_DIR)
NAME_FILE = DATA / "name.txt"
KEY_FILE = DATA / "groq_key.txt"
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def set_key(key):
    os.environ["GROQ_API_KEY"] = key
    status._valid_until = 0.0


def load_saved_settings():
    """Apply saved values. Call after .env has been loaded, so these win."""
    if NAME_FILE.exists():
        name = NAME_FILE.read_text(encoding="utf-8").strip()
        if name:
            os.environ["SPENDCRAFT_USER_NAME"] = name
    if KEY_FILE.exists():
        set_key(KEY_FILE.read_text(encoding="utf-8").strip())


@settings_bp.before_request
def this_computer_only():
    # These settings belong to the owner: refuse other machines and websites.
    origin = request.headers.get("Origin")
    if (request.remote_addr != "127.0.0.1"
            or request.host.split(":")[0] not in LOCAL_HOSTS
            or (origin and origin != f"http://{request.host}")):
        abort(403)


@settings_bp.route("/api/name", methods=["POST"])
def save_name():
    name = " ".join(str((request.get_json(silent=True) or {}).get("name", "")).split())
    if not 1 <= len(name) <= 40:
        return jsonify(message="Enter a name of up to 40 characters."), 400
    NAME_FILE.write_text(name, encoding="utf-8")
    os.environ["SPENDCRAFT_USER_NAME"] = name
    return jsonify(name=name)


@settings_bp.route("/api/key", methods=["GET", "POST", "DELETE"])
def api_key():
    if request.method == "POST":
        key = str((request.get_json(silent=True) or {}).get("key", "")).strip()
        if not key.isascii() or not key.startswith("gsk_"):
            return jsonify(message="A Groq key starts with gsk_."), 400
        try:
            r = requests.get(status.MODELS_URL,
                             headers={"Authorization": f"Bearer {key}"}, timeout=8)
        except requests.RequestException:
            return jsonify(message="No internet connection. Connect and save again."), 503
        if r.status_code != 200:
            return jsonify(message="Groq did not accept this key."), 400
        KEY_FILE.write_text(key, encoding="utf-8")
        KEY_FILE.chmod(0o600)
        set_key(key)
    elif request.method == "DELETE":
        KEY_FILE.unlink(missing_ok=True)
        # Fall back to the key in .env, if there is one.
        set_key(dotenv_values(BASE_DIR / ".env").get("GROQ_API_KEY") or "")
    key = os.getenv("GROQ_API_KEY", "")
    return jsonify(saved=bool(key), hint=key[-4:])
