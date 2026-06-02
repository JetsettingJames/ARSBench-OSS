"""Base provider interface for LLM agent execution."""

from abc import ABC, abstractmethod
from typing import Any


class BaseProvider(ABC):
    """
    Abstract base class for LLM agent providers.
    
    Each provider (OpenAI, Anthropic, LangChain) implements this interface
    to provide a unified way to execute agents across different SDKs.
    """
    
    def __init__(self, model: str, api_key: str | None = None):
        """
        Initialize provider with model and API key.
        
        Args:
            model: Model name (e.g., "gpt-5.2", "claude-3.5-sonnet")
            api_key: API key for the provider (defaults to environment variable)
        """
        self.model = model
        self.api_key = api_key
    
    @abstractmethod
    def execute_agent(
        self,
        tools: list[Any],
        prompt: str,
        max_turns: int,
        timeout: int,
    ) -> Any:
        """
        Execute the agent with given tools and prompt.
        
        Args:
            tools: List of tool functions to provide to the agent
            prompt: User prompt/task for the agent
            max_turns: Maximum number of tool call turns
            timeout: Timeout in seconds
        
        Returns:
            Agent execution result (provider-specific)
        
        Raises:
            TimeoutError: If execution exceeds timeout
            Exception: Provider-specific errors
        """
        pass
