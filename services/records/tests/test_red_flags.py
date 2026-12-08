from red_flags import check


def test_plain_term():
    assert check("הוא אמר שהוא רוצה למות", ["verbal_abuse"]) == ["למות"]


def test_prefix_and_punctuation():
    assert check("ולהתאבד, כך אמר", ["other"]) == ["להתאבד"]


def test_niqqud_stripped():
    assert check("לָמוּת", ["other"]) == ["למות"]


def test_multiword_extra_spaces():
    assert check("לא  רוצה   לחיות", ["other"]) == ["לא רוצה לחיות"]


def test_inside_longer_word_no_match():
    assert check("הלמותג", ["other"]) == []


def test_known_false_positive_shlemut():
    # Accepted on purpose: when in doubt, fire. See red_flags.yaml.
    assert check("שאיפה לשלמות", ["other"]) == ["למות"]


def test_negation_still_fires():
    assert "למות" in check("לא רוצה למות", ["other"])


def test_type_always_flags():
    assert check("שיחה רגילה בהפסקה", ["self_harm_concern"]) == ["type:self_harm_concern"]


def test_clean_text_no_flag():
    assert check("דחף ילד בהפסקה", ["violence"]) == []


def test_maqaf_separates_words():
    assert check("לא־רוצה לחיות", ["other"]) == ["לא רוצה לחיות"]


def test_invisible_marks_inside_word_ignored():
    assert check("ל‏מות", ["other"]) == ["למות"]
    assert check("ל\u00adמות", ["other"]) == ["למות"]


def test_any_type_in_list_flags():
    assert check("שיחה רגילה", ["violence", "self_harm_concern"]) == ["type:self_harm_concern"]
