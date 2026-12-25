import json
import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
KEEP_AS_IS = {"brand"}


def load(code):
    return json.loads((FRONTEND / "i18n" / f"{code}.json").read_text(encoding="utf-8"))


def has_kannada_letters(text):
    return any("\u0c80" <= character <= "\u0cff" for character in text)


def test_kannada_has_every_english_key():
    assert set(load("kn")) == set(load("en"))


def test_no_translation_is_empty():
    for code in ("en", "kn"):
        for key, value in load(code).items():
            assert value.strip(), f"{code}: {key}"


def test_kannada_text_uses_kannada_letters():
    for key, value in load("kn").items():
        if key not in KEEP_AS_IS:
            assert has_kannada_letters(value), key


def test_every_key_used_in_the_home_page_exists():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    keys = re.findall(r'data-i18n(?:-placeholder|-label)?="([^"]+)"', html)
    assert keys
    for key in keys:
        assert key in load("en"), key


def test_language_files_are_served(client):
    for code in ("en", "kn"):
        response = client.get(f"/i18n/{code}.json")
        assert response.status_code == 200
        assert "hero_title" in response.json()


def test_translation_script_is_safe(client):
    text = client.get("/js/i18n.js").text
    assert "innerHTML" not in text
    assert "setLanguage" in text
