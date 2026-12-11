"""Bedrock clients. Tests never import boto3 paths that call AWS: they pass fakes with the same methods."""
import json
import time
from typing import Literal, Protocol

from config import EMBED_MODEL

BATCH = 32
RETRIES = 6


class Embedder(Protocol):
    def embed(self, texts: list[str], kind: Literal["document", "query"]) -> list[list[float]]: ...


def _throttled(e: Exception) -> bool:
    return getattr(e, "response", {}).get("Error", {}).get("Code") == "ThrottlingException"


class CohereEmbedder:
    def __init__(self, client, sleep=time.sleep):
        self.client, self.sleep = client, sleep  # boto3 "bedrock-runtime"

    def _invoke(self, body: str) -> dict:
        for attempt in range(RETRIES):
            try:
                return json.loads(self.client.invoke_model(modelId=EMBED_MODEL, body=body)["body"].read())
            except Exception as e:  # bulk loading hits the tokens-per-minute quota: wait and retry
                if not _throttled(e) or attempt == RETRIES - 1:
                    raise
                self.sleep(min(60, 2 ** attempt * 2))
        raise RuntimeError("unreachable")

    def embed(self, texts, kind):
        input_type = "search_document" if kind == "document" else "search_query"
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            body = json.dumps({"texts": texts[i:i + BATCH], "input_type": input_type, "truncate": "END"})
            out += self._invoke(body)["embeddings"]
        return out


def runtime_client(region: str, read_timeout: int = 60):
    import boto3
    from botocore.config import Config

    return boto3.client("bedrock-runtime", region_name=region,
                        config=Config(read_timeout=read_timeout, retries={"max_attempts": 2, "mode": "standard"}))
