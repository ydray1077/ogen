def make_llm(model: str, region: str):
    from langchain_aws import ChatBedrockConverse

    return ChatBedrockConverse(model=model, region_name=region, temperature=0, max_tokens=2000)
