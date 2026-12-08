"""Opt-in: one real call per Bedrock model, to catch request-shape changes the fakes cannot.
Run with OGEN_LIVE=1 and AWS credentials. Skipped in CI."""
import os

import pytest

live = pytest.mark.skipif(os.environ.get("OGEN_LIVE") != "1", reason="set OGEN_LIVE=1 to call Bedrock")


@live
def test_live_embed_and_tag():
    import bedrock
    from tagger import HaikuTagger

    client = bedrock.runtime_client("us-east-1")
    [v] = bedrock.CohereEmbedder(client).embed(["תלמיד היכה תלמיד אחר בהפסקה"], "query")
    assert len(v) == 1024
    assert HaikuTagger(client).tags("תלמיד היכה תלמיד אחר בהפסקה", "טיפול באירועי אלימות")
