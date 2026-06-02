"""Service to fetch model metadata (release dates) from provider APIs."""

import os
import re
from datetime import datetime
from typing import Optional

import httpx


def normalize_model_name(model_name: str) -> str:
    """
    Normalize Bedrock/provider-prefixed model names to core model ID.

    Examples:
        "anthropic.claude-3-5-sonnet-20241022-v2:0" -> "claude-3-5-sonnet-20241022"
        "amazon.nova-pro-v1:0" -> "nova-pro"
        "meta.llama3-70b-instruct-v1:0" -> "llama3-70b-instruct"
        "gpt-4o" -> "gpt-4o"
    """
    name = model_name

    # Remove provider prefix (e.g., "anthropic.", "amazon.", "meta.")
    if "." in name:
        name = name.split(".", 1)[1]

    # Remove version suffix (e.g., "-v1:0", "-v2:0", ":0")
    name = re.sub(r"-v\d+:\d+$", "", name)
    name = re.sub(r":\d+$", "", name)

    return name


def parse_date_from_model_name(model_name: str) -> Optional[datetime]:
    """
    Extract release date from model name if it contains a date stamp.

    Examples:
        "claude-3-5-sonnet-20241022" -> datetime(2024, 10, 22)
        "gpt-4-0613" -> datetime(2023, 6, 13)
    """
    # Match YYYYMMDD format (e.g., -20241022)
    match = re.search(r"-(\d{4})(\d{2})(\d{2})", model_name)
    if match:
        year, month, day = match.groups()
        try:
            return datetime(int(year), int(month), int(day))
        except ValueError:
            pass

    # Match MMDD format with implicit year (e.g., -0613 for GPT models)
    match = re.search(r"-(\d{2})(\d{2})$", model_name)
    if match:
        month, day = match.groups()
        # Assume 2023 for older GPT models, 2024 for newer
        year = 2024 if int(month) > 6 else 2023
        try:
            return datetime(year, int(month), int(day))
        except ValueError:
            pass

    return None


def model_names_match(api_model_id: str, db_model_name: str) -> bool:
    """
    Check if an API model ID matches a database model name.
    Handles various naming conventions.
    """
    api_lower = api_model_id.lower()
    db_lower = db_model_name.lower()
    db_normalized = normalize_model_name(db_model_name).lower()

    # Exact match
    if api_lower == db_lower or api_lower == db_normalized:
        return True

    # Substring match (API model ID in DB name or vice versa)
    if api_lower in db_normalized or db_normalized in api_lower:
        return True

    # For Claude models, check if core name matches
    # e.g., "claude-3-5-sonnet-20241022" matches "anthropic.claude-3-5-sonnet-20241022-v2:0"
    if "claude" in api_lower and "claude" in db_lower:
        # Extract just the model variant (e.g., "claude-3-5-sonnet")
        api_base = re.sub(r"-\d{8}.*$", "", api_lower)
        db_base = re.sub(r"-\d{8}.*$", "", db_normalized)
        if api_base == db_base:
            return True

    return False


async def fetch_openai_model_date(model_name: str) -> Optional[datetime]:
    """Fetch release date from OpenAI /v1/models API."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    normalized = normalize_model_name(model_name)

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=30.0,
            )
            if resp.status_code != 200:
                return None

            data = resp.json()
            for model in data.get("data", []):
                api_id = model.get("id", "")
                if model_names_match(api_id, model_name) or model_names_match(api_id, normalized):
                    created = model.get("created")
                    if created:
                        return datetime.fromtimestamp(created)
    except Exception:
        pass
    return None


async def fetch_anthropic_model_date(model_name: str) -> Optional[datetime]:
    """Fetch release date from Anthropic /v1/models API."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    normalized = normalize_model_name(model_name)

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.anthropic.com/v1/models",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                timeout=30.0,
            )
            if resp.status_code != 200:
                return None

            data = resp.json()
            for model in data.get("data", []):
                api_id = model.get("id", "")
                if model_names_match(api_id, model_name) or model_names_match(api_id, normalized):
                    created_at = model.get("created_at")
                    if created_at:
                        return datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except Exception:
        pass
    return None


async def fetch_openrouter_model_date(model_name: str) -> Optional[datetime]:
    """Fetch release date from OpenRouter /v1/models API (covers many providers)."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return None

    normalized = normalize_model_name(model_name)

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://openrouter.ai/api/v1/models",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "HTTP-Referer": "https://github.com/arsbench/arsbench",
                },
                timeout=30.0,
            )
            if resp.status_code != 200:
                return None

            data = resp.json()
            for model in data.get("data", []):
                api_id = model.get("id", "")
                if model_names_match(api_id, model_name) or model_names_match(api_id, normalized):
                    created = model.get("created")
                    if created:
                        return datetime.fromtimestamp(created)
    except Exception:
        pass
    return None


async def fetch_model_release_date(model_name: str, provider: str) -> Optional[datetime]:
    """
    Fetch release date for a model from the appropriate provider API.
    Falls back to parsing date from model name if API lookup fails.

    Args:
        model_name: Model name/ID (e.g., "gpt-4o", "anthropic.claude-3-5-sonnet-20241022-v2:0")
        provider: Provider name (e.g., "openai", "anthropic", "meta", "amazon")

    Returns:
        Release date as datetime, or None if not found
    """
    provider_lower = provider.lower()

    # Try provider-specific API first
    if provider_lower == "openai":
        date = await fetch_openai_model_date(model_name)
        if date:
            return date

    if provider_lower == "anthropic":
        date = await fetch_anthropic_model_date(model_name)
        if date:
            return date

    # Try OpenRouter for all providers (Bedrock, Meta, Mistral, etc.)
    date = await fetch_openrouter_model_date(model_name)
    if date:
        return date

    # Fallback: parse date from model name if present
    return parse_date_from_model_name(model_name)
