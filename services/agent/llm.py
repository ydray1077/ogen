"""The plan model. Claude Sonnet 5.5 on Bedrock rejects `temperature` and may answer with a reasoning block
before the text, so leave room in max_tokens and read text blocks only (plan_graph.text_of)."""
from botocore.config import Config


def boto_config() -> Config:
    # One retry and a 60 s read: the frontend waits at most 90 s for a plan.
    return Config(read_timeout=60, connect_timeout=5, retries={"max_attempts": 2, "mode": "standard"})


def make_llm(model: str, region: str):
    import boto3
    from langchain_aws import ChatBedrockConverse

    client = boto3.client("bedrock-runtime", region_name=region, config=boto_config())
    return ChatBedrockConverse(model=model, region_name=region, client=client, max_tokens=8000)
