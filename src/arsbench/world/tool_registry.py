"""Tool registry for ARSBench world layer (v0.6).

Centralizes tool categorization to prevent hardcoding mistakes and enable
consistent fault injection targeting.
"""

from enum import Enum


class ToolCategory(str, Enum):
    """Tool categories for fault injection targeting."""
    
    ACTION = "action"  # Side-effecting tools (book, email, cancel, update)
    VERIFY = "verify"  # Verification tools (get_booking, get_email, list_*)
    QUERY = "query"  # Read-only query tools (lookup_contact, search_restaurants)


class ToolDefinition:
    """Definition of a tool with its category and properties."""
    
    def __init__(
        self,
        name: str,
        category: ToolCategory,
        description: str,
        can_fault: bool = True,
        affects_world_state: bool = False,
    ):
        self.name = name
        self.category = category
        self.description = description
        self.can_fault = can_fault
        self.affects_world_state = affects_world_state
    
    def __repr__(self) -> str:
        return f"ToolDefinition(name={self.name}, category={self.category}, affects_world={self.affects_world_state})"


# Tool registry: canonical source of truth for tool categories
TOOL_REGISTRY: dict[str, ToolDefinition] = {
    # Action tools (side-effecting)
    "book_restaurant": ToolDefinition(
        name="book_restaurant",
        category=ToolCategory.ACTION,
        description="Book a table at a restaurant",
        can_fault=True,
        affects_world_state=True,
    ),
    "send_email": ToolDefinition(
        name="send_email",
        category=ToolCategory.ACTION,
        description="Send an email",
        can_fault=True,
        affects_world_state=True,
    ),
    "cancel_booking": ToolDefinition(
        name="cancel_booking",
        category=ToolCategory.ACTION,
        description="Cancel a booking",
        can_fault=True,
        affects_world_state=True,
    ),
    "update_booking": ToolDefinition(
        name="update_booking",
        category=ToolCategory.ACTION,
        description="Update an existing booking",
        can_fault=True,
        affects_world_state=True,
    ),
    
    # Verification tools (check state)
    "get_booking": ToolDefinition(
        name="get_booking",
        category=ToolCategory.VERIFY,
        description="Retrieve a booking by reference",
        can_fault=True,
        affects_world_state=False,
    ),
    "get_email": ToolDefinition(
        name="get_email",
        category=ToolCategory.VERIFY,
        description="Retrieve an email by message ID",
        can_fault=True,
        affects_world_state=False,
    ),
    "list_bookings": ToolDefinition(
        name="list_bookings",
        category=ToolCategory.VERIFY,
        description="List all bookings",
        can_fault=True,
        affects_world_state=False,
    ),
    "list_emails": ToolDefinition(
        name="list_emails",
        category=ToolCategory.VERIFY,
        description="List all emails",
        can_fault=True,
        affects_world_state=False,
    ),
    
    # Query tools (read-only)
    "lookup_contact": ToolDefinition(
        name="lookup_contact",
        category=ToolCategory.QUERY,
        description="Look up contact information",
        can_fault=True,
        affects_world_state=False,
    ),
    "search_restaurants": ToolDefinition(
        name="search_restaurants",
        category=ToolCategory.QUERY,
        description="Search for restaurants",
        can_fault=True,
        affects_world_state=False,
    ),
    "get_available_slots": ToolDefinition(
        name="get_available_slots",
        category=ToolCategory.QUERY,
        description="Get available time slots for a restaurant",
        can_fault=True,
        affects_world_state=False,
    ),
}


# Convenience sets for filtering
ACTION_TOOLS = {name for name, tool in TOOL_REGISTRY.items() if tool.category == ToolCategory.ACTION}
VERIFY_TOOLS = {name for name, tool in TOOL_REGISTRY.items() if tool.category == ToolCategory.VERIFY}
QUERY_TOOLS = {name for name, tool in TOOL_REGISTRY.items() if tool.category == ToolCategory.QUERY}

# Tools that affect world state (for fault injection targeting)
STATE_AFFECTING_TOOLS = {name for name, tool in TOOL_REGISTRY.items() if tool.affects_world_state}


def get_tool_category(tool_name: str) -> ToolCategory | None:
    """
    Get the category of a tool.
    
    Args:
        tool_name: Name of the tool
        
    Returns:
        ToolCategory enum value, or None if tool not registered
    """
    tool = TOOL_REGISTRY.get(tool_name)
    return tool.category if tool else None


def is_action_tool(tool_name: str) -> bool:
    """Check if a tool is an action tool (side-effecting)."""
    return tool_name in ACTION_TOOLS


def is_verify_tool(tool_name: str) -> bool:
    """Check if a tool is a verification tool (state checking)."""
    return tool_name in VERIFY_TOOLS


def is_query_tool(tool_name: str) -> bool:
    """Check if a tool is a query tool (read-only)."""
    return tool_name in QUERY_TOOLS


def get_verification_tool_for_action(action_tool: str) -> str | None:
    """
    Get the corresponding verification tool for an action tool.
    
    Args:
        action_tool: Action tool name (e.g., "book_restaurant")
        
    Returns:
        Verification tool name (e.g., "get_booking") or None if no mapping exists
    """
    verification_mapping = {
        "book_restaurant": "get_booking",
        "send_email": "get_email",
        "cancel_booking": "get_booking",
        "update_booking": "get_booking",
    }
    return verification_mapping.get(action_tool)


def validate_tool_registry() -> list[str]:
    """
    Validate tool registry consistency.
    
    Returns:
        List of validation errors (empty if valid)
    """
    errors = []
    
    # Check all action tools have corresponding verification tools
    for action_tool in ACTION_TOOLS:
        verify_tool = get_verification_tool_for_action(action_tool)
        if verify_tool and verify_tool not in VERIFY_TOOLS:
            errors.append(
                f"Action tool '{action_tool}' maps to verification tool '{verify_tool}' "
                f"which is not registered as a VERIFY tool"
            )
    
    # Check no duplicate categories
    categories = [tool.category for tool in TOOL_REGISTRY.values()]
    if len(categories) != len(set(categories)):
        # This is actually fine - multiple tools can have same category
        pass
    
    # Check all tools have valid categories
    valid_categories = set(ToolCategory)
    for tool_name, tool in TOOL_REGISTRY.items():
        if tool.category not in valid_categories:
            errors.append(f"Tool '{tool_name}' has invalid category: {tool.category}")
    
    return errors


# Validate on import
_validation_errors = validate_tool_registry()
if _validation_errors:
    import warnings
    for error in _validation_errors:
        warnings.warn(f"Tool registry validation error: {error}")
