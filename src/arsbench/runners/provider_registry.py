"""Provider registry for mapping model names to providers."""

import os

from arsbench.runners.providers.base_provider import BaseProvider
from arsbench.runners.providers.openai_provider import OpenAIProvider
from arsbench.runners.providers.anthropic_provider import AnthropicProvider
from arsbench.runners.providers.bedrock_provider import BedrockProvider
from arsbench.runners.providers.langchain_bedrock_provider import LangChainBedrockProvider
from arsbench.runners.providers.openrouter_provider import OpenRouterProvider


def _has_bedrock_credentials() -> bool:
    """Check if AWS Bedrock credentials are available."""
    # Check for Bedrock API key
    if os.getenv("AWS_BEARER_TOKEN_BEDROCK") or os.getenv("BEDROCK_API_KEY") or os.getenv("AWS_BEDROCK_API_KEY"):
        return True
    # Check for AWS credentials
    if os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"):
        return True
    return False


def _has_anthropic_api_key() -> bool:
    """Check if Anthropic API key is available."""
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def _has_openrouter_api_key() -> bool:
    """Check if OpenRouter API key is available."""
    return bool(os.getenv("OPENROUTER_API_KEY"))


def _normalize_claude_to_bedrock_model(model: str) -> str:
    """
    Convert short Claude model name to Bedrock inference profile ID.
    
    Uses cross-region inference profiles (us.*) which are required for
    newer Claude models like Claude 3.5 Sonnet v2.
    
    Args:
        model: Short model name (e.g., "claude-3-5-sonnet")
    
    Returns:
        Bedrock inference profile ID (e.g., "us.anthropic.claude-3-5-sonnet-20241022-v2:0")
    """
    # Normalize: convert dots and spaces to hyphens
    model = model.lower().replace(".", "-").replace(" ", "-")
    
    # Map short names to Bedrock cross-region inference profile IDs
    # Using "us." prefix for cross-region inference which is required for newer models
    bedrock_model_map = {
        # Claude 3.5 models (require cross-region inference)
        "claude-3-5-sonnet": "us.anthropic.claude-3-5-sonnet-20241022-v2:0",
        "claude-3-5-haiku": "us.anthropic.claude-3-5-haiku-20241022-v1:0",
        # Claude 3.7 Sonnet
        "claude-3-7-sonnet": "us.anthropic.claude-3-7-sonnet-20250219-v1:0",
        # Claude 3 models (can use direct model IDs)
        "claude-3-opus": "anthropic.claude-3-opus-20240229-v1:0",
        "claude-3-sonnet": "anthropic.claude-3-sonnet-20240229-v1:0",
        "claude-3-haiku": "anthropic.claude-3-haiku-20240307-v1:0",
        # Claude 4 models (require cross-region inference)
        "claude-4-opus": "us.anthropic.claude-opus-4-20250514-v1:0",
        "claude-4-sonnet": "us.anthropic.claude-sonnet-4-20250514-v1:0",
        "claude-4-5-sonnet": "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
        "claude-4-5-haiku": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
        # Claude Opus 4.5 (requires eu.* prefix, not us.*)
        "claude-opus-4-5": "eu.anthropic.claude-opus-4-5-20251101-v1:0",
    }
    
    return bedrock_model_map.get(model, f"us.anthropic.{model}-v1:0")


def get_sdk_type(model: str) -> str:
    """
    Determine which SDK is used for a given model.

    Args:
        model: Model name or ID

    Returns:
        SDK type: "openai_agent_sdk", "claude_sdk", "langchain", or "langchain_openai"
    """
    model_lower = model.lower()

    # OpenAI models (GPT series and reasoning models o1/o3)
    if model_lower.startswith("gpt") or model_lower.startswith("o1") or model_lower.startswith("o3"):
        return "openai_agent_sdk"

    # Anthropic models (even on Bedrock use Claude SDK)
    if model_lower.startswith("claude") or model_lower.startswith("anthropic.claude-") or model_lower.startswith("us.anthropic.claude-"):
        return "claude_sdk"

    # Other Bedrock models use LangChain
    # Check for common Bedrock provider prefixes
    bedrock_providers = [
        "cohere.",
        "meta.",
        "amazon.",
        "ai21.",
        "stability.",
        "mistral.",
        "deepseek.",
    ]
    for provider_prefix in bedrock_providers:
        if model_lower.startswith(provider_prefix):
            return "langchain"

    # If it's a Bedrock model ID format but not Anthropic, assume LangChain
    if "." in model_lower and ":" in model_lower:
        return "langchain"

    # OpenRouter models use langchain-openai
    openrouter_prefixes = [
        "moonshotai/", "meta-llama/", "mistralai/", "deepseek/", "qwen/",
        "google/", "openai/", "anthropic/", "cohere/", "perplexity/",
        "fireworks/", "together/", "openrouter/",
    ]
    for prefix in openrouter_prefixes:
        if model_lower.startswith(prefix):
            return "langchain_openai"

    # Models with "/" that aren't Bedrock format are likely OpenRouter
    if "/" in model_lower and "." not in model_lower.split("/")[0]:
        return "langchain_openai"

    # Default: try to infer from provider registry
    # This is a fallback - should be explicit in most cases
    return "langchain"


def _is_anthropic_bedrock_model(model: str) -> bool:
    """Check if a model is an Anthropic model on Bedrock."""
    model_lower = model.lower()
    return (
        model_lower.startswith("anthropic.claude-") or
        model_lower.startswith("us.anthropic.claude-") or
        (model_lower.startswith("claude") and _has_bedrock_credentials())
    )


def _is_non_anthropic_bedrock_model(model: str) -> bool:
    """Check if a model is a non-Anthropic Bedrock model."""
    model_lower = model.lower()
    
    # Exclude Anthropic models
    if _is_anthropic_bedrock_model(model):
        return False
    
    # Check for Bedrock provider prefixes
    bedrock_providers = [
        "cohere.",
        "meta.",
        "amazon.",
        "ai21.",
        "stability.",
        "mistral.",
        "deepseek.",
    ]
    for provider_prefix in bedrock_providers:
        if model_lower.startswith(provider_prefix):
            return True
    
    # Check for Bedrock model ID format (provider.model:version)
    if "." in model_lower and ":" in model_lower:
        # If it's not Anthropic and has Bedrock format, it's a non-Anthropic Bedrock model
        return True

    return False


def _is_openrouter_model(model: str) -> bool:
    """
    Check if a model should use the OpenRouter provider.

    OpenRouter model IDs typically use the format: provider/model-name
    Examples: moonshotai/kimi-k2, meta-llama/llama-3.3-70b-instruct
    """
    model_lower = model.lower()

    # Exclude Bedrock models which also use "/" but in different format
    if _is_anthropic_bedrock_model(model) or _is_non_anthropic_bedrock_model(model):
        return False

    # OpenRouter model prefixes (provider/model format)
    openrouter_prefixes = [
        "moonshotai/",      # Kimi 2.5
        "meta-llama/",      # Meta Llama models
        "mistralai/",       # Mistral models
        "deepseek/",        # DeepSeek models
        "qwen/",            # Qwen models
        "google/",          # Google models via OpenRouter
        "openai/",          # OpenAI models via OpenRouter (for API key consolidation)
        "anthropic/",       # Anthropic models via OpenRouter
        "cohere/",          # Cohere models via OpenRouter
        "perplexity/",      # Perplexity models
        "fireworks/",       # Fireworks models
        "together/",        # Together AI models
        "openrouter/",      # Explicit OpenRouter prefix
    ]

    for prefix in openrouter_prefixes:
        if model_lower.startswith(prefix):
            return True

    # Models with "/" that aren't Bedrock format are likely OpenRouter
    # (Bedrock uses "provider.model:version" format)
    if "/" in model_lower and "." not in model_lower.split("/")[0]:
        return True

    return False


def get_provider(model: str, api_key: str | None = None, region: str | None = None) -> BaseProvider:
    """
    Get the appropriate provider for a given model name.
    
    Uses pattern matching to detect provider from model name:
    - anthropic.claude-* → BedrockProvider (AWS Bedrock)
    - claude-* → BedrockProvider if AWS credentials available, else AnthropicProvider
    - gpt-* → OpenAIProvider
    
    Can be overridden with ARSBENCH_PROVIDER environment variable.
    
    Args:
        model: Model name (e.g., "gpt-5.2", "claude-3.5-sonnet", "anthropic.claude-3-haiku-20240307-v1:0")
        api_key: Optional API key (defaults to environment variable)
        region: Optional AWS region for Bedrock (defaults to AWS_REGION env var or us-east-1)
    
    Returns:
        Provider instance for the model
    
    Raises:
        ValueError: If model provider cannot be determined
    """
    # Check for environment variable override
    provider_override = os.getenv("ARSBENCH_PROVIDER")
    
    if provider_override:
        provider_name = provider_override.lower()
        if provider_name == "openai":
            return OpenAIProvider(model=model, api_key=api_key)
        elif provider_name in ("anthropic", "claude"):
            return AnthropicProvider(model=model, api_key=api_key)
        elif provider_name == "bedrock":
            # Check if it's Anthropic or other Bedrock model
            if _is_anthropic_bedrock_model(model):
                return BedrockProvider(model=model, api_key=api_key, region=region)
            else:
                return LangChainBedrockProvider(model=model, api_key=api_key, region=region)
        elif provider_name == "langchain":
            return LangChainBedrockProvider(model=model, api_key=api_key, region=region)
        elif provider_name == "openrouter":
            return OpenRouterProvider(model=model, api_key=api_key)
        else:
            raise ValueError(f"Unknown provider override: {provider_override}")
    
    # Pattern matching based on model name
    model_lower = model.lower()
    
    # Check for AWS Bedrock model IDs
    # Anthropic models on Bedrock use BedrockProvider (Claude SDK)
    if model_lower.startswith("anthropic.claude-") or model_lower.startswith("us.anthropic.claude-"):
        return BedrockProvider(model=model, api_key=api_key, region=region)
    # Amazon models (non-Anthropic) use LangChain
    elif model_lower.startswith("amazon."):
        return LangChainBedrockProvider(model=model, api_key=api_key, region=region)
    elif model_lower.startswith("claude"):
        # For Claude models, prefer Bedrock if AWS credentials are available
        # This allows using simple model names like "claude-3-5-sonnet" with Bedrock
        if _has_bedrock_credentials():
            bedrock_model = _normalize_claude_to_bedrock_model(model)
            return BedrockProvider(model=bedrock_model, api_key=api_key, region=region)
        elif _has_anthropic_api_key():
            return AnthropicProvider(model=model, api_key=api_key)
        else:
            raise ValueError(
                f"No credentials found for Claude model '{model}'. "
                f"Set either ANTHROPIC_API_KEY or AWS Bedrock credentials "
                f"(AWS_BEARER_TOKEN_BEDROCK or AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY)."
            )
    elif model_lower.startswith("gpt") or model_lower.startswith("o1") or model_lower.startswith("o3"):
        # OpenAI models: GPT series and reasoning models (o1, o3)
        return OpenAIProvider(model=model, api_key=api_key)
    elif _is_non_anthropic_bedrock_model(model):
        # Non-Anthropic Bedrock models use LangChain
        return LangChainBedrockProvider(model=model, api_key=api_key, region=region)
    elif _is_openrouter_model(model):
        # OpenRouter models (provider/model format)
        if _has_openrouter_api_key():
            return OpenRouterProvider(model=model, api_key=api_key)
        else:
            raise ValueError(
                f"OpenRouter API key required for model '{model}'. "
                f"Set OPENROUTER_API_KEY environment variable."
            )
    else:
        raise ValueError(
            f"Cannot determine provider for model: {model}. "
            f"Model name should start with 'claude', 'gpt', a Bedrock provider prefix "
            f"(e.g., 'cohere.', 'meta.', 'amazon.'), or an OpenRouter prefix "
            f"(e.g., 'moonshotai/', 'meta-llama/'), or set ARSBENCH_PROVIDER environment variable."
        )
