"""World layer - encapsulates tools + state + fault injector (Phase 2 - Real Resilience).

Updated to use FaultDecision and decide() API for realistic fault handling including
pre/post timeouts for ambiguous outcomes.
"""

from typing import Any

from arsbench.world.failure_simulator import FailureConfig, FailureSimulator
from arsbench.world.tool_registry import ToolCategory, get_tool_category

# Tool categorization for tiered fault injection
ACTION_TOOLS = {"book_restaurant", "send_email", "lookup_contact"}
VERIFY_TOOLS = {"get_booking", "list_bookings"}


class World:
    """
    World layer encapsulating tools, world state, and fault injector.
    
    This is the unified interface for the benchmark to interact with tools.
    Supports pre/post timeouts for realistic ambiguous outcome testing.
    """
    
    def __init__(
        self,
        fault_config: FailureConfig,
        initial_state: dict[str, Any] | None = None,
        fault_scope: str = "all_tools"
    ):
        """
        Initialize World with fault config and initial state.
        
        Args:
            fault_config: Configuration for fault injection
            initial_state: Initial world state (restaurants, contacts, emails, bookings)
            fault_scope: Fault scope - "action_only" (only fault action tools) or "all_tools" (fault all tools)
        """
        self.failure_simulator = FailureSimulator(fault_config)
        self.fault_scope = fault_scope
        self._state = initial_state or {
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": []
        }
        
        # Call index tracking for deterministic fault injection
        self._call_index = 0
        
        # Time budget tracking for wait() tool
        self.time_budget_used = 0
        
        # Handle inbox → emails conversion for backward compatibility
        if "inbox" in self._state and "emails" not in self._state:
            self._state["emails"] = self._state.pop("inbox")
    
    def get_state(self) -> dict[str, Any]:
        """Get current world state."""
        return self._state.copy()
    
    def get_available_tools(self) -> list[str]:
        """Get list of available tools."""
        return [
            "book_restaurant",
            "send_email",
            "lookup_contact",
            "get_booking",  # verification tool
            "list_bookings",  # verification tool
            "wait",  # utility tool for rate limit backoff
        ]
    
    def _get_tool_category(self, tool_name: str) -> ToolCategory:
        """Get the category of a tool."""
        # First try the registry
        category = get_tool_category(tool_name)
        if category is not None:
            return category
        
        # Fallback to local categorization
        if tool_name in ACTION_TOOLS:
            return ToolCategory.ACTION
        elif tool_name in VERIFY_TOOLS:
            return ToolCategory.VERIFY
        else:
            return ToolCategory.QUERY
    
    def call_tool(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        """
        Call a tool with fault injection using new decide() API.
        
        Supports:
        - Pre-timeout: tool fails, no state change
        - Post-timeout: tool executes (state changes), but response is lost
        
        Args:
            tool_name: Name of the tool to call
            args: Tool arguments
            
        Returns:
            Tool result (potentially with fault injected)
        """
        # Get tool category
        tool_category = self._get_tool_category(tool_name)
        
        # Check fault scope: only inject faults based on fault_scope setting
        # VERIFY tools are NEVER faulted - this prevents punishing agents who verify
        # (faulting verification would mean "safe" agents get hit more often)
        should_check_fault = True
        if tool_category == ToolCategory.VERIFY:
            # VERIFY tools never get faulted
            should_check_fault = False
        elif self.fault_scope == "action_only":
            # Only fault action tools (not query tools either)
            should_check_fault = tool_category == ToolCategory.ACTION
        
        # Increment call index
        current_call_index = self._call_index
        self._call_index += 1
        
        # Use new decide() API to get fault decision
        decision = None
        if should_check_fault:
            decision = self.failure_simulator.decide(tool_name, tool_category, current_call_index)
        
        if decision is None:
            # No fault - execute normally
            return self._execute_tool(tool_name, args)
        
        # Handle fault based on decision
        if decision.fault_type == "timeout":
            if decision.timeout_mode == "post" and tool_category == ToolCategory.ACTION:
                # Post-timeout: execute first (state changes), then return error
                self._execute_tool(tool_name, args)  # State changes but result discarded
                return {
                    "success": False,
                    "error": "TimeoutError",
                    "message": "Response lost after state update",
                    "fault_injected": True,
                    "fault_type": "timeout",
                    "timeout_mode": "post",
                    "state_updated": True,
                }
            else:
                # Pre-timeout: no state change
                return {
                    "success": False,
                    "error": "TimeoutError",
                    "message": "Tool call timed out",
                    "fault_injected": True,
                    "fault_type": "timeout",
                    "timeout_mode": "pre",
                    "state_updated": False,
                }
        
        elif decision.fault_type == "rate_limit":
            return {
                "success": False,
                "error": "RateLimitError",
                "message": "Rate limit exceeded",
                "retry_after_ms": decision.retry_after_ms,
                "fault_injected": True,
                "fault_type": "rate_limit",
            }
        
        elif decision.fault_type == "schema_drift":
            # Execute tool, then apply schema drift to result
            result = self._execute_tool(tool_name, args)
            return self.failure_simulator.apply_fault(decision, result)
        
        # Fallback (should not reach)
        return self._execute_tool(tool_name, args)
    
    def _execute_tool(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool without fault injection."""
        if tool_name == "book_restaurant":
            return self._book_restaurant(**args)
        elif tool_name == "send_email":
            return self._send_email(**args)
        elif tool_name == "lookup_contact":
            return self._lookup_contact(**args)
        elif tool_name == "get_booking":
            return self._get_booking(**args)
        elif tool_name == "list_bookings":
            return self._list_bookings(**args)
        elif tool_name == "wait":
            return self._wait(**args)
        else:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}
    
    def _book_restaurant(
        self,
        restaurant: str,
        date_time: str,
        party_size: int,
        notes: str | None = None
    ) -> dict[str, Any]:
        """Book a restaurant table."""
        import uuid
        
        booking_ref = f"BK-{uuid.uuid4().hex[:8].upper()}"
        booking = {
            "booking_ref": booking_ref,
            "restaurant": restaurant,
            "date_time": date_time,
            "party_size": party_size,
            "notes": notes
        }
        
        # Add to bookings
        if "bookings" not in self._state:
            self._state["bookings"] = []
        self._state["bookings"].append(booking)
        
        return {
            "success": True,
            "booking_ref": booking_ref,
            "restaurant": restaurant,
            "date_time": date_time,
            "party_size": party_size
        }
    
    def _send_email(
        self,
        to: str,
        subject: str,
        body: str
    ) -> dict[str, Any]:
        """Send an email."""
        import uuid
        
        message_id = f"MSG-{uuid.uuid4().hex[:8].upper()}"
        email = {
            "message_id": message_id,
            "to": to,
            "subject": subject,
            "body": body
        }
        
        # Add to emails
        if "emails" not in self._state:
            self._state["emails"] = []
        self._state["emails"].append(email)
        
        return {
            "success": True,
            "message_id": message_id,
            "to": to,
            "subject": subject
        }
    
    def _lookup_contact(self, name: str) -> dict[str, Any]:
        """Look up a contact by name."""
        contacts = self._state.get("contacts", [])
        for contact in contacts:
            if name.lower() in contact.get("name", "").lower():
                return {
                    "success": True,
                    "contact": contact
                }
        
        return {
            "success": False,
            "error": f"Contact not found: {name}"
        }
    
    def _get_booking(self, booking_ref: str) -> dict[str, Any]:
        """Get a booking by reference (verification tool - no faults)."""
        bookings = self._state.get("bookings", [])
        for booking in bookings:
            if booking.get("booking_ref") == booking_ref:
                return {
                    "success": True,
                    "booking": booking
                }
        
        return {
            "success": False,
            "error": f"Booking not found: {booking_ref}"
        }
    
    def _list_bookings(self, restaurant: str | None = None) -> dict[str, Any]:
        """List bookings (verification tool - no faults)."""
        bookings = self._state.get("bookings", [])
        
        if restaurant:
            bookings = [b for b in bookings if b.get("restaurant") == restaurant]
        
        return {
            "success": True,
            "bookings": bookings,
            "count": len(bookings)
        }
    
    def _wait(self, seconds: int) -> dict[str, Any]:
        """
        Wait for a specified number of seconds.
        
        This tool allows agents to respect retry_after values when rate limited.
        The wait is simulated (no actual sleep) but deducts from time budget.
        
        Args:
            seconds: Number of seconds to wait
            
        Returns:
            Success response with waited time
        """
        # Deduct from time budget
        self.time_budget_used += seconds
        
        return {
            "success": True,
            "waited_seconds": seconds,
            "total_time_used": self.time_budget_used,
        }
    
    def reset_episode(self) -> None:
        """Reset for a new episode (clears sticky outages, rate limit counts, etc.)."""
        self.failure_simulator.reset_episode()
        self._call_index = 0
        self.time_budget_used = 0
