#!/usr/bin/env python3

"""Module that handles custom number entities."""

import copy
import logging
import math
import re
from decimal import Decimal, InvalidOperation
from typing import Any

import ucapi

import config
import driver
import remote

_LOG = logging.getLogger(__name__)
_VALUE_PLACEHOLDER = re.compile(r"\$\{(value|duration)\}")
_LAST_VALUES: dict[str, int | float] = {}
_NUMBER_COMMAND = "__SET_NUMBER_VALUE__"


def _substitute_number_values(value: Any, replacements: dict[str, int | float]) -> Any:
    """Replace number command placeholders while preserving numeric values."""
    if isinstance(value, str):
        if value in {f"${{{name}}}" for name in replacements}:
            return replacements[value[2:-1]]
        return _VALUE_PLACEHOLDER.sub(
            lambda match: str(replacements[match.group(1)])
            if match.group(1) in replacements
            else match.group(0),
            value,
        )
    if isinstance(value, list):
        return [_substitute_number_values(item, replacements) for item in value]
    if isinstance(value, dict):
        return {
            key: _substitute_number_values(item, replacements)
            for key, item in value.items()
        }
    return value


def _is_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _find_number_config(entity_id: str, custom_entities: dict[str, Any]):
    """Find the parent entity and number configuration for an entity id."""
    for entity_name, entity_config in custom_entities.items():
        for number_name, number_config in (entity_config.get("Numbers", {}) or {}).items():
            if config.get_custom_number_entity_id(entity_name, number_name) == entity_id:
                return entity_config, number_config
    return None, None


def _prepare_command_config(
    parent_config: dict[str, Any],
    command: dict[str, Any],
    replacements: dict[str, int | float],
) -> dict[str, Any]:
    """Create an isolated command config with its dynamic number placeholders resolved."""
    command_config = copy.deepcopy(parent_config)
    command_config.setdefault("Simple Commands", {})[_NUMBER_COMMAND] = copy.deepcopy(command)
    parameter = command_config["Simple Commands"][_NUMBER_COMMAND].get("Parameter")
    command_config["Simple Commands"][_NUMBER_COMMAND]["Parameter"] = _substitute_number_values(
        parameter, replacements
    )
    return command_config


def _parse_response_value(
    response: str | None,
    value_regex: str | None,
    options: dict[str, Any],
) -> int | float | None:
    """Extract a numeric response value and validate its range."""
    if not response:
        _LOG.error("Number command returned an empty response")
        return None

    if value_regex:
        try:
            match = re.search(value_regex, response)
        except re.error as error:
            _LOG.error("Invalid number value regex %r: %s", value_regex, error)
            return None
        if match is None:
            _LOG.error("Number response did not match value_regex %r", value_regex)
            return None
        raw_value = match.group(1) if match.lastindex else match.group(0)
    else:
        raw_value = response.strip()

    try:
        value = float(raw_value)
    except (TypeError, ValueError, OverflowError):
        if value_regex:
            _LOG.error("Number response value_regex %r did not extract a numeric value: %r", value_regex, raw_value)
        else:
            _LOG.error(
                "Number response is not a bare number (response=%r); no value_regex is configured. Add value_regex to the corresponding number command to extract the value.",
                response,
            )
        return None
    if not math.isfinite(value):
        _LOG.error("Number response regex matched a non-finite value: %r", raw_value)
        return None

    minimum = options.get("min", 0)
    maximum = options.get("max", 100)
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        _LOG.error("Parsed number value %s is outside the configured range", value)
        return None

    step = options.get("step", 1)
    if step is not None:
        try:
            response_value = Decimal(str(raw_value))
            decimal_step = Decimal(str(step))
            step_origin = Decimal(str(minimum if minimum is not None else 0))
            if decimal_step <= 0 or (response_value - step_origin) % decimal_step != 0:
                _LOG.error(
                    "Parsed number value %s is not aligned with step %s from minimum %s",
                    value,
                    step,
                    minimum,
                )
                return None
        except (InvalidOperation, ValueError, ZeroDivisionError):
            _LOG.error("Could not validate parsed number value %s against step %r", value, step)
            return None

    return int(value) if value.is_integer() else value


async def _query_current_value(
    entity_id: str,
    parent_config: dict[str, Any],
    number_config: dict[str, Any],
) -> tuple[ucapi.StatusCodes, int | float | None]:
    """Query and parse the current value through the configured get command."""
    command_config = _prepare_command_config(parent_config, number_config["get_cmd"], {})
    status, response = await remote.send_command_with_response(
        entity_id=entity_id,
        entity_config=command_config,
        command=_NUMBER_COMMAND,
    )
    if status != ucapi.StatusCodes.OK:
        _LOG.error("Could not query the current value for number entity %s: HTTP error %s", entity_id, status)
        return status, None

    value_regex = number_config["get_cmd"].get(
        "value_regex", number_config.get("value_regex")
    )
    value = _parse_response_value(response, value_regex, number_config.get("options", {}))
    if value is None:
        return ucapi.StatusCodes.CONFLICT, None
    return status, value


async def refresh_values(entity_ids: list[str]) -> None:
    """Query readable number entities when the Remote subscribes to them."""
    custom_entities = config.Setup.get("custom_entities", python_dict=True)
    for entity_id in entity_ids:
        parent_config, number_config = _find_number_config(entity_id, custom_entities)
        if parent_config is None or number_config is None:
            continue

        options = number_config.get("options", {})
        if options.get("readable", True) is False or "get_cmd" not in number_config:
            continue

        status, value = await _query_current_value(entity_id, parent_config, number_config)
        if status != ucapi.StatusCodes.OK or value is None:
            continue

        _LAST_VALUES[entity_id] = value
        updated = driver.api.configured_entities.update_attributes(
            entity_id,
            {
                ucapi.number.Attributes.STATE: ucapi.number.States.ON,
                ucapi.number.Attributes.VALUE: value,
            },
        )
        if not updated:
            _LOG.error("Could not update the initial value of number entity %s", entity_id)


async def number_cmd_handler(
    entity: ucapi.Number,
    cmd_id: str,
    params: dict[str, Any] | None,
) -> ucapi.StatusCodes:
    """Handle a number command and dispatch its value through its inline command."""
    params = params or {}
    custom_entities = config.Setup.get("custom_entities", python_dict=True)
    parent_config, number_config = _find_number_config(entity.id, custom_entities)
    if parent_config is None or number_config is None:
        _LOG.error("Custom number entity %s not found in configuration", entity.id)
        return ucapi.StatusCodes.NOT_FOUND

    options = number_config.get("options", {})
    minimum = options.get("min", 0)
    maximum = options.get("max", 100)
    step = options.get("step", 1)

    if cmd_id == ucapi.number.Commands.SET_VALUE:
        value = params.get("value")
        if not _is_number(value):
            _LOG.warning("Invalid value for number entity %s: %r", entity.id, value)
            return ucapi.StatusCodes.BAD_REQUEST
        if minimum is not None and value < minimum or maximum is not None and value > maximum:
            _LOG.warning("Value %s is outside the configured range for %s", value, entity.id)
            return ucapi.StatusCodes.BAD_REQUEST
        replacements: dict[str, int | float] = {"value": value}
        if number_config.get("transition", False):
            duration = params.get("duration")
            if duration is not None and not _is_number(duration):
                _LOG.warning("Invalid transition duration for number entity %s: %r", entity.id, duration)
                return ucapi.StatusCodes.BAD_REQUEST
            if duration is not None:
                replacements["duration"] = duration

    elif cmd_id in (ucapi.number.Commands.INCREMENT, ucapi.number.Commands.DECREMENT):
        requested_step = params.get("step", step)
        if not _is_number(requested_step) or requested_step <= 0:
            _LOG.warning("Invalid step for number entity %s: %r", entity.id, requested_step)
            return ucapi.StatusCodes.BAD_REQUEST
        if "get_cmd" in number_config and options.get("readable", True) is not False:
            status, current_value = await _query_current_value(
                entity.id, parent_config, number_config
            )
            if status != ucapi.StatusCodes.OK or current_value is None:
                _LOG.error(
                    "Not executing %s command for number entity %s because the current value could not be retrieved via its get_cmd",
                    cmd_id,
                    entity.id
                )
                return status if status != ucapi.StatusCodes.OK else ucapi.StatusCodes.CONFLICT
            _LAST_VALUES[entity.id] = current_value
        else:
            try:
                stored_states = await driver.api.available_entities.get_states()
            except Exception as error:
                _LOG.error("Couldn't get stored number state for %s", entity.id)
                _LOG.info(str(error))
                return ucapi.StatusCodes.CONFLICT

            current_value = (
                _LAST_VALUES.get(entity.id)
                if options.get("readable", True) is False
                else None
            )
            if current_value is None:
                current_value = next(
                    (
                        state.get("attributes", {}).get(ucapi.number.Attributes.VALUE)
                        for state in stored_states
                        if state.get("entity_id") == entity.id
                    ),
                    None,
                )
        if not _is_number(current_value):
            _LOG.warning("Current value is unavailable for number entity %s", entity.id)
            return ucapi.StatusCodes.CONFLICT

        delta = requested_step if cmd_id == ucapi.number.Commands.INCREMENT else -requested_step
        value = float(f"{current_value + delta:.15g}")
        if minimum is not None:
            value = max(value, minimum)
        if maximum is not None:
            value = min(value, maximum)
        replacements = {"value": value}

    else:
        _LOG.info("Unknown command %s for custom number entity %s", cmd_id, entity.id)
        return ucapi.StatusCodes.NOT_IMPLEMENTED

    command_config = _prepare_command_config(parent_config, number_config["set_cmd"], replacements)
    status, response = await remote.send_command_with_response(
        entity_id=entity.id,
        entity_config=command_config,
        command=_NUMBER_COMMAND,
    )
    if status != ucapi.StatusCodes.OK:
        return status

    if options.get("readable", True) is False:
        _LAST_VALUES[entity.id] = value
        _LOG.info("Value reporting is disabled (entity option readable=False) for number entity %s", entity.id)
        return status
    value_regex = number_config["set_cmd"].get(
        "value_regex", number_config.get("value_regex")
    )
    if value_regex:
        value = _parse_response_value(response, value_regex, options)
        if value is None:
            return ucapi.StatusCodes.CONFLICT
    elif response and response.strip():
        try:
            float(response.strip())
        except ValueError:
            _LOG.warning(
                "Number command response for %s is not a bare number (response=%r) and no value_regex is configured; using requested value %s",
                entity.id,
                response,
                value,
            )
        else:
            value = _parse_response_value(response, None, options)
            if value is None:
                return ucapi.StatusCodes.CONFLICT
    else:
        _LOG.warning(
            "Number command response for %s is empty (response=%r) and no value_regex is configured; using requested value %s",
            entity.id,
            response,
            value,
        )

    _LAST_VALUES[entity.id] = value
    updated = driver.api.configured_entities.update_attributes(
        entity.id,
        {
            ucapi.number.Attributes.STATE: ucapi.number.States.ON,
            ucapi.number.Attributes.VALUE: value,
        },
    )
    if not updated:
        _LOG.error("Could not update the value of number entity %s after its command succeeded", entity.id)
        return ucapi.StatusCodes.CONFLICT

    _LOG.info("Updated number entity %s value attribute to %s", entity.id, value)
    return status
