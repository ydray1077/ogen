"""The plan model. Claude Sonnet 5.5 on Bedrock rejects `temperature` and may answer with a reasoning block
before the text, so leave room in max_tokens and read text blocks only (plan_graph.text_of)."""
from botocore.config import Config


def boto_config(read_timeout: int = 60, attempts: int = 2) -> Config:
    # Plans: one retry and a 60 s read, as the frontend waits at most 90 s. Role suggestions are much shorter.
    return Config(read_timeout=read_timeout, connect_timeout=5,
                  retries={"max_attempts": attempts, "mode": "standard"})


def make_llm(model: str, region: str, max_tokens: int = 8000, read_timeout: int = 60, attempts: int = 2):
    import boto3
    from langchain_aws import ChatBedrockConverse

    client = boto3.client("bedrock-runtime", region_name=region, config=boto_config(read_timeout, attempts))
    return ChatBedrockConverse(model=model, region_name=region, client=client, max_tokens=max_tokens)
