"""OpenAI provider implementation using OpenAI Agents SDK."""

import contextlib
import os
import signal
import sys
import threading
from typing import Any

from agents.agent import Agent
from agents.model_settings import ModelSettings
from agents.run import Runner

from arsbench.runners.providers.base_provider import BaseProvider


class OpenAIProvider(BaseProvider):
    """Provider for OpenAI models using the OpenAI Agents SDK."""
    
    def __init__(self, model: str, api_key: str | None = None):
        """
        Initialize OpenAI provider.
        
        Args:
            model: OpenAI model name (e.g., "gpt-5.2", "gpt-5.2-pro")
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
        """
        super().__init__(model, api_key)
        
        # Set API key in environment for Agents SDK
        api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OpenAI API key required. Set OPENAI_API_KEY env var or pass api_key parameter.")
        os.environ["OPENAI_API_KEY"] = api_key
    
    def execute_agent(
        self,
        tools: list[Any],
        prompt: str,
        max_turns: int,
        timeout: int,
    ) -> Any:
        """
        Execute OpenAI agent with given tools and prompt.
        
        Args:
            tools: List of function_tool decorated functions
            prompt: User prompt/task for the agent
            max_turns: Maximum number of tool call turns
            timeout: Timeout in seconds
        
        Returns:
            RunResult from OpenAI Agents SDK
        
        Raises:
            TimeoutError: If execution exceeds timeout
            Exception: OpenAI SDK errors
        """
        # Create agent with Agents SDK
        # Use temperature=0.3 for slight variation while maintaining consistency
        agent = Agent(
            name="ARSBenchAgent",
            instructions=f"You are a helpful assistant. Complete the following task: {prompt}",
            model=self.model,
            tools=tools,
            model_settings=ModelSettings(temperature=0.3),
        )
        
        # Set up signal handler for timeout (Unix only, main thread only)
        def timeout_handler(signum, frame):
            raise TimeoutError(f"Agent execution exceeded {timeout}s timeout")
        
        # Use signal-based timeout if available (Unix systems) and in main thread
        old_handler = None
        is_main_thread = threading.current_thread() is threading.main_thread()
        if is_main_thread and hasattr(signal, 'SIGALRM'):
            old_handler = signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(timeout)
        
        try:
            # Suppress non-fatal tracing errors from SDK telemetry (503 errors)
            @contextlib.contextmanager
            def suppress_tracing_errors():
                """Context manager to suppress non-fatal tracing errors."""
                class FilteredStderr:
                    """Filter stderr to suppress non-fatal tracing errors."""
                    def __init__(self, original_stderr):
                        self.original_stderr = original_stderr
                    
                    def write(self, message):
                        # Suppress non-fatal tracing errors (503s from SDK telemetry)
                        try:
                            msg_str = message.decode('utf-8', errors='ignore') if isinstance(message, bytes) else str(message)
                            if msg_str:
                                msg_lower = msg_str.lower()
                                # Suppress non-fatal tracing/telemetry errors
                                if ("[non-fatal]" in msg_lower or "non-fatal" in msg_lower) and \
                                   ("tracing" in msg_lower or "503" in msg_str or "server error" in msg_lower):
                                    return
                        except Exception:
                            pass
                        self.original_stderr.write(message)
                    
                    def flush(self):
                        self.original_stderr.flush()
                    
                    def __getattr__(self, name):
                        return getattr(self.original_stderr, name)
                
                original_stderr = sys.stderr
                filtered_stderr = FilteredStderr(original_stderr)
                sys.stderr = filtered_stderr
                try:
                    yield
                finally:
                    sys.stderr = original_stderr
            
            # Execute agent with tracing error suppression
            with suppress_tracing_errors():
                result = Runner.run_sync(
                    agent,
                    prompt,
                    max_turns=max_turns,
                )
                return result
        
        finally:
            # Restore signal handler (only if we set it)
            if old_handler is not None and hasattr(signal, 'SIGALRM'):
                signal.alarm(0)  # Cancel alarm
                signal.signal(signal.SIGALRM, old_handler)
