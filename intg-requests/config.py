"""This module contains some fixed variables, the Setup class which includes all fixed and customizable variables"""

import ast
import json
import math
import os
import re
import logging
from collections import Counter, defaultdict
from yaml import safe_load, dump, YAMLError
import ucapi

_LOG = logging.getLogger(__name__)



def _normalize_entity_id(entity_id: str) -> str:
    """Convert an entity id to the format accepted by the integration API."""
    normalized_id = re.sub(r"\s", "-", entity_id)
    normalized_id = re.sub(r"[^a-zA-Z0-9_\-.]", "_", normalized_id)

    return normalized_id


def get_custom_entity_id(entity_name: str) -> str:
    """Return the entity id for a custom entity name."""
    return _normalize_entity_id(f'{Setup.get("custom_entities_prefix")}{entity_name.lower()}')


def get_custom_select_entity_id(entity_name: str, select_name: str) -> str:
    """Return the entity id for a custom select name."""
    return _normalize_entity_id(
        f'{Setup.get("custom_entities_select_prefix")}{entity_name.lower()}-{select_name.lower()}'
    )


def get_custom_number_entity_id(entity_name: str, number_name: str) -> str:
    """Return the entity id for a custom number name."""
    return _normalize_entity_id(
        f'{Setup.get("custom_entities_number_prefix")}{entity_name.lower()}-{number_name.lower()}'
    )



def check_duplicate_yaml_entities(yaml_text: str):
    """Checks for duplicate entity names in the YAML custom entities configuration."""
    keys = []
    for line in yaml_text.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0: # Only first level (no indentation)
            key = line.split(":", 1)[0].strip().strip("'\"")
            keys.append(key)
    duplicates = [k for k, v in Counter(keys).items() if v > 1]
    if duplicates:
        raise ValueError(f"Duplicate entity name(s) found: {duplicates}")



def check_duplicate_yaml_simple_commands(yaml_text: str):
    """Checks for duplicate simple command names in the YAML custom entities configuration."""

    errors = []
    current_entity = None
    in_simple_commands = False
    simple_indent = None
    cmds_by_entity = defaultdict(list)

    for line in yaml_text.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue

        # Match top-level entity
        entity_match = re.match(r"^([^\s][^:]*):\s*$", line)
        if entity_match:
            current_entity = entity_match.group(1)
            in_simple_commands = False
            continue

        # Detect Simple Commands section
        match_simple = re.match(r"^\s*Simple Commands\s*:\s*$", line)
        if match_simple:
            in_simple_commands = True
            simple_indent = len(line) - len(line.lstrip())
            continue

        if in_simple_commands and current_entity:
            line_indent = len(line) - len(line.lstrip())

            if line_indent <= simple_indent:
                in_simple_commands = False
                continue

            if line_indent == simple_indent + 2:
                cmd_match = re.match(r"^\s*([^\s][^:]*):", line)
                if cmd_match:
                    cmd_name = cmd_match.group(1).strip().strip("'\"")
                    cmds_by_entity[current_entity].append(cmd_name)

    # Check duplicates
    for entity, cmds in cmds_by_entity.items():
        duplicates = [k for k, v in Counter(cmds).items() if v > 1]
        if duplicates:
            errors.append(f"Entity \"{entity}\": {duplicates}")

    if errors:
        raise Exception("Duplicate simple command name(s) found:\n" + "\n".join(errors))



def _normalize_number_command(command, path, allowed_types, errors):
    """Validate and normalize an inline command used by a number entity."""
    if not isinstance(command, dict):
        errors.append(f"{path} requires a command mapping.")
        return {}

    normalized_command = {}
    for key, value in command.items():
        normalized_key = str(key).lower()
        if normalized_key not in {"type", "parameter", "value_regex"}:
            errors.append(f"Invalid entry '{key}' in {path}. Only Type, Parameter and value_regex are allowed.")
        elif normalized_key in normalized_command:
            errors.append(f"Duplicate command entry '{key}' in {path}.")
        else:
            normalized_command[normalized_key] = value

    value_regex = normalized_command.get("value_regex")
    if value_regex is not None:
        if not isinstance(value_regex, str) or not value_regex:
            errors.append(f"value_regex in {path} must be a non-empty regular expression.")
        else:
            try:
                re.compile(value_regex)
            except re.error as error:
                errors.append(f"Invalid value_regex in {path}: {error}")

    command_type = normalized_command.get("type")
    if not isinstance(command_type, str) or command_type.lower() not in allowed_types:
        errors.append(f"Invalid or missing command Type in {path}. Only {sorted(allowed_types)} are allowed.")
    else:
        normalized_command["Type"] = command_type.lower()

    if "parameter" not in normalized_command:
        errors.append(f"The command in {path} requires a Parameter.")
    else:
        normalized_command["Parameter"] = normalized_command["parameter"]

    return {
        key: value
        for key, value in normalized_command.items()
        if key in {"Type", "Parameter", "value_regex"}
    }


def _parse_quoted_mapping(value):
    """Return the mapping contained in a quoted string or None if it can't be converted unambiguously."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not (text.startswith("{") and text.endswith("}")):
        return None

    # Python dict and JSON syntax
    for parser in (ast.literal_eval, json.loads):
        try:
            parsed = parser(text)
        except (ValueError, SyntaxError, TypeError):
            continue
        return parsed if isinstance(parsed, dict) else None

    # YAML flow mapping syntax, e.g. {Content-Type: application/json}
    try:
        parsed = safe_load(text)
    except YAMLError:
        return None
    # YAML reads "{a:1}" (missing space) as {"a:1": None}, so don't accept empty values here
    if not isinstance(parsed, dict) or None in parsed.values():
        return None
    return parsed


def _validate_parameter_mappings(command, path, errors):
    """Check that json and headers in a command parameter mapping are mappings themselves.
    Quoted strings that contain a mapping are converted into a mapping in place."""
    for key, parameter in command.items():
        # String parameters (e.g. a plain url) are parsed at runtime and not checked here
        if str(key).lower() != "parameter" or not isinstance(parameter, dict):
            continue
        for name in ("json", "headers"):
            if name not in parameter or isinstance(parameter[name], dict):
                continue
            mapping = _parse_quoted_mapping(parameter[name])
            if mapping is not None:
                parameter[name] = mapping
                _LOG.warning(f"Removed the quotes around '{name}' in {path} and converted it into a mapping")
            else:
                errors.append(
                    f"'{name}' in {path} must be a mapping with its own key/value pairs, "
                    f"not a {type(parameter[name]).__name__}."
                )


def _contains_placeholder(value, placeholder):
    if isinstance(value, str):
        return f"${{{placeholder}}}" in value
    if isinstance(value, dict):
        return any(_contains_placeholder(item, placeholder) for item in value.values())
    if isinstance(value, list):
        return any(_contains_placeholder(item, placeholder) for item in value)
    return False


def validate_custom_entities(entities, allowed_second_level, allowed_fourth_level, allowed_types, allowed_features):
    """Validates the custom entities configuration against the allowed second level, fourth level keys and command types and duplicate simple command names."""
    errors = []
    number_option_names = {option.value for option in ucapi.number.Options}
    number_device_classes = {device_class.value for device_class in ucapi.number.DeviceClasses}
    number_display_modes = {mode.value for mode in ucapi.number.DisplayMode}

    for entity_name, entity_config in entities.items():

        # Check for non allowed second level keys
        for key in entity_config.keys():
            if key.lower() not in allowed_second_level:
                errors.append(
                    f"Invalid entry '{key}' in entity '{entity_name}'. Only {sorted(allowed_second_level)} are allowed."
                )

        # Features
        features = entity_config.get("Features", {}) or entity_config.get("features", {})
        new_features = {}

        # Check that if 'on' or 'off' exist, they must both exist together
        feature_names_lower = {feat_name.lower() for feat_name in features.keys()}
        has_on = "on" in feature_names_lower
        has_off = "off" in feature_names_lower

        if has_on or has_off:
            if not (has_on and has_off):
                errors.append(
                    f"Invalid Feature configuration in entity '{entity_name}': "
                    f"'on' and 'off' must always be used together, not separately."
                )

        for feat_name, feat_value in features.items():
            for k in feat_value.keys():
                if k.lower() not in allowed_fourth_level:
                    errors.append(
                        f"Invalid entry '{k}' in Features -> {feat_name} of entity '{entity_name}'. "
                        f"Only {sorted(allowed_fourth_level)} are allowed."
                    )
            if "Type" in feat_value:
                if feat_value["Type"].lower() not in allowed_types:
                    errors.append(
                        f"Invalid Type '{feat_value['Type']}' in Features -> {feat_name} of entity '{entity_name}'. "
                        f"Only {sorted(allowed_types)} are allowed."
                    )
            _validate_parameter_mappings(feat_value, f"Features -> {feat_name} of entity '{entity_name}'", errors)
            feat_name_lc = feat_name.lower()
            if feat_name_lc not in allowed_features:
                errors.append(
                    f"The feature \"{feat_name}\" defined for entity \"{entity_name}\" is not a valid remote entity feature."
                )
            else:
                new_features[feat_name] = feat_value

        entity_config["Features"] = new_features

        # Simple Commands
        simple_cmds = entity_config.get("Simple Commands", {}) or entity_config.get("simple commands", {})

        new_cmds = {}
        allowed_chars = "A-Za-z0-9/_.:+#*°@%()?-"
        pattern = rf"[^{allowed_chars}]"

        for cmd_name, cmd_value in simple_cmds.items():

            for k in cmd_value.keys():
                if k.lower() not in allowed_fourth_level:
                    errors.append(
                        f"Invalid entry \"{k}\" in Simple Commands -> {cmd_name} of entity \"{entity_name}\". "
                        f"Only {sorted(allowed_fourth_level)} are allowed."
                    )

            if "Type" in cmd_value:
                if cmd_value["Type"].lower() not in allowed_types:
                    errors.append(
                        f"Invalid type '{cmd_value['Type']}' in Simple Commands -> {cmd_name} of entity \"{entity_name}\". "
                        f"Only {sorted(allowed_types)} are allowed."
                    )

            _validate_parameter_mappings(cmd_value, f"Simple Commands -> {cmd_name} of entity '{entity_name}'", errors)

            new_name = re.sub(pattern, "_", cmd_name).upper()[:20]

            if new_name != cmd_name:
                _LOG.warning(
                    f"Simple command name \"{cmd_name}\" in entity \"{entity_name}\" has been corrected to \"{new_name}\" "
                    f"to match the simple command name requirements"
                )

            new_cmds[new_name] = cmd_value

        entity_config["Simple Commands"] = new_cmds

        # Selects – each item is either a plain string or a single-key dict with an optional displayname
        selects = entity_config.get("Selects", {}) or entity_config.get("selects", {})

        new_selects = {}
        for select_name, select_items in selects.items():
            corrected_items = []
            for item in select_items:

                if isinstance(item, str):
                    corrected_item = re.sub(pattern, "_", item).upper()[:20]
                    if corrected_item != item:
                        _LOG.warning(
                            f"Select item \"{item}\" in Selects -> {select_name} of entity \"{entity_name}\" "
                            f"has been corrected to '{corrected_item}' to match the simple command name requirements"
                        )
                    corrected_items.append(corrected_item)

                elif isinstance(item, dict) and len(item) == 1:
                    raw_cmd = list(item.keys())[0]
                    cmd_meta = item[raw_cmd]  # may be None or a dict

                    corrected_cmd = re.sub(pattern, "_", str(raw_cmd)).upper()[:20]
                    if corrected_cmd != str(raw_cmd):
                        _LOG.warning(
                            f"Select item \"{raw_cmd}\" in Selects -> {select_name} of entity \"{entity_name}\" "
                            f"has been corrected to '{corrected_cmd}' to match the simple command name requirements"
                        )

                    displayname = cmd_meta if isinstance(cmd_meta, str) else None

                    if displayname is not None:
                        corrected_items.append({corrected_cmd: str(displayname)})
                    else:
                        corrected_items.append(corrected_cmd)

            new_selects[select_name] = corrected_items

        entity_config["Selects"] = new_selects

        # A number entity owns its set-value command so its value placeholders stay scoped to it.
        numbers = entity_config.get("Numbers", {}) or entity_config.get("numbers", {})
        if not isinstance(numbers, dict):
            errors.append(f"Numbers in entity '{entity_name}' must be a mapping.")
            numbers = {}
        new_numbers = {}
        for number_name, number_config in numbers.items():
            path = f"Numbers -> {number_name} of entity '{entity_name}'"
            if not isinstance(number_config, dict):
                errors.append(f"{path} must be a mapping.")
                continue

            normalized_config = {}
            for key, value in number_config.items():
                normalized_key = str(key).lower()
                if normalized_key not in {
                    "set_cmd", "get_cmd", "value_regex", "transition", "device_class", "options"
                }:
                    errors.append(
                        f"Invalid entry '{key}' in {path}. Only set_cmd, get_cmd, value_regex, transition, device_class and options are allowed."
                    )
                elif normalized_key in normalized_config:
                    errors.append(f"Duplicate entry '{key}' in {path}.")
                else:
                    normalized_config[normalized_key] = value

            number_command_types = allowed_types - {"wol"}
            normalized_config["set_cmd"] = _normalize_number_command(
                normalized_config.get("set_cmd"),
                f"set_cmd in {path}",
                number_command_types,
                errors,
            )
            if "get_cmd" in normalized_config:
                normalized_config["get_cmd"] = _normalize_number_command(
                    normalized_config["get_cmd"],
                    f"get_cmd in {path}",
                    number_command_types,
                    errors,
                )

            for command_name in ("set_cmd", "get_cmd"):
                if command_name in normalized_config:
                    _validate_parameter_mappings(normalized_config[command_name], f"{command_name} in {path}", errors)

            value_regex = normalized_config.get("value_regex")
            if value_regex is not None:
                if not isinstance(value_regex, str) or not value_regex:
                    errors.append(f"value_regex in {path} must be a non-empty regular expression.")
                else:
                    try:
                        re.compile(value_regex)
                    except re.error as error:
                        errors.append(f"Invalid value_regex in {path}: {error}")

            options = normalized_config.get("options", {}) or {}
            if not isinstance(options, dict):
                errors.append(f"Options in {path} must be a mapping.")
                options = {}

            normalized_options = {}
            for option_name, option_value in options.items():
                option_name = str(option_name).lower()
                if option_name not in number_option_names:
                    errors.append(
                        f"Invalid option '{option_name}' in {path}. Only {sorted(number_option_names)} are allowed."
                    )
                    continue
                normalized_options[option_name] = option_value

                if option_name in {"min", "max", "step"}:
                    if option_value is not None and (
                        isinstance(option_value, bool)
                        or not isinstance(option_value, (int, float))
                    ):
                        errors.append(f"Option '{option_name}' in {path} must be a number or null.")
                    elif option_value is not None:
                        try:
                            is_finite = math.isfinite(option_value)
                        except OverflowError:
                            is_finite = False
                        if not is_finite:
                            errors.append(f"Option '{option_name}' in {path} must be finite.")
                        elif option_name == "step" and option_value < 0.000001:
                            errors.append(f"Option 'step' in {path} must be at least 0.000001.")
                    elif option_name == "step":
                        errors.append(f"Option 'step' in {path} must be at least 0.000001.")
                elif option_name == "decimals" and (
                    isinstance(option_value, bool)
                    or not isinstance(option_value, int)
                    or not 0 <= option_value <= 6
                ):
                    errors.append(f"Option 'decimals' in {path} must be an integer from 0 to 6.")
                elif option_name == "unit" and not isinstance(option_value, str):
                    errors.append(f"Option 'unit' in {path} must be text.")
                elif option_name == "display_mode" and (
                    not isinstance(option_value, str) or option_value not in number_display_modes
                ):
                    errors.append(
                        f"Option 'display_mode' in {path} must be one of {sorted(number_display_modes)}."
                    )
                elif option_name == "readable" and not isinstance(option_value, bool):
                    errors.append(f"Option 'readable' in {path} must be a boolean.")

            minimum = normalized_options.get("min", 0)
            maximum = normalized_options.get("max", 100)
            if (
                isinstance(minimum, (int, float))
                and not isinstance(minimum, bool)
                and isinstance(maximum, (int, float))
                and not isinstance(maximum, bool)
                and minimum > maximum
            ):
                errors.append(f"Option 'min' in {path} must not exceed 'max'.")
            normalized_config["options"] = normalized_options
            if normalized_options.get("readable", True) is False and "get_cmd" in normalized_config:
                errors.append(
                    f"{path} cannot define get_cmd when options.readable is false."
                )

            device_class = normalized_config.get("device_class")
            if device_class is not None and (
                not isinstance(device_class, str) or device_class not in number_device_classes
            ):
                errors.append(
                    f"Device class '{device_class}' in {path} must be one of {sorted(number_device_classes)}."
                )

            transition = normalized_config.get("transition", False)
            if not isinstance(transition, bool):
                errors.append(f"Transition in {path} must be a boolean.")
                transition = False
            normalized_config["transition"] = transition
            if transition and not _contains_placeholder(
                normalized_config["set_cmd"].get("Parameter"), "duration"
            ):
                errors.append(
                    f"{path} requires ${{duration}} in set_cmd.Parameter when transition is true."
                )

            new_numbers[number_name] = normalized_config

        entity_config["Numbers"] = new_numbers

    if errors:
        raise Exception("Custom entities yaml configuration validation failed with the following errors:\n" + "\n".join(errors))

    return entities



def validate_yaml(yaml_string: str) -> dict:
    """
    Validates the YAML custom entities configuration against non allowed options, duplicate entity and simple command names.

    :raises Exception: If the YAML string is not valid, contains duplicates or invalid keys.
    :returns: A validated Python dictionary of custom entities.
    :param yaml_string: YAML string to validate
    :param allowed_simple_chars: characters that are allowed in simple command names
    """

    # safe_load() does not support to check for duplicate keys and removes them automatically as they are not allowed in a Python dict.
    # Therefore we need to do this with the YAML string instead of the parsed Python dict

    duplicate_errors = []
    try:
        check_duplicate_yaml_entities(yaml_string)
    except Exception as e:
        duplicate_errors.append(str(e))
    try:
        check_duplicate_yaml_simple_commands(yaml_string)
    except Exception as e:
        duplicate_errors.append(str(e))
    if duplicate_errors:
        raise ValueError("Duplicate(s) have been found:\n" + "\n".join(duplicate_errors))

    allowed_features = [feature.value for feature in ucapi.remote.Features]

    if "on_off" in allowed_features:
        allowed_features.extend(["on", "off"])
        allowed_features.remove("on_off")

    allowed_second_level = {"features", "simple commands", "selects", "numbers", "tcp_response_ok", "tcp_response_error"}
    allowed_fourth_level = {"type", "parameter"}
    allowed_types = set([cmd.lower() for cmd in Setup.all_cmds])

    # Now convert the YAML string to a Python dict for further validation that works with the parsed dict
    try:
        entities = safe_load(yaml_string)
    except YAMLError as e:
        raise ValueError("The entered configuration is not valid YAML: " + str(e)) from e

    variables = entities.get("_vars", {}) # Get variables block if it exists to add it again after validation
    entities.pop("_vars", {})  # Remove variable block if it exists for validation process

    validated_config = validate_custom_entities(entities, allowed_second_level, allowed_fourth_level, allowed_types, allowed_features)

    #If the _vars block exists add it again at the top after validation
    if variables:
        validated_config = {"_vars": variables, **validated_config}

    return validated_config



def substitute_yaml_vars(obj, variables):
    """Substitutes variables in the YAML configuration with their values."""
    # Regex for ${var}
    pattern = re.compile(r"\${([^}]+)}")

    if isinstance(obj, str):
        return pattern.sub(
            lambda match: match.group(0)
            if match.group(1) in {"value", "duration"}
            else str(variables.get(match.group(1), match.group(0))),
            obj,
        )
    elif isinstance(obj, list):
        return [substitute_yaml_vars(i, variables) for i in obj]
    elif isinstance(obj, dict):
        return {k: substitute_yaml_vars(v, variables) for k, v in obj.items()}
    return obj



class Setup:
    """Setup class which includes all fixed and customizable variables including functions to set() and get() them from a runtime storage
    which includes storing them in a json config file and as well as load() them from this file"""

    _custom_entities = {}
    # Cache for parsed custom entities to avoid repeated safe_load calls
    _custom_entities_cache = None
    _custom_entities_cache_mtime = 0

    __conf = {
        "standby": False,
        "setup_complete": False,
        "setup_reconfigure": False,
        "bundle_mode": False,
        "setup_step": "init",
        "setup_action_dropdown_items": [
                                    {"id": "finish", "label": {"en": "Finish Setup", "de": "Einrichtung abschließen"}},
                                    {"id": "advanced", "label": {"en": "Configure advanced settings", "de": "Erweiterte Einstellungen konfigurieren"}},
                                    {"id": "custom", "label": {"en": "Configure custom entities", "de": "Eigene Entitäten konfigurieren"}}
                                ],
        "cfg_path": "config.json",
        "yaml_path": "custom_entities.yaml",
        "custom_entities_set": False,
        "custom_entities_prefix": "remote-custom-",
        "custom_entities_select_prefix": "select-custom-",
        "custom_entities_number_prefix": "number-custom-",
        "custom_entities_title_case_select_options": False,
        "tcp_text_timeout": 2,
        "tcp_text_response_wait": True,
        "tcp_text_terminator": "\n",
        "tcp_text_terminator_dropdown_items": [
                                                {"id": "None", "label": {"en": "No command terminator", "de": "Kein Befehlsabschlusszeichen"}},
                                                {"id": "\n", "label": {"en": "\\n", "de": "\\n"}},
                                                {"id": "\r", "label": {"en": "\\r", "de": "\\r"}},
                                                {"id": "\r\n", "label": {"en": "\\r\\n", "de": "\\r\\n"}},
                                                {"id": ";", "label": {"en": ";", "de": ";"}}
                                                ],
        "tcp_text_response_regex": "",
        "tcp_text_response_nomatch_option": "full",
        "regex_nomatch_dropdown_items": [
                                                {"id": "full", "label": {"en": "Full", "de": "Komplett"}},
                                                {"id": "empty", "label": {"en": "Empty", "de": "Leer"}},
                                                {"id": "error", "label": {"en": "Error", "de": "Fehler"}}
                                                ],
        "rq_timeout": 2,
        "rq_ssl_verify": True,
        "rq_user_agent": "uc-intg-requests",
        "rq_fire_and_forget": False,
        "rq_fire_and_forget_mode": "default",
        "rq_fire_and_forget_mode_dropdown_items": [
                                                {"id": "default", "label": {"en": "Only timeouts and connection errors", "de": "Nur Timeouts und Verbindungsfehler"}},
                                                {"id": "4xx", "label": {"en": "Include 4xx codes", "de": "4xx Codes mit einschließen"}},
                                                {"id": "5xx", "label": {"en": "Include 5xx codes", "de": "5xx Codes mit einschließen"}},
                                                {"id": "4xx_5xx", "label": {"en": "Include 4xx & 5xx", "de": "4xx & 5xx Codes mit einschließen"}}
                                                ],
        "rq_response_regex": "",
        "rq_response_nomatch_option": "full",
        "id-rq-sensor": "http-response",
        "name-rq-sensor": {
                        "en": "HTTP Request Response",
                        "de": "HTTP Anfrage-Antwort"
                        },
        "id-tcp-text-sensor": "tcp-text-response",
        "name-tcp-text-sensor": {
                        "en": "Text over TCP Response",
                        "de": "Text über TCP Antwort"
                        },
        "id-get": "http-get",
        "name-get": "HTTP Get",
        "id-post": "http-post",
        "name-post": "HTTP Post",
        "id-patch": "http-patch",
        "name-patch": "HTTP Patch",
        "id-put": "http-put",
        "name-put": "HTTP Put",
        "id-delete": "http-delete",
        "name-delete": "HTTP Delete",
        "id-head": "http-head",
        "name-head": "HTTP Head",
        "id-wol": "wol",
        "name-wol": "Wake on LAN",
        "id-tcp-text": "tcp-text",
        "name-tcp-text": {
                        "en": "Text over TCP",
                        "de": "Text über TCP"
                        }
    }
    __setters = ["standby", "setup_complete", "setup_reconfigure", "tcp_text_timeout", "tcp_text_response_wait", "tcp_text_terminator", \
                "tcp_text_response_regex", "tcp_text_response_nomatch_option", "rq_timeout", "rq_user_agent", "rq_ssl_verify", \
                "rq_fire_and_forget", "rq_fire_and_forget_mode", "rq_response_regex", "rq_response_nomatch_option", "custom_entities", "custom_entities_set", \
                "custom_entities_title_case_select_options", "bundle_mode", "cfg_path", "yaml_path", "setup_step"]
    #Skip runtime only related values in config file
    __storers = ["setup_complete", "tcp_text_timeout", "tcp_text_response_wait", "tcp_text_terminator", \
                "tcp_text_response_regex", "tcp_text_response_nomatch_option", "rq_timeout", "rq_user_agent", "rq_ssl_verify", "rq_fire_and_forget", \
                "rq_fire_and_forget_mode", "rq_response_regex", "rq_response_nomatch_option", "custom_entities", "custom_entities_set", \
                "custom_entities_title_case_select_options"]

    all_cmds = ["get", "post", "patch", "put", "delete", "head", "wol", "tcp-text"]
    rq_ids = [__conf["id-rq-sensor"], __conf["id-get"], __conf["id-post"], __conf["id-patch"], __conf["id-put"], __conf["id-delete"], __conf["id-head"]]
    rq_names = [__conf["name-rq-sensor"], __conf["name-get"], __conf["name-post"], __conf["name-patch"], __conf["name-put"], __conf["name-delete"], __conf["name-head"]]

    @staticmethod
    def get(key, python_dict: bool = False):
        """Get the value from the specified key in __conf as string or dict from _custom_entities that can also be returned as a string"""
        if python_dict:
            if key == "custom_entities":
                yaml_path = Setup.__conf["yaml_path"]
                try:
                    mtime = os.path.getmtime(yaml_path)
                except Exception:
                    # Fallback to direct read if stat fails
                    mtime = None

                # Use cache if file hasn't changed to improve performance
                if mtime is not None and Setup._custom_entities_cache is not None and Setup._custom_entities_cache_mtime == mtime:
                    raw = Setup._custom_entities_cache
                else:
                    with open(yaml_path, "r", encoding="utf-8") as f:
                        raw = safe_load(f)
                    if mtime is not None:
                        Setup._custom_entities_cache = raw
                        Setup._custom_entities_cache_mtime = mtime

                # Work on a shallow copy to avoid mutating the cache when popping _vars
                if isinstance(raw, dict):
                    raw_copy = raw.copy()
                    variables = raw_copy.pop("_vars", {})
                else:
                    raw_copy = raw
                    variables = {}

                if variables:
                    _LOG.debug("Getting variables from _vars block in custom entities yaml configuration")

                return substitute_yaml_vars(raw_copy, variables)
            raise ValueError(key + " can not only be returned as a string")
        if key == "custom_entities":
            yaml_path = Setup.__conf["yaml_path"]
            with open(yaml_path, "r", encoding="utf-8") as f:
                return f.read()
        if Setup.__conf[key] == "" and key not in ("rq_response_regex", "tcp_text_response_regex"):
            raise ValueError("Got empty value for " + key + " from config storage")
        return Setup.__conf[key]

    @staticmethod
    def set(key, value):
        """Save a value for the specified key into the config or custom entities runtime storage and store some of them into a json or custom entities in a yaml config file.
        Saving and storing setup_complete flag during reconfiguration will be ignored as well as storing values that have not been changed from the default"""

        if key in Setup.__setters:
            if Setup.__conf["setup_reconfigure"] is True and key == "setup_complete":
                _LOG.debug("Ignore saving and storing setup_complete flag during reconfiguration")

            else:
                skip_store = False
                if key == "custom_entities":
                    if key in Setup.__storers and value == Setup._custom_entities:
                        skip_store = True
                        _LOG.debug("Skip storing " + key + " into yaml file as it has not been changed from the previous config")
                    else:
                        try:
                            validated_custom_entities_dict = validate_yaml(value)
                        except Exception as e:
                            raise Exception(str(e)) from e
                        Setup._custom_entities = validated_custom_entities_dict
                        _LOG.debug("Saved custom entities as Python dict into custom entities runtime storage")
                        # Use validated configuration dict for storing it in the yaml file
                        value = validated_custom_entities_dict

                else:
                    if key in Setup.__storers and value == Setup.__conf[key]:
                        skip_store = True
                        _LOG.debug("Skip storing " + key + ": " + str(value) + " into config file as it has not been changed \
from the default value of " + str(Setup.__conf[key]))
                    Setup.__conf[key] = value
                    _LOG.debug("Saved " + key + ": " + str(value) + " into config runtime storage")

                #Store key/value pair in json config file and custom_entities in yaml file
                if skip_store is False:
                    if key in Setup.__storers:
                        if key == "custom_entities":
                            yaml_path = Setup.__conf["yaml_path"]
                            try:
                                with open(yaml_path, "w", encoding="utf-8") as f:
                                    # Preserve the original YAML text when it was provided as a string.
                                    if isinstance(value, str):
                                        f.write(value)
                                    else:
                                        # Leave the keys order as in the dict with sort_keys=False which is True by default
                                        f.write(dump(value, allow_unicode=True, sort_keys=False))
                                _LOG.debug("Stored custom entities configurations as YAML string into " + yaml_path)
                                # Update cache to match the just-written file
                                try:
                                    Setup._custom_entities_cache = Setup._custom_entities
                                    Setup._custom_entities_cache_mtime = os.path.getmtime(yaml_path)
                                except Exception:
                                    pass
                            except Exception as e:
                                raise Exception("Error while storing custom entities to " + yaml_path + ": " + str(e)) from e
                        else:
                            jsondata = {key: value}
                            if os.path.isfile(Setup.__conf["cfg_path"]):
                                try:
                                    with open(Setup.__conf["cfg_path"], "r+", encoding="utf-8") as f:
                                        l = json.load(f)
                                        l.update(jsondata)
                                        f.seek(0)
                                        f.truncate() #Needed when the new value has less characters than the old value (e.g. false to true or 11 to 5 seconds timeout)
                                        json.dump(l, f)
                                        _LOG.debug("Stored " + key + ": " + str(value) + " into " + Setup.__conf["cfg_path"])
                                except OSError as o:
                                    raise Exception(o) from o
                                except Exception as e:
                                    raise Exception("Error while storing " + key + ": " + str(value) + " into " + Setup.__conf["cfg_path"]) from e

                            #Create config file first if it doesn't exists yet
                            else:
                                try:
                                    with open(Setup.__conf["cfg_path"], "w", encoding="utf-8") as f:
                                        json.dump(jsondata, f)
                                    _LOG.debug("Created " + Setup.__conf["cfg_path"] + " and stored " + key + ": " + str(value) + " in it")
                                except OSError as o:
                                    raise Exception(o) from o
                                except Exception as e:
                                    raise Exception("Error while storing " + key + ": " + str(value) + " into " + Setup.__conf["cfg_path"]) from e

                    else:
                        _LOG.debug(key + " not found in __storers because it should not be stored in the config file")

        else:
            raise NameError(key + " not found in __setters because it should not be changed")

    @staticmethod
    def load():
        """Load all variables from the config json file into the runtime storage and load custom_entities yaml as string"""
        if os.path.isfile(Setup.__conf["cfg_path"]):

            try:
                with open(Setup.__conf["cfg_path"], "r", encoding="utf-8") as f:
                    configfile = json.load(f)
            except Exception as e:
                raise OSError("Error while reading " + Setup.__conf["cfg_path"]) from e
            if configfile == "":
                raise OSError("Error in " + Setup.__conf["cfg_path"] + ". No data")

            Setup.__conf["setup_complete"] = configfile["setup_complete"]
            _LOG.debug("Loaded setup_complete: " + str(configfile["setup_complete"]) + " into runtime storage from " + Setup.__conf["cfg_path"])

            if not Setup.__conf["setup_complete"]:
                _LOG.warning("The setup was not completed the last time. Please restart the setup process")
            else:
                if "tcp_text_timeout" in configfile:
                    Setup.__conf["tcp_text_timeout"] = configfile["tcp_text_timeout"]
                    _LOG.info("Loaded custom text over tcp timeout of " + str(configfile["tcp_text_timeout"]) + " seconds \
into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading custom text over tcp timeout as it has not been changed during setup. \
The Default value of " + str(Setup.get("tcp_text_timeout")) + " seconds will be used")

                if "tcp_text_response_wait" in configfile:
                    Setup.__conf["tcp_text_response_wait"] = configfile["tcp_text_response_wait"]
                    _LOG.info("Loaded custom text over tcp wait for response " + str(configfile["tcp_text_response_wait"]) + " flag \
into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading custom text over tcp response wait flag as it has not been changed during setup. \
The Default value of " + str(Setup.get("tcp_text_response_wait")) + " will be used")

                if "tcp_text_terminator" in configfile:
                    Setup.__conf["tcp_text_terminator"] = configfile["tcp_text_terminator"]
                    _LOG.info("Loaded custom text over tcp command terminator " + repr(configfile["tcp_text_terminator"]) + " \
into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading custom text over tcp command terminator as it has not been changed during setup. \
The Default value of " + repr(Setup.get("tcp_text_terminator")) + " will be used")

                if "tcp_text_response_regex" in configfile:
                    Setup.__conf["tcp_text_response_regex"] = configfile["tcp_text_response_regex"]
                    _LOG.info("Loaded tcp_text_response_regex: " + str(configfile["tcp_text_response_regex"]) + " flag into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("No regular expression has not been set during setup. The complete http request response will be sent to the http request response sensor")

                if "rq_user_agent" in configfile:
                    Setup.__conf["rq_user_agent"] = configfile["rq_user_agent"]
                    _LOG.info("Loaded custom http requests user agent " + str(configfile["rq_user_agent"]) + " into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading custom http requests user agent as it has not been changed during setup. \
The Default user agent " + str(Setup.get("rq_user_agent")) + " will be used")

                if "rq_timeout" in configfile:
                    Setup.__conf["rq_timeout"] = configfile["rq_timeout"]
                    _LOG.info("Loaded custom http requests timeout of " + str(configfile["rq_timeout"]) + " seconds into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading custom http requests timeout as it has not been changed during setup. \
The Default value of " + str(Setup.get("rq_timeout")) + " seconds will be used")

                if "rq_ssl_verify" in configfile:
                    Setup.__conf["rq_ssl_verify"] = configfile["rq_ssl_verify"]
                    _LOG.info("Loaded custom http ssl verification: " + str(configfile["rq_ssl_verify"]) + " into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading http ssl verification flag as it has not been changed during setup. \
The Default value " + str(Setup.get("rq_ssl_verify")) + " will be used")

                if "rq_fire_and_forget" in configfile:
                    Setup.__conf["rq_fire_and_forget"] = configfile["rq_fire_and_forget"]
                    _LOG.info("Loaded custom fire_and_forget: " + str(configfile["rq_fire_and_forget"]) + " flag into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading fire_and_forget as it has not been changed during setup. \
The Default value " + str(Setup.get("rq_fire_and_forget")) + " will be used")

                if "rq_fire_and_forget_mode" in configfile:
                    Setup.__conf["rq_fire_and_forget_mode"] = configfile["rq_fire_and_forget_mode"]
                    _LOG.info("Loaded custom fire_and_forget_mode: " + str(configfile["rq_fire_and_forget_mode"]) + " \
                    flag into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading fire_and_forget_mode as it has not been changed during setup. \
The Default value " + str(Setup.get("rq_fire_and_forget_mode")) + " will be used")

                if "rq_response_regex" in configfile:
                    Setup.__conf["rq_response_regex"] = configfile["rq_response_regex"]
                    _LOG.info("Loaded rq_response_regex: " + str(configfile["rq_response_regex"]) + " flag into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("No regular expression has not been set during setup. The complete http request response will be sent to the http request response sensor")

                if "custom_entities_set" in configfile:
                    Setup.__conf["custom_entities_set"] = configfile["custom_entities_set"]
                    _LOG.info("Loaded custom_entities_set: " + str(configfile["custom_entities_set"]) + " flag into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading custom_entities_set as no custom configuration has been set during setup.")

                if "custom_entities_title_case_select_options" in configfile:
                    Setup.__conf["custom_entities_title_case_select_options"] = configfile["custom_entities_title_case_select_options"]
                    _LOG.info("Loaded custom_entities_title_case_select_options: " + str(configfile["custom_entities_title_case_select_options"]) + \
" flag into runtime storage from " + Setup.__conf["cfg_path"])
                else:
                    _LOG.debug("Skip loading custom_entities_title_case_select_options as no custom configuration has been set during setup.")

        else:
            _LOG.info(Setup.__conf["cfg_path"] + " does not exist (yet). Please start the setup process")

        yaml_path = Setup.__conf["yaml_path"]
        if os.path.isfile(yaml_path):
            try:
                with open(yaml_path, "r", encoding="utf-8") as f:
                    Setup._custom_entities = safe_load(f)
                    # Update cache to match loaded data
                    try:
                        Setup._custom_entities_cache = Setup._custom_entities
                        Setup._custom_entities_cache_mtime = os.path.getmtime(yaml_path)
                    except Exception:
                        pass
                if Setup.__conf["custom_entities_set"] is True:
                    #Only show a log message if custom entities have been configured by the user
                    _LOG.info("Loaded custom entities from " + yaml_path + " as Python dict into runtime storage")
            except Exception as e:
                raise OSError(f"Error while reading {yaml_path}") from e
        else:
            raise OSError(f"{yaml_path} does not exist. Custom entities could not be loaded.")