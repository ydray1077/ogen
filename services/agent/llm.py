"""The plan model. Claude on Bedrock may reject `temperature` and may answer with a reasoning block
before the text, so leave room in max_tokens and read text blocks only (plan_graph.text_of)."""
from botocore.config import Config


def boto_config(read_timeout: int = 60, attempts: int = 2) -> Config:
    # Plans: one retry and a 60 s read, as the frontend waits at most 170 s. Role suggestions are much shorter.
    return Config(read_timeout=read_timeout, connect_timeout=5,
                  retries={"max_attempts": attempts, "mode": "standard"})


def make_llm(model: str, region: str, max_tokens: int = 16000, read_timeout: int = 60, attempts: int = 2,
             effort: str = "low"):
    """Thinking counts toward max_tokens. At Haiku's default effort (medium) it alone used up 8,000 tokens on most
    plans, leaving no answer. On the eval cases low effort was as good as medium and faster (40-70 s a plan)."""
    import boto3
    from langchain_aws import ChatBedrockConverse

    client = boto3.client("bedrock-runtime", region_name=region, config=boto_config(read_timeout, attempts))
    return ChatBedrockConverse(model=model, region_name=region, client=client, max_tokens=max_tokens,
                               additional_model_request_fields={"output_config": {"effort": effort}})
