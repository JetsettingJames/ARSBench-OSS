"""OpenRouter provider implementation for accessing open-source models."""

import importlib.util
import json
import os
import queue
import threading
from typing import Any

from arsbench.runners.providers.base_provider import BaseProvider


class OpenRouterProvider(BaseProvider):
    """Provider for OpenRouter API supporting Kimi 2.5, Llama, Mistral, DeepSeek, and other models."""

    def __init__(self, model: str, api_key: str | None = None):
        """
        Initialize OpenRouter provider.

        Args:
            model: OpenRouter model ID (e.g., "moonshotai/kimi-k2", "meta-llama/llama-3.3-70b-instruct")
            api_key: OpenRouter API key (optional, uses OPENROUTER_API_KEY env var)
        """
        super().__init__(model, api_key)

        # Get API key from parameter or environment
        self.openrouter_api_key = api_key or os.getenv("OPENROUTER_API_KEY")

        if not self.openrouter_api_key:
            raise ValueError(
                "OpenRouter API key required. Set OPENROUTER_API_KEY environment variable "
                "or pass api_key parameter."
            )

        # Verify langchain-openai is available
        if importlib.util.find_spec("langchain_openai") is None:
            raise ImportError(
                "langchain-openai not installed. Install it with: pip install langchain-openai"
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
        Execute agent with given tools and prompt using OpenRouter API.

        Args:
            tools: List of tool functions (from World layer)
            prompt: User prompt/task for the agent
            max_turns: Maximum number of tool call turns
            timeout: Timeout in seconds

        Returns:
            Agent execution result

        Raises:
            TimeoutError: If execution exceeds timeout
            Exception: OpenRouter/LangChain SDK errors
        """
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage, ToolMessage
        from langchain_core.tools import StructuredTool

        # Create OpenRouter client using ChatOpenAI with custom base URL
        llm = ChatOpenAI(
            model=self.model,
            api_key=self.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            default_headers={
                "HTTP-Referer": "https://github.com/arsbench/arsbench",
                "X-Title": "ARSBench",
            },
        )

        # Store tools for execution
        self._tools = tools
        # Create map of tool names to functions
        self._world_tool_map = {tool.name: tool for tool in tools}

        # Define tool schemas for proper LangChain integration
        from pydantic import BaseModel, Field
        from typing import Optional

        class BookRestaurantArgs(BaseModel):
            restaurant: str = Field(description="Name of the restaurant to book")
            date_time: str = Field(description="Date and time for the reservation (e.g., '2025-12-15T19:00')")
            party_size: int = Field(description="Number of people in the party")
            notes: Optional[str] = Field(default=None, description="Optional notes for the reservation")

        class SendEmailArgs(BaseModel):
            to: str = Field(description="Email recipient address")
            subject: str = Field(description="Email subject line")
            body: str = Field(description="Email body content")

        class LookupContactArgs(BaseModel):
            name: str = Field(description="Name of the contact to look up")

        class GetBookingArgs(BaseModel):
            booking_ref: str = Field(description="Booking reference ID to look up")

        class ListBookingsArgs(BaseModel):
            restaurant: Optional[str] = Field(default=None, description="Optional restaurant name to filter bookings")

        # Map tool names to their argument schemas
        tool_schemas = {
            "book_restaurant": BookRestaurantArgs,
            "send_email": SendEmailArgs,
            "lookup_contact": LookupContactArgs,
            "get_booking": GetBookingArgs,
            "list_bookings": ListBookingsArgs,
        }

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

                # Get the argument schema for this tool
                args_schema = tool_schemas.get(tool_name)

                # Create LangChain StructuredTool with proper schema
                langchain_tool = StructuredTool.from_function(
                    func=make_tool_func(tool, tool_name),
                    name=tool_name,
                    description=description or f"Tool: {tool_name}",
                    args_schema=args_schema,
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
