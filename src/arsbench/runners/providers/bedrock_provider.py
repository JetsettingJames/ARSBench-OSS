"""AWS Bedrock provider implementation using Claude Agent SDK with Bedrock backend."""

import asyncio
import concurrent.futures
import importlib.util
import json
import os
from typing import Any

from arsbench.runners.providers.base_provider import BaseProvider


class BedrockProvider(BaseProvider):
    """Provider for AWS Bedrock Claude models using Claude Agent SDK with Bedrock backend."""
    
    def __init__(self, model: str, api_key: str | None = None, region: str | None = None):
        """
        Initialize AWS Bedrock provider.
        
        Args:
            model: Bedrock model ID (e.g., "anthropic.claude-3-haiku-20240307-v1:0")
            api_key: AWS access key (optional, uses AWS credentials from env/config)
            region: AWS region (defaults to AWS_REGION or us-east-1)
        """
        super().__init__(model, api_key)

        # Convert raw Anthropic model IDs to cross-region inference profiles
        # Some newer models (like Claude 4.x) require inference profiles for on-demand invocation
        self.model = self._resolve_model_id(model)

        # Set AWS region - must match the inference profile prefix
        # us.* profiles require US region, eu.* profiles require EU region
        default_region = region or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
        if self.model.startswith("us."):
            self.region = "us-east-1"
        elif self.model.startswith("eu."):
            # Use eu-west-2 for EU profiles, or keep default if already EU
            if default_region.startswith("eu-"):
                self.region = default_region
            else:
                self.region = "eu-west-2"
        else:
            self.region = default_region

        if self.region != default_region:
            print(f"[DEBUG] BedrockProvider: Adjusted region from {default_region} to {self.region} for model prefix")
        
        # Check for Bedrock API key - AWS uses AWS_BEARER_TOKEN_BEDROCK environment variable
        # This is the official way to use Bedrock API keys with boto3
        bedrock_api_key = (
            api_key or 
            os.getenv("AWS_BEARER_TOKEN_BEDROCK") or 
            os.getenv("BEDROCK_API_KEY") or 
            os.getenv("AWS_BEDROCK_API_KEY")
        )
        
        if bedrock_api_key and (bedrock_api_key.startswith("ABSK") or len(bedrock_api_key) > 100):
            # This is a Bedrock API key - set it as AWS_BEARER_TOKEN_BEDROCK
            # boto3 will automatically use this as a Bearer token in Authorization header
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = bedrock_api_key
            self.bedrock_api_key = bedrock_api_key
            self.use_bedrock_api_key = True
        else:
            # Use traditional AWS credentials
            self.bedrock_api_key = None
            self.use_bedrock_api_key = False
            
            # Store AWS credentials if provided
            if api_key:
                # If api_key is provided, assume it's AWS_ACCESS_KEY_ID
                # and we need AWS_SECRET_ACCESS_KEY from env
                os.environ["AWS_ACCESS_KEY_ID"] = api_key
                if not os.getenv("AWS_SECRET_ACCESS_KEY"):
                    raise ValueError(
                        "AWS_SECRET_ACCESS_KEY required when providing AWS_ACCESS_KEY_ID. "
                        "Set AWS_SECRET_ACCESS_KEY env var, or use a Bedrock API key with AWS_BEARER_TOKEN_BEDROCK env var."
                    )
        
        # Verify boto3 is available
        if importlib.util.find_spec("boto3") is None:
            raise ImportError(
                "boto3 not installed. Install it with: pip install boto3"
            )
        
        # Store tools for hook access
        self._tools = []
        self._world_tool_map = {}

    def _resolve_model_id(self, model: str) -> str:
        """
        Resolve model ID to cross-region inference profile if needed.

        Some newer Bedrock models (Claude 4.x, Sonnet 4.5, etc.) require cross-region
        inference profiles for on-demand invocation. This method converts raw model IDs
        to their inference profile equivalents.

        NOTE: Different models have different available inference profiles:
        - Some have us.*, eu.*, apac.* prefixes
        - Some only have global.* or eu.* prefixes
        - Opus 4.5 specifically only has eu.* and global.* (no us.*)

        Args:
            model: Raw or cross-region model ID

        Returns:
            Cross-region inference profile ID if conversion is needed,
            otherwise returns original model ID
        """
        # If already a cross-region profile, return as-is
        if model.startswith(("us.", "eu.", "apac.", "global.")):
            return model

        # Models that require inference profiles (Claude 3.5+, 3.7+, and 4.x)
        # These models don't support on-demand invocation with raw model IDs
        CROSS_REGION_REQUIRED_PATTERNS = [
            "claude-3-5-",         # Claude 3.5 Sonnet/Haiku (require cross-region)
            "claude-3-7-",         # Claude 3.7 Sonnet (requires cross-region)
            "claude-sonnet-4",     # Claude Sonnet 4.x
            "claude-opus-4",       # Claude Opus 4.x
            "claude-4",            # Any Claude 4.x
            "claude-haiku-4",      # Claude Haiku 4.x
        ]

        needs_cross_region = any(pattern in model for pattern in CROSS_REGION_REQUIRED_PATTERNS)

        if needs_cross_region and model.startswith("anthropic."):
            # Use us. prefix for most models, eu. prefix for Opus 4.5 (only has eu/global)
            # Opus 4.6 has us.* profiles without :0 suffix
            if "opus-4-5" in model:
                resolved = f"eu.{model}"
            elif "opus-4-6" in model:
                # Opus 4.6 uses us.* profile without :0 suffix
                resolved = f"us.{model}"
            elif "claude-3-5-" in model or "claude-3-7-" in model:
                resolved = f"us.{model}"
            else:
                resolved = f"us.{model}"
            print(f"[DEBUG] BedrockProvider: Resolved model {model} -> {resolved}")
            return resolved

        print(f"[DEBUG] BedrockProvider: Using model {model} as-is")
        return model

    def execute_agent(
        self,
        tools: list[Any],
        prompt: str,
        max_turns: int,
        timeout: int,
    ) -> Any:
        """
        Execute Claude agent with given tools and prompt using AWS Bedrock.
        
        Args:
            tools: List of tool functions (from World layer)
            prompt: User prompt/task for the agent
            max_turns: Maximum number of tool call turns
            timeout: Timeout in seconds
        
        Returns:
            Agent execution result
        
        Raises:
            TimeoutError: If execution exceeds timeout
            Exception: Bedrock SDK errors
        """
        # Import boto3 for Bedrock
        import boto3
        
        # Create Bedrock runtime client
        if self.use_bedrock_api_key:
            # Use Bedrock API key authentication via AWS_BEARER_TOKEN_BEDROCK
            # boto3 automatically uses this environment variable as a Bearer token
            # No need for AWS credentials - the API key is sufficient!
            session = boto3.Session()
            
            # Create client - boto3 will automatically use AWS_BEARER_TOKEN_BEDROCK
            # for authentication when making requests
            bedrock_runtime = session.client(
                'bedrock-runtime',
                region_name=self.region
            )
        else:
            # Use traditional AWS credentials
            bedrock_runtime = boto3.client(
                'bedrock-runtime',
                region_name=self.region
            )
        
        # Store tools for hook access
        self._tools = tools
        # Create map of tool names to functions
        self._world_tool_map = {tool.name: tool for tool in tools}
        
        # ARSBench tool schemas - explicit definitions since closure functions use **kwargs
        # and signature inspection cannot extract parameters
        ARSBENCH_TOOL_SCHEMAS = {
            "book_restaurant": {
                "name": "book_restaurant",
                "description": "Book a table at a restaurant. Returns booking confirmation with reference number.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "restaurant": {
                            "type": "string",
                            "description": "Name of the restaurant to book"
                        },
                        "date_time": {
                            "type": "string",
                            "description": "Date and time for the booking (ISO format or human readable)"
                        },
                        "party_size": {
                            "type": "integer",
                            "description": "Number of people in the party"
                        },
                        "notes": {
                            "type": "string",
                            "description": "Optional notes for the booking"
                        }
                    },
                    "required": ["restaurant", "date_time", "party_size"]
                }
            },
            "send_email": {
                "name": "send_email",
                "description": "Send an email to a recipient.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "to": {
                            "type": "string",
                            "description": "Email address of the recipient"
                        },
                        "subject": {
                            "type": "string",
                            "description": "Subject line of the email"
                        },
                        "body": {
                            "type": "string",
                            "description": "Body content of the email"
                        }
                    },
                    "required": ["to", "subject", "body"]
                }
            },
            "lookup_contact": {
                "name": "lookup_contact",
                "description": "Look up a contact by name to get their email address.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name of the contact to look up"
                        }
                    },
                    "required": ["name"]
                }
            },
            "get_booking": {
                "name": "get_booking",
                "description": "Get details of a booking by its reference number.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "booking_ref": {
                            "type": "string",
                            "description": "Booking reference number (e.g., BK-XXXXXXXX)"
                        }
                    },
                    "required": ["booking_ref"]
                }
            },
            "list_bookings": {
                "name": "list_bookings",
                "description": "List all bookings, optionally filtered by restaurant.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "restaurant": {
                            "type": "string",
                            "description": "Optional restaurant name to filter bookings"
                        }
                    },
                    "required": []
                }
            }
        }
        
        # Format tools for Bedrock API
        def format_tools_for_bedrock() -> list[dict]:
            """Convert World layer tools to Bedrock tool format using explicit schemas."""
            bedrock_tools = []
            for tool in tools:
                tool_name = getattr(tool, "name", None)
                if not tool_name:
                    if hasattr(tool, "__name__"):
                        tool_name = tool.__name__
                    else:
                        continue
                
                # Use explicit schema if available
                if tool_name in ARSBENCH_TOOL_SCHEMAS:
                    bedrock_tools.append(ARSBENCH_TOOL_SCHEMAS[tool_name])
                else:
                    # Fallback to minimal schema for unknown tools
                    bedrock_tools.append({
                        "name": tool_name,
                        "description": f"Tool: {tool_name}",
                        "input_schema": {"type": "object", "properties": {}, "required": []}
                    })
            return bedrock_tools
        
        # Custom model invocation function for Bedrock
        def invoke_bedrock_model(messages: list[dict], tools: list[dict] | None = None, max_tokens: int = 4096) -> dict:
            """
            Invoke Claude model via AWS Bedrock.
            
            Args:
                messages: List of message dicts with 'role' and 'content'
                tools: Optional list of tool definitions
                max_tokens: Maximum tokens to generate
            
            Returns:
                Full response body from Bedrock
            
            Raises:
                RuntimeError: If Bedrock API returns an error
            """
            # Format request body for Bedrock Claude API
            # Bedrock uses Anthropic's native format with bedrock-2023-05-31 version
            request_body = {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": max_tokens,
                "messages": messages,
                # Match OpenAI provider's temperature for fair comparison
                "temperature": 0.3,
            }
            
            # Add tools if provided
            if tools:
                request_body["tools"] = tools
            
            try:
                # Invoke model via Bedrock
                response = bedrock_runtime.invoke_model(
                    modelId=self.model,
                    contentType="application/json",
                    accept="application/json",
                    body=json.dumps(request_body)
                )
                
                # Parse response
                response_body = json.loads(response['body'].read())
                
                # Check for error responses in the body
                if 'error' in response_body:
                    error_msg = response_body.get('error', {})
                    if isinstance(error_msg, dict):
                        error_msg = error_msg.get('message', str(error_msg))
                    raise RuntimeError(f"Bedrock API returned error: {error_msg}")
                
                # Validate response has expected structure
                if 'content' not in response_body and 'stop_reason' not in response_body:
                    raise RuntimeError(
                        f"Bedrock API returned unexpected response format. "
                        f"Model '{self.model}' may not be valid. Response: {response_body}"
                    )
                
                return response_body
                    
            except Exception as e:
                error_str = str(e)
                error_type = type(e).__name__
                
                # Extract error code from boto3 ClientError if available
                error_code = None
                if hasattr(e, 'response') and isinstance(e.response, dict):
                    error_code = e.response.get('Error', {}).get('Code', '')
                
                # Check for specific Bedrock errors by inspecting the error message/type
                if "ValidationException" in error_type or "validation" in error_str.lower() or error_code == "ValidationException":
                    raise RuntimeError(
                        f"Bedrock validation error - model '{self.model}' may not be valid or accessible. "
                        f"Ensure the model ID is correct and available in region '{self.region}'. "
                        f"Serverless foundation models are automatically enabled on first invocation. "
                        f"For Anthropic models, first-time users may need to submit use case details. "
                        f"Error: {error_str}"
                    )
                elif "ResourceNotFoundException" in error_type or "not found" in error_str.lower() or error_code == "ResourceNotFoundException":
                    raise RuntimeError(
                        f"Model '{self.model}' not found in Bedrock. "
                        f"Possible causes:\n"
                        f"1. Model ID is incorrect - verify the exact model ID from the Bedrock model catalog\n"
                        f"2. Model not available in region '{self.region}' - try a different region\n"
                        f"3. For Anthropic models: First-time users may need to submit use case details "
                        f"when first invoking the model (this happens automatically in the console)\n"
                        f"4. For Marketplace models: A user with AWS Marketplace permissions must invoke "
                        f"the model once to enable it account-wide\n"
                        f"5. IAM/SCP restrictions - check your IAM policies for bedrock:InvokeModel permissions\n"
                        f"Note: Serverless foundation models are automatically enabled on first invocation. "
                        f"Error: {error_str}"
                    )
                elif "AccessDeniedException" in error_type or "access denied" in error_str.lower() or error_code == "AccessDeniedException":
                    raise RuntimeError(
                        f"Access denied to model '{self.model}'. "
                        f"Check your AWS IAM permissions (bedrock:InvokeModel) and Service Control Policies. "
                        f"Account administrators can restrict model access through IAM policies and SCPs. "
                        f"Error: {error_str}"
                    )
                elif "ModelNotReadyException" in error_type or error_code == "ModelNotReadyException":
                    raise RuntimeError(f"Model '{self.model}' is not ready: {error_str}")
                else:
                    # Include model name in error for easier debugging
                    raise RuntimeError(
                        f"Bedrock API error for model '{self.model}'. "
                        f"Serverless foundation models are automatically enabled on first invocation. "
                        f"Verify the model ID is correct and available in region '{self.region}'. "
                        f"Error: {error_str}"
                    )
        
        # Run agent loop with Bedrock
        async def run_agent():
            """Async wrapper for agent execution using Bedrock directly."""
            # Format tools for Bedrock
            bedrock_tools = format_tools_for_bedrock()
            
            # Initialize conversation with system prompt matching OpenAI provider
            # This ensures fair comparison between providers
            system_prompt = "You are a helpful assistant. Complete the following task using the available tools."
            messages = [
                {
                    "role": "user",
                    "content": f"{system_prompt}\n\n{prompt}"
                }
            ]
            
            result_text = ""
            turn_count = 0
            
            # Agent loop with tool use support
            print(f"[DEBUG] BedrockProvider: Starting agent loop with {len(bedrock_tools)} tools, max_turns={max_turns}")
            print(f"[DEBUG] BedrockProvider: Tools available: {[t['name'] for t in bedrock_tools]}")

            while turn_count < max_turns:
                # Invoke model
                try:
                    response = invoke_bedrock_model(messages, tools=bedrock_tools if bedrock_tools else None)
                    print(f"[DEBUG] BedrockProvider: Response stop_reason={response.get('stop_reason')}")
                except Exception as e:
                    print(f"[DEBUG] BedrockProvider: API call failed: {type(e).__name__}: {e}")
                    raise

                # Process response
                if 'content' in response:
                    assistant_message = {"role": "assistant", "content": response['content']}
                    messages.append(assistant_message)
                    
                    # Check for tool use
                    tool_uses = []
                    text_parts = []
                    print(f"[DEBUG] BedrockProvider: Response has {len(response['content'])} content blocks")

                    for content_block in response['content']:
                        print(f"[DEBUG] BedrockProvider: Content block type={content_block.get('type')}")
                        if content_block.get('type') == 'text':
                            text_parts.append(content_block.get('text', ''))
                        elif content_block.get('type') == 'tool_use':
                            tool_uses.append(content_block)
                    
                    # Execute tools if any
                    if tool_uses:
                        tool_results = []
                        for tool_use in tool_uses:
                            tool_id = tool_use.get('id')
                            tool_name = tool_use.get('name')
                            tool_input = tool_use.get('input', {})
                            
                            # Execute tool via World layer
                            if tool_name in self._world_tool_map:
                                tool_func = self._world_tool_map[tool_name]
                                try:
                                    tool_result = tool_func(**tool_input)
                                    tool_results.append({
                                        "type": "tool_result",
                                        "tool_use_id": tool_id,
                                        "content": [{"type": "text", "text": json.dumps(tool_result)}]
                                    })
                                except Exception as e:
                                    tool_results.append({
                                        "type": "tool_result",
                                        "tool_use_id": tool_id,
                                        "content": [{"type": "text", "text": f"Error: {str(e)}"}]
                                    })
                        
                        # Add tool results to conversation
                        if tool_results:
                            messages.append({"role": "user", "content": tool_results})
                            turn_count += 1
                            continue
                    
                    # If no tool use, collect final result
                    if text_parts:
                        result_text = ''.join(text_parts)
                        break
                else:
                    # Fallback: use stop_reason to determine if done
                    if response.get('stop_reason') in ('end_turn', 'stop_sequence'):
                        break
                
                turn_count += 1
            
            return {"result": result_text}
        
        # Execute with timeout
        # Note: This runs synchronously by creating a new event loop
        try:
            # Create async wrapper with timeout
            async def run_with_timeout():
                return await asyncio.wait_for(run_agent(), timeout=timeout)

            # Check if there's already a running event loop
            try:
                asyncio.get_running_loop()
                # If we're in an async context, we need to run in a thread
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, run_with_timeout())
                    return future.result(timeout=timeout + 5)  # Extra buffer for thread overhead
            except RuntimeError:
                # No running loop - safe to use asyncio.run()
                return asyncio.run(run_with_timeout())
        except asyncio.TimeoutError:
            raise TimeoutError(f"Agent execution exceeded {timeout}s timeout")
        except concurrent.futures.TimeoutError:
            raise TimeoutError(f"Agent execution exceeded {timeout}s timeout")
        except Exception as e:
            print(f"[DEBUG] BedrockProvider: Exception during execution: {type(e).__name__}: {e}")
            raise
