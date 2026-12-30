import json

import httpx
import pytest
import respx

from config import Settings
from errors import ApiError
from names import NameFinder, clean

OLLAMA = "http://ollama.test"


def answer(*names):
    return httpx.Response(200, json={"message": {"content": json.dumps({"names": list(names)}, ensure_ascii=False)}})


def test_only_names_written_in_the_text_are_kept():
    text = "ד\"ר שרה גולן דיברה עם האם על הטלפון. נתן מכה לטל."
    assert clean(["ד\"ר שרה גולן", "טל", "רחל", "האם", "", "טל"], text) == ["שרה גולן", "טל"]
    assert clean(["טל"], "נאסר עליו להביא טלפון") == []       # part of a word is not a name


def test_a_word_of_danger_is_never_hidden():
    """One model took "אולר" for a name; replaced, the assessment would not have seen the knife."""
    assert clean(["אולר", "הסכין", "סמים"], "הראה לו אולר. הסכין נלקח. דיבר על סמים.") == []


def test_ordinary_words_are_not_names_with_or_without_prefixes():
    assert clean(["של", "סיפרה", "ליועצת", "הדודה", "דודי"], "האם של דודי סיפרה ליועצת שהדודה חולה") == ["דודי"]


@respx.mock
def test_each_text_is_read_once(respx_mock):
    ask = respx_mock.post(f"{OLLAMA}/api/chat").mock(return_value=answer("יוסי"))
    f = NameFinder(OLLAMA, "m")
    assert f.find(["יוסי כאן", "", "יוסי שם"]) == ["יוסי"]
    assert f.find(["יוסי כאן", "יוסי שם"]) == ["יוסי"]
    assert ask.call_count == 2


@pytest.mark.parametrize("reply", [httpx.ConnectError("down"), httpx.Response(500), httpx.Response(200, json={}),
                                   httpx.Response(200, json={"message": {"content": "{\"names\": [1]}"}})])
@respx.mock
def test_no_answer_is_an_error_not_an_empty_list(respx_mock, reply):
    respx_mock.post(f"{OLLAMA}/api/chat").mock(side_effect=[reply])
    with pytest.raises(ApiError) as e:
        NameFinder(OLLAMA, "m").find(["טקסט"])
    assert e.value.code == "NAMES_UNAVAILABLE"


def test_off_unless_configured():
    assert Settings.model_fields["names_url"].default is None
