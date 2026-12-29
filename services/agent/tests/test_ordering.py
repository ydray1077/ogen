import pytest

from ordering import arrange

LINES = [{"text": "א"}, {"text": "ב"}, {"text": "ג"}]


def texts(data):
    lines, dropped = arrange(LINES, data)
    return [(l["text"], l["when"]) for l in lines], dropped


def test_time_wins_over_a_list_that_contradicts_it():
    got = texts({"order": [{"id": "m0", "when": "days"}, {"id": "m2", "when": "now"}, {"id": "m1", "when": "now"}]})
    assert got == ([("ג", "now"), ("ב", "now"), ("א", "days")], 0)


def test_a_forgotten_step_is_kept_last_and_only_a_named_one_is_dropped():
    assert texts({"order": [{"id": "m1", "when": "today"}], "drop": [{"id": "m0", "why": "x"}]}) == (
        [("ב", "today"), ("ג", "today")], 1)


def test_a_step_in_both_lists_stays():
    assert texts({"order": [{"id": "m0"}, {"id": "m1"}, {"id": "m2"}], "drop": [{"id": "m0"}]})[1] == 0


def test_unknown_time_follows_the_step_before_it():
    assert texts({"order": [{"id": "m2", "when": "today"}, {"id": "m0", "when": "soon"}, {"id": "m1", "when": "later"}]})[0] == [
        ("ג", "today"), ("א", "today"), ("ב", "later")]


def test_an_answer_that_ranks_nothing_is_refused():
    for bad in ({"order": []}, {"order": [{"id": "m9"}], "drop": [{"id": "m0"}, {"id": "m1"}, {"id": "m2"}]}, {"order": "x"}):
        with pytest.raises(ValueError):
            arrange(LINES, bad)
