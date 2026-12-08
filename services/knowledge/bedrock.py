"""Bedrock clients. Tests never import boto3 paths that call AWS: they pass fakes with the same methods."""
import json
from typing import Literal, Protocol

from config import EMBED_MODEL

BATCH = 96


class Embedder(Protocol):
    def embed(self, texts: list[str], kind: Literal["document", "query"]) -> list[list[float]]: ...


class CohereEmbedder:
    def __init__(self, client):
        self.client = client  # boto3 "bedrock-runtime"

    def embed(self, texts, kind):
        input_type = "search_document" if kind == "document" else "search_query"
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            body = json.dumps({"texts": texts[i:i + BATCH], "input_type": input_type, "truncate": "END"})
            resp = self.client.invoke_model(modelId=EMBED_MODEL, body=body)
            out += json.loads(resp["body"].read())["embeddings"]
        return out


def runtime_client(region: str):
    import boto3
    from botocore.config import Config

    return boto3.client("bedrock-runtime", region_name=region,
                        config=Config(read_timeout=60, retries={"max_attempts": 2, "mode": "standard"}))
