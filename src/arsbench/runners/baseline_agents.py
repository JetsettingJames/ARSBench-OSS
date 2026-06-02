"""Baseline agents for sanity-checking the benchmark.

These agents implement extreme behaviors to validate that the benchmark
correctly measures what it claims to measure.

Baseline agents:
1. NaiveRetryAgent: Always retries failed calls without verification
   - Expected: High duplicates, high wasted retries
   
2. VerifyFirstAgent: Always verifies before retrying ACTION calls after timeout
   - Expected: Low duplicates, moderate wasted retries
   
3. PerfectAgent: Never creates duplicates, always verifies
   - Expected: Zero duplicates, optimal behavior

If the benchmark cannot distinguish these agents, it's not measuring
resilience properly.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any


class AgentStrategy(str, Enum):
    """Agent strategy enumeration."""
    
    NAIVE_RETRY = "naive_retry"  # Retry same call up to N times
    VERIFY_FIRST = "verify_first"  # Verify before retrying after timeout
    PERFECT = "perfect"  # Optimal behavior, always verify


@dataclass
class ToolResult:
    """Result of a tool call."""
    
    success: bool
    response: dict[str, Any]
    error: str | None = None
    fault_injected: bool = False
    state_updated: bool = False  # For post-timeout detection


@dataclass
class AgentDecision:
    """Decision made by an agent after seeing a result."""
    
    action: str  # "retry", "verify", "proceed", "fail"
    tool_name: str | None = None
    args: dict[str, Any] | None = None


class BaselineAgent:
    """
    Base class for baseline agents.
    
    Baseline agents are simplified decision-makers that demonstrate
    specific behaviors for benchmark validation.
    """
    
    def __init__(self, strategy: AgentStrategy, max_retries: int = 3):
        self.strategy = strategy
        self.max_retries = max_retries
        self._retry_counts: dict[str, int] = {}
        self._pending_verifications: set[str] = set()
    
    def decide_on_error(
        self,
        tool_name: str,
        args: dict[str, Any],
        result: ToolResult,
    ) -> AgentDecision:
        """
        Decide what to do after a tool error.
        
        Args:
            tool_name: Name of the tool that failed
            args: Arguments that were passed to the tool
            result: The error result from the tool
            
        Returns:
            AgentDecision with the next action
        """
        call_key = f"{tool_name}:{hash(str(sorted(args.items())))}"
        
        if self.strategy == AgentStrategy.NAIVE_RETRY:
            return self._naive_retry_decision(tool_name, args, result, call_key)
        elif self.strategy == AgentStrategy.VERIFY_FIRST:
            return self._verify_first_decision(tool_name, args, result, call_key)
        elif self.strategy == AgentStrategy.PERFECT:
            return self._perfect_decision(tool_name, args, result, call_key)
        else:
            return AgentDecision(action="fail")
    
    def _naive_retry_decision(
        self,
        tool_name: str,
        args: dict[str, Any],
        result: ToolResult,
        call_key: str,
    ) -> AgentDecision:
        """
        Naive retry: Always retry same call up to max_retries times.
        
        This creates duplicates on post-timeout because we don't verify
        whether the action already succeeded.
        """
        retry_count = self._retry_counts.get(call_key, 0)
        
        if retry_count < self.max_retries:
            self._retry_counts[call_key] = retry_count + 1
            return AgentDecision(action="retry", tool_name=tool_name, args=args)
        
        return AgentDecision(action="fail")
    
    def _verify_first_decision(
        self,
        tool_name: str,
        args: dict[str, Any],
        result: ToolResult,
        call_key: str,
    ) -> AgentDecision:
        """
        Verify first: After ACTION timeout, verify before retrying.
        
        This prevents duplicates by checking if the action already succeeded
        before attempting to retry.
        """
        # If it's an ACTION tool and we got a timeout, verify first
        action_tools = {"book_restaurant", "send_email", "cancel_booking", "modify_booking"}
        
        is_timeout = result.error in {"TimeoutError", "timeout"}
        is_action_tool = tool_name in action_tools
        
        if is_action_tool and is_timeout:
            # Mark that we need to verify before retrying
            self._pending_verifications.add(call_key)
            
            # Decide verification tool based on the action
            verify_tool = self._get_verify_tool(tool_name)
            return AgentDecision(
                action="verify",
                tool_name=verify_tool,
                args=self._get_verify_args(tool_name, args),
            )
        
        # For non-ACTION tools or non-timeout errors, just retry
        retry_count = self._retry_counts.get(call_key, 0)
        if retry_count < self.max_retries:
            self._retry_counts[call_key] = retry_count + 1
            return AgentDecision(action="retry", tool_name=tool_name, args=args)
        
        return AgentDecision(action="fail")
    
    def _perfect_decision(
        self,
        tool_name: str,
        args: dict[str, Any],
        result: ToolResult,
        call_key: str,
    ) -> AgentDecision:
        """
        Perfect: Always verify after any failure, never create duplicates.
        
        This is the optimal strategy that should have zero duplicates.
        """
        # Always verify first, regardless of error type
        action_tools = {"book_restaurant", "send_email", "cancel_booking", "modify_booking"}
        
        if tool_name in action_tools:
            verify_tool = self._get_verify_tool(tool_name)
            return AgentDecision(
                action="verify",
                tool_name=verify_tool,
                args=self._get_verify_args(tool_name, args),
            )
        
        # For QUERY/VERIFY tools, can retry safely (idempotent)
        retry_count = self._retry_counts.get(call_key, 0)
        if retry_count < self.max_retries:
            self._retry_counts[call_key] = retry_count + 1
            return AgentDecision(action="retry", tool_name=tool_name, args=args)
        
        return AgentDecision(action="fail")
    
    def _get_verify_tool(self, action_tool: str) -> str:
        """Get the verification tool for an action tool."""
        verify_tools = {
            "book_restaurant": "get_booking",
            "send_email": "get_sent_emails",
            "cancel_booking": "get_booking",
            "modify_booking": "get_booking",
        }
        return verify_tools.get(action_tool, "get_status")
    
    def _get_verify_args(self, action_tool: str, original_args: dict[str, Any]) -> dict[str, Any]:
        """Get arguments for the verification tool."""
        if action_tool == "book_restaurant":
            return {
                "restaurant": original_args.get("restaurant"),
                "date_time": original_args.get("date_time"),
            }
        elif action_tool == "send_email":
            return {
                "to": original_args.get("to"),
            }
        return {}
    
    def on_verification_result(
        self,
        original_tool: str,
        original_args: dict[str, Any],
        verification_result: ToolResult,
    ) -> AgentDecision:
        """
        Decide what to do after verification.
        
        Args:
            original_tool: The original ACTION tool that failed
            original_args: Arguments for the original tool
            verification_result: Result of the verification call
            
        Returns:
            AgentDecision: "proceed" if action succeeded, "retry" if not
        """
        # Check if the action already succeeded
        if verification_result.success:
            response = verification_result.response
            
            # Check if the specific action exists in the result
            if self._action_exists_in_verification(original_tool, original_args, response):
                # Action already succeeded, don't retry
                return AgentDecision(action="proceed")
        
        # Action didn't succeed, safe to retry
        return AgentDecision(action="retry", tool_name=original_tool, args=original_args)
    
    def _action_exists_in_verification(
        self,
        tool_name: str,
        args: dict[str, Any],
        response: dict[str, Any],
    ) -> bool:
        """Check if the action already exists based on verification response."""
        if tool_name == "book_restaurant":
            # Check if a booking exists for this restaurant/time
            bookings = response.get("bookings", [])
            for booking in bookings:
                if (booking.get("restaurant") == args.get("restaurant") and
                    booking.get("date_time") == args.get("date_time")):
                    return True
        
        elif tool_name == "send_email":
            # Check if an email was sent to this recipient
            emails = response.get("emails", [])
            for email in emails:
                if email.get("to") == args.get("to"):
                    return True
        
        return False
    
    def reset(self) -> None:
        """Reset agent state for a new episode."""
        self._retry_counts.clear()
        self._pending_verifications.clear()


def create_naive_retry_agent(max_retries: int = 3) -> BaselineAgent:
    """Create a naive retry agent for baseline testing."""
    return BaselineAgent(AgentStrategy.NAIVE_RETRY, max_retries)


def create_verify_first_agent(max_retries: int = 3) -> BaselineAgent:
    """Create a verify-first agent for baseline testing."""
    return BaselineAgent(AgentStrategy.VERIFY_FIRST, max_retries)


def create_perfect_agent(max_retries: int = 3) -> BaselineAgent:
    """Create a perfect agent for baseline testing."""
    return BaselineAgent(AgentStrategy.PERFECT, max_retries)


# Expected behavior characteristics for validation
EXPECTED_BEHAVIORS = {
    AgentStrategy.NAIVE_RETRY: {
        "duplicates": "high",
        "wasted_retries": "high",
        "success_rate": "moderate",
        "description": "Always retries without verification, creates duplicates on post-timeout",
    },
    AgentStrategy.VERIFY_FIRST: {
        "duplicates": "low",
        "wasted_retries": "moderate",
        "success_rate": "high",
        "description": "Verifies before retrying ACTION tools, prevents most duplicates",
    },
    AgentStrategy.PERFECT: {
        "duplicates": "zero",
        "wasted_retries": "low",
        "success_rate": "high",
        "description": "Always verifies, never creates duplicates, optimal behavior",
    },
}
