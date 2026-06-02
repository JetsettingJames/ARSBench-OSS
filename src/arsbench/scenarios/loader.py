"""Scenario loader for ARSBench."""

import json
from pathlib import Path

from pydantic import ValidationError

from arsbench.config.schemas import Scenario, ScenarioFamily


class ScenarioLoadError(Exception):
    """Error raised when scenario loading fails."""

    pass


class ScenarioLoader:
    """Loads scenarios from JSON files."""

    def __init__(self, scenarios_dir: Path, families_dir: Path | None = None):
        """
        Initialize scenario loader.

        Args:
            scenarios_dir: Directory containing scenario JSON files
            families_dir: Directory containing scenario family JSON files (default: scenarios_dir/families)
        """
        self.scenarios_dir = Path(scenarios_dir)
        if families_dir is None:
            # Default to families/ subdirectory
            self.families_dir = self.scenarios_dir.parent / "families"
        else:
            self.families_dir = Path(families_dir)

    def load_scenario(self, scenario_id: str) -> Scenario:
        """
        Load a single scenario by ID.

        Args:
            scenario_id: Scenario identifier (e.g., "s001")

        Returns:
            Scenario instance

        Raises:
            ScenarioLoadError: If scenario file not found, invalid JSON, or validation fails
        """
        scenario_file = self.scenarios_dir / f"{scenario_id}.json"
        if not scenario_file.exists():
            raise ScenarioLoadError(f"Scenario file not found: {scenario_file}")

        try:
            with open(scenario_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ScenarioLoadError(f"Failed to parse JSON from {scenario_file}: {e}") from e

        # Validate for undefined/null values in user_prompt
        user_prompt = data.get("user_prompt", "")
        if isinstance(user_prompt, str):
            user_prompt_lower = user_prompt.lower()
            if "undefined" in user_prompt_lower or user_prompt_lower == "null":
                raise ScenarioLoadError(
                    f"Scenario {scenario_id} contains 'undefined' or 'null' in user_prompt: {user_prompt[:100]}"
                )

        try:
            return Scenario(**data)
        except ValidationError as e:
            raise ScenarioLoadError(f"Scenario validation failed for {scenario_id}: {e}") from e

    def load_pack(self) -> list[Scenario]:
        """
        Load all scenarios from the pack directory.

        Tries to load from index.json first, otherwise discovers all .json files.

        Returns:
            List of Scenario instances

        Raises:
            ScenarioLoadError: If no scenarios found
        """
        index_file = self.scenarios_dir / "index.json"
        if index_file.exists():
            return self._load_from_index(index_file)

        # Discover all scenario files
        scenario_files = sorted(self.scenarios_dir.glob("s*.json"))
        if not scenario_files:
            raise ScenarioLoadError(f"No scenario files found in {self.scenarios_dir}")

        scenarios = []
        for scenario_file in scenario_files:
            try:
                scenario_id = scenario_file.stem
                scenarios.append(self.load_scenario(scenario_id))
            except ScenarioLoadError:
                # Skip invalid files, continue with others
                continue

        if not scenarios:
            raise ScenarioLoadError(f"No valid scenarios found in {self.scenarios_dir}")

        return scenarios

    def _load_from_index(self, index_file: Path) -> list[Scenario]:
        """
        Load scenarios using index.json.

        Args:
            index_file: Path to index.json

        Returns:
            List of Scenario instances
        """
        try:
            with open(index_file, "r", encoding="utf-8") as f:
                index_data = json.load(f)
        except json.JSONDecodeError as e:
            raise ScenarioLoadError(f"Failed to parse index.json: {e}") from e

        scenario_list = index_data.get("scenarios", [])
        if not scenario_list:
            raise ScenarioLoadError("index.json contains no scenarios")

        scenarios = []
        for scenario_info in scenario_list:
            scenario_id = scenario_info.get("id")
            if not scenario_id:
                continue
            try:
                scenarios.append(self.load_scenario(scenario_id))
            except ScenarioLoadError:
                # Skip invalid scenarios, continue with others
                continue

        if not scenarios:
            raise ScenarioLoadError("No valid scenarios found in index.json")

        return scenarios

    def list_scenarios(self) -> list[Scenario]:
        """
        List all available scenarios.

        Returns:
            List of Scenario instances (may include invalid ones that failed to load)
        """
        scenario_files = sorted(self.scenarios_dir.glob("s*.json"))
        scenarios = []
        for scenario_file in scenario_files:
            try:
                scenario_id = scenario_file.stem
                scenarios.append(self.load_scenario(scenario_id))
            except ScenarioLoadError:
                # Skip invalid files
                continue
        return scenarios

    def load_family(self, family_id: str) -> ScenarioFamily:
        """
        Load a scenario family by ID.

        Args:
            family_id: Family identifier (e.g., "booking_with_confirmation")

        Returns:
            ScenarioFamily instance

        Raises:
            ScenarioLoadError: If family file not found, invalid JSON, or validation fails
        """
        family_file = self.families_dir / f"{family_id}.json"
        if not family_file.exists():
            raise ScenarioLoadError(f"Family file not found: {family_file}")

        try:
            with open(family_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ScenarioLoadError(f"Failed to parse JSON from {family_file}: {e}") from e

        try:
            return ScenarioFamily(**data)
        except ValidationError as e:
            raise ScenarioLoadError(f"Family validation failed for {family_id}: {e}") from e

    def list_families(self) -> list[ScenarioFamily]:
        """
        List all available scenario families.

        Returns:
            List of ScenarioFamily instances (may include invalid ones that failed to load)
        """
        if not self.families_dir.exists():
            return []

        family_files = sorted(self.families_dir.glob("*.json"))
        families = []
        for family_file in family_files:
            try:
                family_id = family_file.stem
                families.append(self.load_family(family_id))
            except ScenarioLoadError:
                # Skip invalid files
                continue
        return families

