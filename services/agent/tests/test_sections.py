import pytest

import sections


def sec(i, circular, section, title, chars=1000, chapter=""):
    return {"section_id": i, "circular_number": circular, "circular_title": "חוזר " + circular, "effective_date": "2023-05-28",
            "chapter": chapter, "section": section, "section_title": title, "chars": chars}


OUTLINE = [
    sec(1, "492", "3", "פרק ג': התמודדות עם אירועי אלימות", 52), sec(2, "492", "3.1", "כללי", 9000),
    sec(3, "492", "3.2", "אלימות בין תלמידים", 17000), sec(4, "492", "5", "תלמידים הזכאים לחינוך מיוחד", 89),
    sec(5, "492", "5.1", "כללי", 10000), sec(6, "492", "5.3", "אירועי אלימות", 56000),
    sec(7, "488", "2", "הנחיות כלליות"), sec(8, "488", "", "", 40), sec(9, "492", "3.4", "פגיעה במורים", 44000),
]


def test_contents_shows_chapters_without_an_id_and_skips_untitled_sections():
    text = sections.contents(OUTLINE)
    assert "\n5 תלמידים הזכאים לחינוך מיוחד\n  [5] 5.1 כללי\n  [6] 5.3 אירועי אלימות" in text
    assert "[7] 2 הנחיות כלליות" in text and "[8]" not in text and "[4]" not in text


def test_choose_adds_the_general_section_of_the_same_chapter_only():
    assert sections.choose([{"id": 3}], OUTLINE) == [3, 2]
    assert sections.choose([{"id": 7}], OUTLINE) == [7]


def test_choose_ignores_repeats_headings_and_made_up_ids():
    assert sections.choose([{"id": 3}, {"id": 3}, {"id": 1}, {"id": 99}, {"id": True}, {"id": "2"}, 5], OUTLINE) == [3, 2]
    assert sections.choose([], OUTLINE) == []
    for bad in ([{"id": 99}], [{"id": 4}], "x", None):
        with pytest.raises(ValueError):
            sections.choose(bad, OUTLINE)


def test_choose_keeps_the_total_readable_most_important_first():
    got = sections.choose([{"id": 6}, {"id": 9}, {"id": 3}], OUTLINE)      # 56,000 + 44,000 + 17,000
    assert got == [6, 9, 3]                                               # no room left for the general sections
    huge = [sec(1, "1", "1", "א", 500_000)]
    assert sections.choose([{"id": 1}], huge) == [1]                      # the most important is always read
