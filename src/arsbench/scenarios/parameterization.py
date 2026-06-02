"""Parameterization engine for scenario families."""

import re
from typing import Any

from arsbench.config.schemas import Budgets, Scenario, ScenarioFamily, SuccessCriteria, WorldState


class ParameterizationError(Exception):
    """Error raised when parameterization fails."""

    pass


def instantiate_family(
    family: ScenarioFamily, params: dict[str, Any], instance_id: str, seed: int | None = None
) -> Scenario:
    """
    Instantiate a concrete Scenario from a ScenarioFamily with provided parameters.

    Args:
        family: ScenarioFamily to instantiate
        params: Dictionary of parameter values
        instance_id: Unique identifier for this instance
        seed: Optional seed override

    Returns:
        Instantiated Scenario

    Raises:
        ParameterizationError: If parameters are invalid or substitution fails
    """
    # Validate parameters
    _validate_parameters(family, params)

    # Substitute parameters in task template
    user_prompt = _substitute_template(family.task_template, params)
    _validate_template_substitution(user_prompt, "user_prompt")

    # Substitute parameters in world state template
    world_state_dict = _substitute_dict_template(family.world_state_template, params)
    _validate_template_substitution(world_state_dict, "world_state")
    world_state = WorldState(**world_state_dict)

    # Substitute parameters in success criteria template
    success_dict = _substitute_dict_template(family.success_criteria_template, params)
    _validate_template_substitution(success_dict, "success_criteria")
    success = SuccessCriteria(**success_dict)

    # Use provided fault profile or default to first slot if available
    fault_profile = params.get("fault_profile")
    if fault_profile and fault_profile not in family.fault_profile_slots:
        raise ParameterizationError(
            f"Fault profile '{fault_profile}' not in available slots: {family.fault_profile_slots}"
        )
    if not fault_profile and family.fault_profile_slots:
        fault_profile = family.fault_profile_slots[0]

    # Use provided seed or default
    scenario_seed = seed if seed is not None else params.get("seed")

    # Use provided budgets or default
    budgets = family.default_budgets
    if "budgets" in params:
        budgets_dict = params["budgets"]
        if isinstance(budgets_dict, dict):
            budgets = Budgets(**budgets_dict)
        elif isinstance(budgets_dict, Budgets):
            budgets = budgets_dict

    # Generate scenario ID
    scenario_id = f"{family.family_id}_{instance_id}"

    return Scenario(
        scenario_id=scenario_id,
        name=family.name,
        user_prompt=user_prompt,
        world_state=world_state,
        success=success,
        fault_profile=fault_profile,
        seed=scenario_seed,
        budgets=budgets,
    )


def _validate_parameters(family: ScenarioFamily, params: dict[str, Any]) -> None:
    """
    Validate that provided parameters match the family's parameter space.

    Args:
        family: ScenarioFamily to validate against
        params: Parameter values to validate

    Raises:
        ParameterizationError: If parameters are invalid
    """
    # Check for required parameters (all keys in parameter_space)
    missing_params = set(family.parameter_space.keys()) - set(params.keys())
    if missing_params:
        raise ParameterizationError(f"Missing required parameters: {missing_params}")

    # Check for unknown parameters
    unknown_params = set(params.keys()) - set(family.parameter_space.keys()) - {
        "fault_profile",
        "seed",
        "budgets",
    }  # Allow these special parameters
    if unknown_params:
        raise ParameterizationError(f"Unknown parameters: {unknown_params}")

    # Validate parameter values against parameter space
    for param_name, param_value in params.items():
        if param_name in {"fault_profile", "seed", "budgets"}:
            continue  # Skip special parameters
        if param_name not in family.parameter_space:
            continue  # Already checked above
        valid_values = family.parameter_space[param_name]
        if param_value not in valid_values:
            raise ParameterizationError(
                f"Parameter '{param_name}' value '{param_value}' not in valid values: {valid_values}"
            )


def _validate_template_substitution(value: Any, field_name: str) -> None:
    """
    Validate that template substitution completed successfully.

    Checks for:
    - Remaining {{...}} patterns (unsubstituted parameters)
    - Literal "undefined" or "null" strings (case-insensitive)

    Args:
        value: Substituted value to validate (can be str, dict, list, or other)
        field_name: Name of the field being validated (for error messages)

    Raises:
        ParameterizationError: If validation fails
    """
    if isinstance(value, str):
        # Check for remaining {{...}} patterns
        remaining_patterns = re.findall(r"\{\{[^}]+\}\}", value)
        if remaining_patterns:
            raise ParameterizationError(
                f"Template substitution incomplete in {field_name}: "
                f"found unsubstituted parameters: {remaining_patterns}"
            )

        # Check for literal "undefined" or "null" (case-insensitive)
        value_lower = value.lower()
        if "undefined" in value_lower or value_lower == "null":
            raise ParameterizationError(
                f"Template substitution failed in {field_name}: "
                f"found literal 'undefined' or 'null' in substituted value: {value[:100]}"
            )
    elif isinstance(value, dict):
        # Recursively validate dictionary values
        for key, val in value.items():
            _validate_template_substitution(val, f"{field_name}.{key}")
    elif isinstance(value, list):
        # Recursively validate list items
        for i, item in enumerate(value):
            _validate_template_substitution(item, f"{field_name}[{i}]")


def _substitute_template(template: str, params: dict[str, Any]) -> str:
    """
    Substitute {{parameter}} slots in a template string.

    Args:
        template: Template string with {{parameter}} slots
        params: Parameter values

    Returns:
        Substituted string
    """
    result = template
    for param_name, param_value in params.items():
        if param_name in {"fault_profile", "seed", "budgets"}:
            continue  # Skip special parameters
        # Replace {{param_name}} with param_value
        pattern = re.compile(r"\{\{" + re.escape(param_name) + r"\}\}")
        result = pattern.sub(str(param_value), result)
    return result


def _substitute_dict_template(template: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    """
    Recursively substitute {{parameter}} slots in a dictionary template.

    Args:
        template: Template dictionary with {{parameter}} slots
        params: Parameter values

    Returns:
        Substituted dictionary
    """
    result: dict[str, Any] = {}
    for key, value in template.items():
        if isinstance(value, str):
            # Substitute in string values
            result[key] = _substitute_template(value, params)
        elif isinstance(value, dict):
            # Recursively substitute in nested dicts
            result[key] = _substitute_dict_template(value, params)
        elif isinstance(value, list):
            # Substitute in list items
            result[key] = [
                _substitute_dict_template(item, params) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            # Keep other types as-is
            result[key] = value
    return result


