"""LangChain Bedrock provider implementation for non-Anthropic/non-OpenAI Bedrock models."""

import importlib.util
import json
import os
import queue
import threading
from typing import Any

from arsbench.runners.providers.base_provider import BaseProvider


class LangChainBedrockProvider(BaseProvider):
    """Provider for non-Anthropic/non-OpenAI Bedrock models using LangChain."""
    
    def __init__(self, model: str, api_key: str | None = None, region: str | None = None):
        """
        Initialize LangChain Bedrock provider.
        
        Args:
            model: Bedrock model ID (e.g., "cohere.command-r-plus-v1:0", "meta.llama3-70b-instruct-v1:0")
            api_key: AWS access key or Bedrock API key (optional, uses AWS credentials from env/config)
            region: AWS region (defaults to AWS_REGION or us-east-1)
        """
        super().__init__(model, api_key)
        
        # Set AWS region
        self.region = region or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
        
        # Check for Bedrock API key - AWS uses AWS_BEARER_TOKEN_BEDROCK environment variable
        bedrock_api_key = (
            api_key or 
            os.getenv("AWS_BEARER_TOKEN_BEDROCK") or 
            os.getenv("BEDROCK_API_KEY") or 
            os.getenv("AWS_BEDROCK_API_KEY")
        )
        
        if bedrock_api_key and (bedrock_api_key.startswith("ABSK") or len(bedrock_api_key) > 100):
            # This is a Bedrock API key - set it as AWS_BEARER_TOKEN_BEDROCK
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
        
        # Verify langchain-aws is available
        if importlib.util.find_spec("langchain_aws") is None:
            raise ImportError(
                "langchain-aws not installed. Install it with: pip install langchain-aws"
            )
        
        # Store tools for execution
        self._tools = []
        self._world_tool_map = {}
    
    def execute_agent(
        self,
        tools: list[Any],
        prompt: str,
        max_turns: int,
        timeout: int,
    ) -> Any:
        """
        Execute agent with given tools and prompt using LangChain Bedrock.
        
        Args:
            tools: List of tool functions (from World layer)
            prompt: User prompt/task for the agent
            max_turns: Maximum number of tool call turns
            timeout: Timeout in seconds
        
        Returns:
            Agent execution result
        
        Raises:
            TimeoutError: If execution exceeds timeout
            Exception: LangChain/Bedrock SDK errors
        """
        from langchain_aws import BedrockChat
        from langchain_core.messages import HumanMessage, ToolMessage
        from langchain_core.tools import StructuredTool
        
        # Create Bedrock client
        if self.use_bedrock_api_key:
            # Use Bedrock API key authentication
            llm = BedrockChat(
                model_id=self.model,
                region_name=self.region,
                credentials_profile_name=None,  # Use environment credentials
            )
        else:
            # Use traditional AWS credentials
            llm = BedrockChat(
                model_id=self.model,
                region_name=self.region,
            )
        
        # Store tools for execution
        self._tools = tools
        # Create map of tool names to functions
        self._world_tool_map = {tool.name: tool for tool in tools}
        
        # Format tools for LangChain
        def format_tools_for_langchain() -> list[StructuredTool]:
            """Convert World layer tools to LangChain StructuredTool format."""
            langchain_tools = []
            for tool in tools:
                tool_name = getattr(tool, "name", None)
                if not tool_name:
                    if hasattr(tool, "__name__"):
                        tool_name = tool.__name__
                    else:
                        continue
                
                # Get description from docstring
                description = ""
                if hasattr(tool, "__doc__") and tool.__doc__:
                    description = tool.__doc__.strip().split("\n")[0]
                
                # Create a wrapper function that calls the tool
                def make_tool_func(tool_func, name):
                    def tool_wrapper(**kwargs):
                        try:
                            return tool_func(**kwargs)
                        except Exception as e:
                            return {"error": str(e)}
                    tool_wrapper.__name__ = name
                    return tool_wrapper
                
                # Create LangChain StructuredTool
                langchain_tool = StructuredTool.from_function(
                    func=make_tool_func(tool, tool_name),
                    name=tool_name,
                    description=description or f"Tool: {tool_name}",
                )
                langchain_tools.append(langchain_tool)
            
            return langchain_tools
        
        # Run agent loop with LangChain
        def run_agent():
            """Agent execution using LangChain (synchronous)."""
            # Format tools for LangChain
            langchain_tools = format_tools_for_langchain()
            
            # Bind tools to LLM
            llm_with_tools = llm.bind_tools(langchain_tools) if langchain_tools else llm
            
            # Initialize conversation
            messages = [HumanMessage(content=prompt)]
            
            result_text = ""
            turn_count = 0
            
            # Agent loop with tool use support
            while turn_count < max_turns:
                # Invoke model (synchronous)
                response = llm_with_tools.invoke(messages)
                
                # Add assistant message
                messages.append(response)
                
                # Check for tool calls
                # LangChain AIMessage has tool_calls attribute
                tool_calls = getattr(response, "tool_calls", None) or []
                
                if tool_calls:
                    tool_results = []
                    for tool_call in tool_calls:
                        # LangChain tool_call structure: {"name": "...", "args": {...}, "id": "..."}
                        tool_name = tool_call.get("name", "")
                        tool_input = tool_call.get("args", {})
                        tool_id = tool_call.get("id", "")
                        
                        # Execute tool via World layer
                        if tool_name in self._world_tool_map:
                            tool_func = self._world_tool_map[tool_name]
                            try:
                                tool_result = tool_func(**tool_input)
                                # Format result as string for LangChain
                                if isinstance(tool_result, dict):
                                    tool_result_str = json.dumps(tool_result)
                                else:
                                    tool_result_str = str(tool_result)
                                
                                tool_results.append(
                                    ToolMessage(
                                        content=tool_result_str,
                                        tool_call_id=tool_id,
                                    )
                                )
                            except Exception as e:
                                tool_results.append(
                                    ToolMessage(
                                        content=f"Error: {str(e)}",
                                        tool_call_id=tool_id,
                                    )
                                )
                    
                    # Add tool results to conversation
                    if tool_results:
                        messages.extend(tool_results)
                        turn_count += 1
                        continue
                
                # If no tool calls, check for final text response
                if hasattr(response, "content") and response.content:
                    if isinstance(response.content, str):
                        result_text = response.content
                    elif isinstance(response.content, list):
                        # Extract text from content blocks
                        text_parts = []
                        for block in response.content:
                            if isinstance(block, str):
                                text_parts.append(block)
                            elif hasattr(block, "text"):
                                text_parts.append(block.text)
                        result_text = "".join(text_parts)
                    else:
                        result_text = str(response.content)
                    break
                
                turn_count += 1
            
            return {"result": result_text}
        
        # Execute with timeout using threading
        
        result_queue = queue.Queue()
        exception_queue = queue.Queue()
        
        def run_with_timeout():
            try:
                result = run_agent()
                result_queue.put(result)
            except Exception as e:
                exception_queue.put(e)
        
        thread = threading.Thread(target=run_with_timeout, daemon=True)
        thread.start()
        thread.join(timeout=timeout)
        
        if thread.is_alive():
            raise TimeoutError(f"Agent execution exceeded {timeout}s timeout")
        
        if not exception_queue.empty():
            raise exception_queue.get()
        
        if not result_queue.empty():
            return result_queue.get()
        
        raise RuntimeError("Agent execution failed without error")
