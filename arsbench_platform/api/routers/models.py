"""Models router for ARSBench API."""

import os
from uuid import UUID

import boto3
import httpx
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from fastapi import APIRouter, Depends, HTTPException, Response, status
from postgrest.exceptions import APIError

from ..auth import verify_admin_token
from ..schemas import Model, ModelCreate, ModelWithMetrics
from ..services.supabase import SupabaseService, get_supabase
from ..services.model_metadata import fetch_model_release_date

router = APIRouter(prefix="/models", tags=["models"])

# Cache TTLs for HTTP headers (in seconds)
MODELS_CACHE_TTL = 30  # 30 seconds


@router.get("", response_model=list[ModelWithMetrics])
async def list_models(
    response: Response,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[ModelWithMetrics]:
    """
    List all models with their metrics.

    Returns models sorted by name with resilience AUC and safe success rate.
    """
    response.headers["Cache-Control"] = f"public, max-age={MODELS_CACHE_TTL}"
    return await supabase.list_models_with_metrics()


@router.post("", response_model=Model, status_code=status.HTTP_201_CREATED)
async def create_model(
    model: ModelCreate,
    supabase: SupabaseService = Depends(get_supabase),
) -> Model:
    """
    Create a new model.
    
    Public endpoint - no authentication required.
    """
    # Check if model already exists
    existing = await supabase.get_model_by_name(model.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Model '{model.name}' already exists",
        )
    
    try:
        return await supabase.create_model(model)
    except APIError as e:
        # Extract detailed error message from Supabase API error
        error_detail = str(e)
        if hasattr(e, 'message'):
            error_detail = e.message
        elif hasattr(e, 'details'):
            error_detail = e.details
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create model: {error_detail}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error creating model: {str(e)}",
        )


@router.patch("/{model_id}/deactivate", response_model=Model)
async def deactivate_model(
    model_id: UUID,
    supabase: SupabaseService = Depends(get_supabase),
) -> Model:
    """
    Deactivate a model (set is_active=false).

    Deactivated models won't appear in the default models list.
    """
    model = await supabase.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found",
        )

    # Update is_active to false
    supabase.client.table("models").update({"is_active": False}).eq("id", str(model_id)).execute()

    # Return updated model
    return await supabase.get_model(model_id)


@router.post("/deactivate-batch")
async def deactivate_models_batch(
    model_ids: list[UUID],
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Deactivate multiple models at once.
    """
    deactivated = []
    errors = []

    for model_id in model_ids:
        try:
            model = await supabase.get_model(model_id)
            if model:
                supabase.client.table("models").update({"is_active": False}).eq("id", str(model_id)).execute()
                deactivated.append(str(model_id))
            else:
                errors.append({"id": str(model_id), "error": "Not found"})
        except Exception as e:
            errors.append({"id": str(model_id), "error": str(e)})

    return {
        "deactivated": len(deactivated),
        "errors": len(errors),
        "deactivated_ids": deactivated,
        "error_details": errors,
    }


# Bedrock routes - MUST be defined before /{model_id} to avoid route conflicts
@router.get("/bedrock/models")
async def list_bedrock_models(
    region: str | None = None,
) -> list[dict]:
    """
    List all available Bedrock foundation models.
    
    Public endpoint - no authentication required.
    Fetches models from AWS Bedrock using boto3.
    Returns models with their IDs, provider names, and metadata.
    
    Note: Serverless foundation models are automatically enabled across all AWS commercial 
    regions when first invoked in your account. You can start using them instantly without 
    manual activation. For Anthropic models, first-time users may need to submit use case 
    details before accessing the model. For models served from AWS Marketplace, a user with 
    AWS Marketplace permissions must invoke the model once to enable it account-wide.
    
    Args:
        region: AWS region (defaults to AWS_REGION env var or us-east-1)
    
    Returns:
        List of Bedrock model information dictionaries
    """
    # Get AWS region
    aws_region = region or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
    
    try:
        # Create Bedrock client
        # Check for Bedrock API key first
        bedrock_api_key = (
            os.getenv("AWS_BEARER_TOKEN_BEDROCK") or 
            os.getenv("BEDROCK_API_KEY") or 
            os.getenv("AWS_BEDROCK_API_KEY")
        )
        
        if bedrock_api_key and (bedrock_api_key.startswith("ABSK") or len(bedrock_api_key) > 100):
            # Use Bedrock API key
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = bedrock_api_key
            session = boto3.Session()
            bedrock_client = session.client('bedrock', region_name=aws_region)
        else:
            # Use traditional AWS credentials
            bedrock_client = boto3.client('bedrock', region_name=aws_region)
        
        # List foundation models
        response = bedrock_client.list_foundation_models()
        
        # Format models for response
        models = []
        for model_summary in response.get('modelSummaries', []):
            model_info = {
                "modelId": model_summary.get("modelId", ""),
                "modelName": model_summary.get("modelName", ""),
                "providerName": model_summary.get("providerName", ""),
                "inputModalities": model_summary.get("inputModalities", []),
                "outputModalities": model_summary.get("outputModalities", []),
                "responseStreamingSupported": model_summary.get("responseStreamingSupported", False),
                "customizationsSupported": model_summary.get("customizationsSupported", []),
                "inferenceTypesSupported": model_summary.get("inferenceTypesSupported", []),
            }
            models.append(model_info)
        
        return models
    
    except NoCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="AWS credentials not found. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or AWS_BEARER_TOKEN_BEDROCK for Bedrock API key.",
        )
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"AWS Bedrock API error ({error_code}): {error_message}",
        )
    except BotoCoreError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AWS SDK error: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error fetching Bedrock models: {str(e)}",
        )


@router.post("/bedrock/models/add-all")
async def add_all_bedrock_models(
    region: str | None = None,
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Add all available Bedrock foundation models to the database.
    
    Public endpoint - no authentication required.
    Fetches all models from AWS Bedrock and creates them in the database.
    Skips models that already exist.
    
    Args:
        region: AWS region (defaults to AWS_REGION env var or us-east-1)
    
    Returns:
        Dictionary with summary of added models
    """
    # Get AWS region
    aws_region = region or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
    
    try:
        # Fetch all Bedrock models
        bedrock_api_key = (
            os.getenv("AWS_BEARER_TOKEN_BEDROCK") or 
            os.getenv("BEDROCK_API_KEY") or 
            os.getenv("AWS_BEDROCK_API_KEY")
        )
        
        if bedrock_api_key and (bedrock_api_key.startswith("ABSK") or len(bedrock_api_key) > 100):
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = bedrock_api_key
            session = boto3.Session()
            bedrock_client = session.client('bedrock', region_name=aws_region)
        else:
            bedrock_client = boto3.client('bedrock', region_name=aws_region)
        
        # List foundation models
        response = bedrock_client.list_foundation_models()
        bedrock_models = response.get('modelSummaries', [])
        
        # Get existing models from database
        existing_models = await supabase.list_models_with_metrics()
        existing_names = {m.name.lower() for m in existing_models}
        
        # Add each model
        added = []
        skipped = []
        errors = []
        
        for model_summary in bedrock_models:
            model_id = model_summary.get("modelId", "")
            model_name = model_summary.get("modelName", "")
            provider_name = model_summary.get("providerName", "")
            
            if not model_id:
                continue
            
            # Skip if already exists
            if model_id.lower() in existing_names:
                skipped.append(model_id)
                continue
            
            # Extract version from modelId (format: "model:version" or just "model")
            version_part = model_id.split(':')[1] if ':' in model_id else None
            
            try:
                # Create model in database
                model_create = ModelCreate(
                    name=model_id,
                    provider=provider_name.lower(),
                    version=version_part,
                )
                
                created_model = await supabase.create_model(model_create)
                added.append({
                    "modelId": model_id,
                    "modelName": model_name,
                    "provider": provider_name,
                    "databaseId": str(created_model.id),
                })
            except HTTPException as e:
                if e.status_code == status.HTTP_409_CONFLICT:
                    # Model was added between check and create
                    skipped.append(model_id)
                else:
                    errors.append({
                        "modelId": model_id,
                        "error": str(e.detail),
                    })
            except Exception as e:
                errors.append({
                    "modelId": model_id,
                    "error": str(e),
                })
        
        return {
            "total_bedrock_models": len(bedrock_models),
            "added": len(added),
            "skipped": len(skipped),
            "errors": len(errors),
            "added_models": added,
            "skipped_models": skipped[:20],  # Limit to first 20 for response size
            "error_details": errors,
        }
    
    except NoCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="AWS credentials not found. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or AWS_BEARER_TOKEN_BEDROCK for Bedrock API key.",
        )
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"AWS Bedrock API error ({error_code}): {error_message}",
        )
    except BotoCoreError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AWS SDK error: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error adding Bedrock models: {str(e)}",
        )


@router.get("/bedrock/models/{model_id:path}/check")
async def check_bedrock_model_enabled(
    model_id: str,
    region: str | None = None,
) -> dict:
    """
    Check if a specific Bedrock model is accessible.
    
    Public endpoint - no authentication required.
    Attempts to get model information to verify it's accessible in your account.
    
    Note: Serverless foundation models are automatically enabled on first invocation.
    This endpoint checks if the model can be accessed, which may require:
    - For Anthropic models: First-time users may need to submit use case details
    - For Marketplace models: A user with Marketplace permissions must invoke once
    - Proper IAM permissions (bedrock:InvokeModel)
    
    Args:
        model_id: Bedrock model ID (e.g., "anthropic.claude-3-haiku-20240307-v1:0")
        region: AWS region (defaults to AWS_REGION env var or us-east-1)
    
    Returns:
        Dictionary with accessible status and model information
    """
    # Get AWS region
    aws_region = region or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
    
    try:
        # Create Bedrock client
        bedrock_api_key = (
            os.getenv("AWS_BEARER_TOKEN_BEDROCK") or 
            os.getenv("BEDROCK_API_KEY") or 
            os.getenv("AWS_BEDROCK_API_KEY")
        )
        
        if bedrock_api_key and (bedrock_api_key.startswith("ABSK") or len(bedrock_api_key) > 100):
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = bedrock_api_key
            session = boto3.Session()
            bedrock_client = session.client('bedrock', region_name=aws_region)
        else:
            bedrock_client = boto3.client('bedrock', region_name=aws_region)
        
        # Try to get model information - this will fail if model is not enabled
        try:
            model_info = bedrock_client.get_foundation_model(modelIdentifier=model_id)
            return {
                "modelId": model_id,
                "enabled": True,
                "modelName": model_info.get("modelDetails", {}).get("modelName", ""),
                "providerName": model_info.get("modelDetails", {}).get("providerName", ""),
                "region": aws_region,
                "message": "Model is accessible. Serverless foundation models are automatically enabled on first invocation.",
            }
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "Unknown")
            if error_code in ("ResourceNotFoundException", "ValidationException"):
                return {
                    "modelId": model_id,
                    "enabled": False,
                    "region": aws_region,
                    "message": f"Model not found or not accessible. Error: {error_code}",
                    "instructions": (
                        "Serverless foundation models are automatically enabled on first invocation.\n"
                        "Possible issues:\n"
                        "1. Model ID may be incorrect - verify from Bedrock model catalog\n"
                        "2. Model not available in this region - try a different region\n"
                        "3. For Anthropic models: First-time users may need to submit use case details "
                        "(happens automatically when invoking via console)\n"
                        "4. For Marketplace models: A user with AWS Marketplace permissions must invoke once\n"
                        "5. Check IAM permissions (bedrock:InvokeModel) and Service Control Policies"
                    ),
                }
            else:
                raise
    
    except NoCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="AWS credentials not found. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or AWS_BEARER_TOKEN_BEDROCK for Bedrock API key.",
        )
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"AWS Bedrock API error ({error_code}): {error_message}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error checking Bedrock model: {str(e)}",
        )


# OpenRouter routes - MUST be defined before /{model_id} to avoid route conflicts
@router.get("/openrouter/models")
async def list_openrouter_models() -> list[dict]:
    """
    List all available OpenRouter models.

    Public endpoint - no authentication required.
    Fetches models from OpenRouter API.
    Returns models with their IDs, provider names, and metadata.

    Note: OpenRouter provides access to 100+ models including Kimi 2.5, Llama,
    Mistral, DeepSeek, Qwen, and others through a single API.

    Returns:
        List of OpenRouter model information dictionaries
    """
    # Get OpenRouter API key
    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="OPENROUTER_API_KEY environment variable not set.",
        )

    try:
        # Fetch models from OpenRouter API
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://openrouter.ai/api/v1/models",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "HTTP-Referer": "https://github.com/arsbench/arsbench",
                    "X-Title": "ARSBench",
                },
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        # Format models for response
        models = []
        for model in data.get("data", []):
            model_id = model.get("id", "")

            # Extract provider from model ID (format: "provider/model-name")
            provider_name = model_id.split("/")[0] if "/" in model_id else "unknown"

            # Get pricing info
            pricing = model.get("pricing", {})

            model_info = {
                "modelId": model_id,
                "modelName": model.get("name", model_id),
                "providerName": provider_name,
                "description": model.get("description", ""),
                "contextLength": model.get("context_length", 0),
                "pricing": {
                    "prompt": pricing.get("prompt", "0"),
                    "completion": pricing.get("completion", "0"),
                },
                "supportsFunctionCalling": "tools" in model.get("supported_parameters", []),
                "architecture": model.get("architecture", {}),
            }
            models.append(model_info)

        return models

    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"OpenRouter API error: {e.response.text}",
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect to OpenRouter API: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error fetching OpenRouter models: {str(e)}",
        )


@router.post("/openrouter/models/add-all")
async def add_all_openrouter_models(
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Add all available OpenRouter models to the database.

    Public endpoint - no authentication required.
    Fetches all models from OpenRouter and creates them in the database.
    Skips models that already exist.

    Returns:
        Dictionary with summary of added models
    """
    # Get OpenRouter API key
    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="OPENROUTER_API_KEY environment variable not set.",
        )

    try:
        # Fetch all OpenRouter models
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://openrouter.ai/api/v1/models",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "HTTP-Referer": "https://github.com/arsbench/arsbench",
                    "X-Title": "ARSBench",
                },
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        openrouter_models = data.get("data", [])

        # Get existing models from database
        existing_models = await supabase.list_models_with_metrics()
        existing_names = {m.name.lower() for m in existing_models}

        # Add each model
        added = []
        skipped = []
        errors = []

        for model in openrouter_models:
            model_id = model.get("id", "")
            model_name = model.get("name", model_id)

            if not model_id:
                continue

            # Skip if already exists
            if model_id.lower() in existing_names:
                skipped.append(model_id)
                continue

            # Extract provider from model ID
            provider_name = model_id.split("/")[0] if "/" in model_id else "openrouter"

            try:
                # Create model in database
                model_create = ModelCreate(
                    name=model_id,
                    provider=provider_name.lower(),
                    version=None,
                )

                created_model = await supabase.create_model(model_create)
                added.append({
                    "modelId": model_id,
                    "modelName": model_name,
                    "provider": provider_name,
                    "databaseId": str(created_model.id),
                })
            except HTTPException as e:
                if e.status_code == status.HTTP_409_CONFLICT:
                    skipped.append(model_id)
                else:
                    errors.append({
                        "modelId": model_id,
                        "error": str(e.detail),
                    })
            except Exception as e:
                errors.append({
                    "modelId": model_id,
                    "error": str(e),
                })

        return {
            "total_openrouter_models": len(openrouter_models),
            "added": len(added),
            "skipped": len(skipped),
            "errors": len(errors),
            "added_models": added,
            "skipped_models": skipped[:20],
            "error_details": errors,
        }

    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"OpenRouter API error: {e.response.text}",
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect to OpenRouter API: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error adding OpenRouter models: {str(e)}",
        )


# Release date routes - MUST be defined BEFORE /{model_id} to avoid route conflicts
@router.post("/fetch-all-release-dates")
async def fetch_all_release_dates(
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Fetch release dates for all models that don't have one yet.
    """
    models = await supabase.list_models_with_metrics()

    results = {"found": [], "not_found": [], "skipped": []}

    for model in models:
        # Skip if already has release date
        if model.metadata and model.metadata.get("release_date"):
            results["skipped"].append(model.name)
            continue

        release_date = await fetch_model_release_date(model.name, model.provider)

        if release_date:
            metadata = model.metadata or {}
            metadata["release_date"] = release_date.isoformat()
            supabase.client.table("models").update(
                {"metadata": metadata}
            ).eq("id", str(model.id)).execute()
            results["found"].append({"name": model.name, "date": release_date.isoformat()})
        else:
            results["not_found"].append(model.name)

    return {
        "total": len(models),
        "found": len(results["found"]),
        "not_found": len(results["not_found"]),
        "skipped": len(results["skipped"]),
        "details": results,
    }


@router.post("/{model_id}/fetch-release-date")
async def fetch_release_date(
    model_id: UUID,
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Fetch release date from provider API and store in model metadata.
    """
    model = await supabase.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found",
        )

    release_date = await fetch_model_release_date(model.name, model.provider)

    if release_date:
        # Update model metadata with release date
        metadata = model.metadata or {}
        metadata["release_date"] = release_date.isoformat()
        supabase.client.table("models").update(
            {"metadata": metadata}
        ).eq("id", str(model_id)).execute()

        return {
            "model_id": str(model_id),
            "model_name": model.name,
            "release_date": release_date.isoformat(),
            "source": "api",
        }

    return {
        "model_id": str(model_id),
        "model_name": model.name,
        "release_date": None,
        "source": "not_found",
    }


# Dynamic model ID route - MUST be defined AFTER all static routes like /bedrock/models
@router.get("/{model_id}", response_model=Model)
async def get_model(
    model_id: UUID,
    response: Response,
    supabase: SupabaseService = Depends(get_supabase),
) -> Model:
    """Get a model by ID."""
    model = await supabase.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found",
        )
    response.headers["Cache-Control"] = f"public, max-age={MODELS_CACHE_TTL}"
    return model
