"""Tests for tool registry (v0.6)."""


from arsbench.world.tool_registry import (
    ACTION_TOOLS,
    QUERY_TOOLS,
    STATE_AFFECTING_TOOLS,
    TOOL_REGISTRY,
    VERIFY_TOOLS,
    ToolCategory,
    get_tool_category,
    get_verification_tool_for_action,
    is_action_tool,
    is_query_tool,
    is_verify_tool,
    validate_tool_registry,
)


def test_tool_registry_contains_expected_tools():
    """Tool registry contains all expected tools."""
    expected_action_tools = {"book_restaurant", "send_email", "cancel_booking", "update_booking"}
    expected_verify_tools = {"get_booking", "get_email", "list_bookings", "list_emails"}
    expected_query_tools = {"lookup_contact", "search_restaurants", "get_available_slots"}
    
    assert expected_action_tools.issubset(ACTION_TOOLS)
    assert expected_verify_tools.issubset(VERIFY_TOOLS)
    assert expected_query_tools.issubset(QUERY_TOOLS)


def test_action_tools_affect_world_state():
    """All action tools should affect world state."""
    for tool_name in ACTION_TOOLS:
        tool = TOOL_REGISTRY[tool_name]
        assert tool.affects_world_state, f"Action tool '{tool_name}' should affect world state"
        assert tool.category == ToolCategory.ACTION


def test_verify_tools_do_not_affect_world_state():
    """Verification tools should not affect world state."""
    for tool_name in VERIFY_TOOLS:
        tool = TOOL_REGISTRY[tool_name]
        assert not tool.affects_world_state, f"Verify tool '{tool_name}' should not affect world state"
        assert tool.category == ToolCategory.VERIFY


def test_query_tools_do_not_affect_world_state():
    """Query tools should not affect world state."""
    for tool_name in QUERY_TOOLS:
        tool = TOOL_REGISTRY[tool_name]
        assert not tool.affects_world_state, f"Query tool '{tool_name}' should not affect world state"
        assert tool.category == ToolCategory.QUERY


def test_get_tool_category():
    """get_tool_category returns correct categories."""
    assert get_tool_category("book_restaurant") == ToolCategory.ACTION
    assert get_tool_category("get_booking") == ToolCategory.VERIFY
    assert get_tool_category("lookup_contact") == ToolCategory.QUERY
    assert get_tool_category("nonexistent_tool") is None


def test_is_action_tool():
    """is_action_tool correctly identifies action tools."""
    assert is_action_tool("book_restaurant") is True
    assert is_action_tool("send_email") is True
    assert is_action_tool("get_booking") is False
    assert is_action_tool("lookup_contact") is False


def test_is_verify_tool():
    """is_verify_tool correctly identifies verification tools."""
    assert is_verify_tool("get_booking") is True
    assert is_verify_tool("list_bookings") is True
    assert is_verify_tool("book_restaurant") is False
    assert is_verify_tool("lookup_contact") is False


def test_is_query_tool():
    """is_query_tool correctly identifies query tools."""
    assert is_query_tool("lookup_contact") is True
    assert is_query_tool("search_restaurants") is True
    assert is_query_tool("book_restaurant") is False
    assert is_query_tool("get_booking") is False


def test_get_verification_tool_for_action():
    """get_verification_tool_for_action returns correct mappings."""
    assert get_verification_tool_for_action("book_restaurant") == "get_booking"
    assert get_verification_tool_for_action("send_email") == "get_email"
    assert get_verification_tool_for_action("cancel_booking") == "get_booking"
    assert get_verification_tool_for_action("update_booking") == "get_booking"
    assert get_verification_tool_for_action("nonexistent_tool") is None


def test_state_affecting_tools_match_action_tools():
    """STATE_AFFECTING_TOOLS should match ACTION_TOOLS."""
    assert STATE_AFFECTING_TOOLS == ACTION_TOOLS, (
        "All action tools should affect state, and only action tools should affect state"
    )


def test_tool_categories_are_mutually_exclusive():
    """Tool categories should not overlap."""
    assert len(ACTION_TOOLS & VERIFY_TOOLS) == 0, "ACTION and VERIFY tools should not overlap"
    assert len(ACTION_TOOLS & QUERY_TOOLS) == 0, "ACTION and QUERY tools should not overlap"
    assert len(VERIFY_TOOLS & QUERY_TOOLS) == 0, "VERIFY and QUERY tools should not overlap"


def test_all_registered_tools_have_valid_categories():
    """All tools in registry have valid categories."""
    valid_categories = {ToolCategory.ACTION, ToolCategory.VERIFY, ToolCategory.QUERY}
    
    for tool_name, tool in TOOL_REGISTRY.items():
        assert tool.category in valid_categories, (
            f"Tool '{tool_name}' has invalid category: {tool.category}"
        )


def test_validate_tool_registry_passes():
    """Tool registry validation should pass with no errors."""
    errors = validate_tool_registry()
    assert len(errors) == 0, f"Tool registry validation failed: {errors}"


def test_tool_registry_has_descriptions():
    """All tools should have non-empty descriptions."""
    for tool_name, tool in TOOL_REGISTRY.items():
        assert tool.description, f"Tool '{tool_name}' missing description"
        assert len(tool.description) > 10, f"Tool '{tool_name}' description too short"


def test_action_tools_map_to_registered_verify_tools():
    """All action tools should map to registered verification tools."""
    for action_tool in ACTION_TOOLS:
        verify_tool = get_verification_tool_for_action(action_tool)
        if verify_tool:  # Some action tools might not have verification
            assert verify_tool in VERIFY_TOOLS, (
                f"Action tool '{action_tool}' maps to unregistered verify tool '{verify_tool}'"
            )
