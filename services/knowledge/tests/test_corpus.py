import re
from pathlib import Path

import corpus

FIX = Path(__file__).parent / "fixtures" / "corpus"


def test_parse_toc_title_cases():
    assert corpus.parse_toc_title(".1.1תמצית") == ("1.1", "תמצית")
    assert corpus.parse_toc_title("1.2 הנחות יסוד") == ("1.2", "הנחות יסוד")
    assert corpus.parse_toc_title(".1פרק א': היערכות") == ("1", "פרק א': היערכות")
    assert corpus.parse_toc_title('דבר המנכ"ל') == ("", 'דבר המנכ"ל')
    assert corpus.parse_toc_title(None) == ("", "")


def test_read_skips_header_ocr_short_and_duplicates():
    data = corpus.read(FIX)
    numbers = [c.number for c, _ in data]
    assert numbers == ["111", "222", "333"]
    all_text = " ".join(ch.text for _, chunks in data for ch in chunks)
    assert "OCR" not in all_text and "חולץ מתמונה" not in all_text
    assert "כפול" not in all_text
    assert "כותרת" not in all_text
    assert all(ch.text.strip() != "מבוא" for _, chunks in data for ch in chunks)


def test_circular_metadata():
    c, _ = corpus.read(FIX)[1]
    assert c.title == "חוזר בדוי שני על אובדנות"
    assert c.url == "https://example.test/222"
    assert c.label.startswith("הוראת קבע")


def test_chunks_keep_section_and_order():
    _, chunks = corpus.read(FIX)[1]
    assert [(ch.section, ch.section_title) for ch in chunks] == [("", 'דבר המנכ"ל'), ("4.1", "יידוע")]
    assert [ch.ordinal for ch in chunks] == [0, 1]
    assert all(ch.circular_number == "222" for ch in chunks)


def test_split_packs_paragraphs():
    p = "א" * 300
    text = f"{p}\n\n{p}\n\n{p}"
    assert len(corpus.split(text, limit=700)) == 2


def test_split_long_paragraph_on_sentences():
    sentence = "ב" * 98 + ". "
    text = sentence * 20
    pieces = corpus.split(text, limit=900)
    assert len(pieces) >= 3
    assert all(len(p) <= 900 and p in text for p in pieces)


def test_split_never_loses_text():
    _, chunks = corpus.read(FIX)[0]
    src = (FIX / "01_111_חוזר בדוי ראשון" / "03_section.txt").read_text()
    got = "".join(ch.text for ch in chunks if ch.section == "1.2")
    squash = lambda s: re.sub(r"\s+", "", s)
    assert squash(got) == squash(src)


def test_parse_toc_title_two_digit_section_split_by_rtl():
    # The export renders section 10 / 10.1 / 11 as "1 .0", "1 .0.1", "1 .1".
    assert corpus.parse_toc_title("1 .0בעלי התפקידים") == ("10", "בעלי התפקידים")
    assert corpus.parse_toc_title("1 .0.1מטה המשרד") == ("10.1", "מטה המשרד")
    assert corpus.parse_toc_title("1 .1נספחים") == ("11", "נספחים")


def test_single_section_circular_split_by_chapter_headings():
    data = {c.number: chunks for c, chunks in corpus.read(FIX)}
    chunks = data["333"]
    assert [(ch.section, ch.section_title) for ch in chunks] == [("1", "מבוא"), ("2", "חובת הדיווח"), ("3", "נספחים")]
    assert "מדינת ישראל" not in " ".join(ch.text for ch in chunks)   # front matter dropped
    assert "14 - שורה" in chunks[0].text and "323. סעיף" in chunks[2].text
