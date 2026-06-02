"""Parser for loading and grouping events from JSONL logs."""

import json
import logging
from pathlib import Path

from arsbench.tracing.events import Event, Trace

logger = logging.getLogger(__name__)


def load_events_from_jsonl(path: Path | str) -> list[Event]:
    """
    Load events from a JSONL file.

    Args:
        path: Path to the JSONL file

    Returns:
        List of parsed Event objects. Malformed lines are logged and skipped.

    Example:
        >>> events = load_events_from_jsonl("logs.jsonl")
        >>> print(f"Loaded {len(events)} events")
    """
    path = Path(path)
    events: list[Event] = []
    malformed_count = 0

    with open(path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                data = json.loads(line)
                event = Event(**data)
                events.append(event)
            except json.JSONDecodeError as e:
                malformed_count += 1
                logger.warning(
                    f"Malformed JSON on line {line_num} in {path}: {e}. Skipping."
                )
            except Exception as e:
                malformed_count += 1
                logger.warning(
                    f"Failed to parse event on line {line_num} in {path}: {e}. Skipping."
                )

    if malformed_count > 0:
        logger.info(
            f"Skipped {malformed_count} malformed line(s) out of {len(events) + malformed_count} total lines"
        )

    return events


def group_events_by_trace(events: list[Event]) -> list[Trace]:
    """
    Group events by trace_id and create Trace objects.

    Args:
        events: List of events to group

    Returns:
        List of Trace objects, one per unique trace_id

    Example:
        >>> events = load_events_from_jsonl("logs.jsonl")
        >>> traces = group_events_by_trace(events)
        >>> print(f"Found {len(traces)} traces")
    """
    traces_dict: dict[str, list[Event]] = {}

    for event in events:
        trace_id = event.trace_id
        if trace_id not in traces_dict:
            traces_dict[trace_id] = []
        traces_dict[trace_id].append(event)

    traces = [
        Trace(trace_id=trace_id, events=events_list)
        for trace_id, events_list in traces_dict.items()
    ]

    return traces


