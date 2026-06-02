"""Anthropic provider implementation using the official anthropic Python SDK."""

import json
import os
from typing import Any

from arsbench.runners.providers.base_provider import BaseProvider


class AnthropicProvider(BaseProvider):
    """Provider for Anthropic Claude models using the official anthropic Python SDK."""
    
    def __init__(self, model: str, api_key: str | None = None):
        """
        Initialize Anthropic provider.
        
        Args:
            model: Claude model name (e.g., "claude-3.5-sonnet", "claude-3-opus", "claude-3-5-sonnet")
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
        """
        # Normalize model name: convert hyphens to dots for version numbers
        # e.g., "claude-3-5-sonnet" -> "claude-3.5-sonnet"  
        normalized_model = self._normalize_model_name(model)
        super().__init__(normalized_model, api_key)
        
        # Get API key
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("Anthropic API key required. Set ANTHROPIC_API_KEY env var or pass api_key parameter.")
        
        # Store tools for execution
        self._tools = []
        self._world_tool_map = {}
    
    def _normalize_model_name(self, model: str) -> str:
        """
        Normalize Claude model name to API format.
        
        Converts database format (claude-3-5-sonnet) to API format (claude-3-5-sonnet-20241022).
        Also converts dot notation (claude-3.5-sonnet) to hyphen notation.
        
        Args:
            model: Model name (may have hyphens or dots)
        
        Returns:
            Normalized model name for the Anthropic API
        """
        if not model.startswith("claude"):
            return model
        
        # Convert dot notation to hyphen: claude-3.5-sonnet -> claude-3-5-sonnet
        model = model.replace(".", "-")
        
        # Map common short names to full API model IDs
        model_map = {
            "claude-3-5-sonnet": "claude-3-5-sonnet-20241022",
            "claude-3-5-haiku": "claude-3-5-haiku-20241022",
            "claude-3-opus": "claude-3-opus-20240229",
            "claude-3-sonnet": "claude-3-sonnet-20240229",
            "claude-3-haiku": "claude-3-haiku-20240307",
        }
        
        # If the model matches a short name, expand it
        if model in model_map:
            return model_map[model]
        
        return model
    
    def execute_agent(
        self,
        tools: list[Any],
        prompt: str,
        max_turns: int,
        timeout: int,
    ) -> Any:
        """
        Execute Claude agent with given tools and prompt.
        
        Args:
            tools: List of tool functions (from World layer)
            prompt: User prompt/task for the agent
            max_turns: Maximum number of tool call turns
            timeout: Timeout in seconds
        
        Returns:
            Agent execution result
        
        Raises:
            TimeoutError: If execution exceeds timeout
            Exception: Anthropic API errors
        """
        import anthropic
        
        # Create Anthropic client
        client = anthropic.Anthropic(api_key=self.api_key)
        
        # Store tools for execution
        self._tools = tools
        # Create map of tool names to functions
        self._world_tool_map = {tool.name: tool for tool in tools}
        
        # Format tools for Anthropic API
        anthropic_tools = self._format_tools_for_anthropic(tools)
        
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
        while turn_count < max_turns:
            # Make API call
            try:
                response = client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    messages=messages,
                    tools=anthropic_tools if anthropic_tools else None,
                    timeout=timeout,
                    # Match OpenAI provider's temperature for fair comparison
                    temperature=0.3,
                )
            except anthropic.APITimeoutError:
                raise TimeoutError(f"Agent execution exceeded {timeout}s timeout")
            
            # Process response
            assistant_message = {"role": "assistant", "content": response.content}
            messages.append(assistant_message)
            
            # Check for tool use
            tool_uses = []
            text_parts = []
            
            for content_block in response.content:
                if content_block.type == "text":
                    text_parts.append(content_block.text)
                elif content_block.type == "tool_use":
                    tool_uses.append(content_block)
            
            # Execute tools if any
            if tool_uses:
                tool_results = []
                for tool_use in tool_uses:
                    tool_id = tool_use.id
                    tool_name = tool_use.name
                    tool_input = tool_use.input
                    
                    # Execute tool via World layer
                    if tool_name in self._world_tool_map:
                        tool_func = self._world_tool_map[tool_name]
                        try:
                            tool_result = tool_func(**tool_input)
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": tool_id,
                                "content": json.dumps(tool_result)
                            })
                        except Exception as e:
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": tool_id,
                                "content": f"Error: {str(e)}",
                                "is_error": True
                            })
                    else:
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_id,
                            "content": f"Unknown tool: {tool_name}",
                            "is_error": True
                        })
                
                # Add tool results to conversation
                if tool_results:
                    messages.append({"role": "user", "content": tool_results})
                    turn_count += 1
                    continue
            
            # If no tool use, check stop reason
            if response.stop_reason == "end_turn":
                # Model finished, collect final text
                if text_parts:
                    result_text = "".join(text_parts)
                break
            elif response.stop_reason == "tool_use":
                # This shouldn't happen if we processed tool_uses above
                turn_count += 1
                continue
            else:
                # Unknown stop reason, finish
                if text_parts:
                    result_text = "".join(text_parts)
                break
            
            turn_count += 1
        
        return {"result": result_text}
    
    def _format_tools_for_anthropic(self, tools: list[Any]) -> list[dict]:
        """
        Convert World layer tools to Anthropic tool format.
        
        Args:
            tools: List of tool functions
        
        Returns:
            List of tool definitions in Anthropic format
        """
        import inspect
        
        anthropic_tools = []
        for tool in tools:
            # Extract tool name
            tool_name = getattr(tool, "name", None)
            if not tool_name:
                if hasattr(tool, "__name__"):
                    tool_name = tool.__name__
                else:
                    continue
            
            # Get the underlying function for inspection
            func = tool
            if hasattr(tool, "_func"):
                func = tool._func
            
            # Extract description from docstring
            description = ""
            if hasattr(func, "__doc__") and func.__doc__:
                description = func.__doc__.strip().split("\n")[0]
            
            # Build input schema from function signature
            input_schema = {"type": "object", "properties": {}, "required": []}
            
            try:
                sig = inspect.signature(func)
                for param_name, param in sig.parameters.items():
                    if param_name == "self":
                        continue
                    
                    param_type = "string"  # Default type
                    if param.annotation != inspect.Parameter.empty:
                        if param.annotation is int:
                            param_type = "integer"
                        elif param.annotation is float:
                            param_type = "number"
                        elif param.annotation is bool:
                            param_type = "boolean"
                        elif param.annotation is list:
                            param_type = "array"
                        elif param.annotation is dict:
                            param_type = "object"
                    
                    input_schema["properties"][param_name] = {
                        "type": param_type,
                        "description": ""
                    }
                    
                    if param.default == inspect.Parameter.empty:
                        input_schema["required"].append(param_name)
            except Exception:
                pass
            
            tool_def = {
                "name": tool_name,
                "description": description or f"Tool: {tool_name}",
                "input_schema": input_schema
            }
            anthropic_tools.append(tool_def)
        
        return anthropic_tools
