import config
import regulations


class FakeBedrock:
    def converse(self, **kw):
        self.model = kw["modelId"]
        text = "**פרק 1 - איחורים**\n\nיש להגיע בזמן.\n\n**פרק 2 - טלפונים**\n\nהטלפון כבוי."
        return {"output": {"message": {"content": [{"reasoningContent": {}}, {"text": text}]}}}


def test_bold_headings_still_start_chapters():
    client = FakeBedrock()
    text = regulations.ClaudeReader(client).read_image(b"x", "png")
    assert "*" not in text
    assert [title for title, _ in regulations.sections(text)] == ["פרק 1 - איחורים", "פרק 2 - טלפונים"]


def test_the_reader_uses_a_model_the_course_account_allows():
    """Policy deny-bedrock-above-sonnet blocks Sonnet, Opus and Fable on the live server."""
    assert "haiku" in config.VISION_MODEL
