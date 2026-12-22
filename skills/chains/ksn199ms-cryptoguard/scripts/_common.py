"""Shared standard-library utilities for cryptographic security skill scripts.

Provides zero-dependency JSON Schema subset validation, safe YAML parsing
(using PyYAML when available with a pure-stdlib fallback), frontmatter
extraction, and deterministic UTC timestamps.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    import yaml as _pyyaml  # type: ignore
except ImportError:  # pragma: no cover - exercised when PyYAML is absent
    _pyyaml = None


REPO_ROOT = Path(__file__).resolve().parent.parent
CRYPTOGUARD_VERSION = "0.4.1"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 Z format."""
    return _dt.datetime.now(tz=_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_datetime(value: str) -> _dt.datetime:
    """Parse an ISO-8601 datetime string (with Z or explicit offset) into aware UTC."""
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = _dt.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise ValueError(f"Datetime missing timezone offset: {value!r}")
    return parsed.astimezone(_dt.timezone.utc)


def load_json(path: Path) -> Any:
    """Load UTF-8 JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    """Write formatted UTF-8 JSON file, creating parent directories if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _strip_yaml_comment(line: str) -> str:
    """Strip inline YAML comments outside single/double quotes."""
    in_single = False
    in_double = False
    escape = False
    for idx, ch in enumerate(line):
        if escape:
            escape = False
            continue
        if ch == "\\" and in_double:
            escape = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _unescape_yaml_double_quoted(inner: str) -> str:
    """Decode YAML double-quoted escape sequences while preserving non-ASCII UTF-8 characters (M-4)."""
    simple_map = {
        "0": "\0",
        "a": "\a",
        "b": "\b",
        "t": "\t",
        "n": "\n",
        "v": "\v",
        "f": "\f",
        "r": "\r",
        "e": "\x1b",
        " ": " ",
        '"': '"',
        "/": "/",
        "\\": "\\",
        "N": "\x85",
        "_": "\xa0",
        "L": "\u2028",
        "P": "\u2029",
    }
    out: list[str] = []
    i = 0
    n = len(inner)
    while i < n:
        ch = inner[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= n:
            raise ValueError("Trailing backslash in YAML double-quoted scalar.")
        esc = inner[i + 1]
        if esc in simple_map:
            out.append(simple_map[esc])
            i += 2
        elif esc == "x":
            hex_part = inner[i + 2 : i + 4]
            if len(hex_part) != 2 or not all(c in "0123456789abcdefABCDEF" for c in hex_part):
                raise ValueError(f"Malformed \\x escape in YAML scalar: {inner[i:i+4]!r}")
            out.append(chr(int(hex_part, 16)))
            i += 4
        elif esc == "u":
            hex_part = inner[i + 2 : i + 6]
            if len(hex_part) != 4 or not all(c in "0123456789abcdefABCDEF" for c in hex_part):
                raise ValueError(f"Malformed \\u escape in YAML scalar: {inner[i:i+6]!r}")
            out.append(chr(int(hex_part, 16)))
            i += 6
        elif esc == "U":
            hex_part = inner[i + 2 : i + 10]
            if len(hex_part) != 8 or not all(c in "0123456789abcdefABCDEF" for c in hex_part):
                raise ValueError(f"Malformed \\U escape in YAML scalar: {inner[i:i+10]!r}")
            out.append(chr(int(hex_part, 16)))
            i += 10
        else:
            raise ValueError(f"Unsupported YAML escape sequence: \\{esc}")
    return "".join(out)


def _parse_yaml_scalar(raw: str) -> Any:
    """Parse scalar YAML literals cleanly using stdlib."""
    text = raw.strip()
    if not text or text in ("~", "null", "Null", "NULL"):
        return None
    if text in ("true", "True", "TRUE"):
        return True
    if text in ("false", "False", "FALSE"):
        return False
    if text == "[]":
        return []
    if text == "{}":
        return {}
    if (text.startswith('"') and text.endswith('"')) or (text.startswith("'") and text.endswith("'")):
        inner = text[1:-1]
        if text.startswith('"'):
            return _unescape_yaml_double_quoted(inner)
        return inner.replace("''", "'")
    if re.fullmatch(r"-?[0-9]+", text):
        return int(text)
    if re.fullmatch(r"-?[0-9]+\.[0-9]+", text):
        return float(text)
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(part) for part in inner.split(",")]
    return text


def _split_yaml_key_value(line: str) -> tuple[str, str]:
    """Split a YAML `key: value` line outside quotes."""
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double:
            if idx + 1 == len(line) or line[idx + 1].isspace():
                return line[:idx].strip().strip("'\""), line[idx + 1 :].strip()
    raise ValueError(f"Invalid YAML mapping entry: {line!r}")


def _parse_yaml_stdlib(text: str) -> Any:
    """Parse a clean subset of YAML (mappings, sequences, block scalars, scalars) with stdlib."""
    raw_lines = text.splitlines()
    tokens: list[tuple[int, str]] = []
    idx = 0
    while idx < len(raw_lines):
        raw_line = raw_lines[idx]
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            idx += 1
            continue
        if raw_line.strip() in ("---", "..."):
            idx += 1
            continue
        cleaned = _strip_yaml_comment(raw_line)
        if not cleaned.strip():
            idx += 1
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        tokens.append((indent, cleaned.strip()))
        idx += 1

    if not tokens:
        return {}

    def read_block_scalar(pos: int, style: str, parent_indent: int) -> tuple[str, int]:
        folded: list[str] = []
        block_indent = parent_indent + 1
        while pos < len(tokens) and tokens[pos][0] >= block_indent:
            folded.append(tokens[pos][1])
            pos += 1
        return ("\n" if style == "|" else " ").join(folded), pos

    def read_mapping_value(pos: int, val_part: str, cur_indent: int) -> tuple[Any, int]:
        if val_part in ("|", ">"):
            return read_block_scalar(pos, val_part, cur_indent)
        if val_part:
            return _parse_yaml_scalar(val_part), pos
        if pos < len(tokens) and tokens[pos][0] > cur_indent:
            return parse_block(pos, cur_indent + 1)
        if pos < len(tokens) and tokens[pos][0] == cur_indent and tokens[pos][1].startswith("- "):
            return parse_block(pos, cur_indent)
        return {}, pos

    def parse_block(pos: int, min_indent: int) -> tuple[Any, int]:
        if pos >= len(tokens):
            return {}, pos
        indent, first = tokens[pos]
        if first.startswith("- ") or first == "-":
            items: list[Any] = []
            while pos < len(tokens):
                cur_indent, cur_text = tokens[pos]
                if cur_indent < min_indent or (cur_indent == indent and not (cur_text.startswith("- ") or cur_text == "-")):
                    break
                if cur_indent > indent:
                    break
                after_dash = cur_text[1:].strip()
                pos += 1
                if not after_dash:
                    val, pos = parse_block(pos, cur_indent + 1)
                    items.append(val)
                elif ":" in after_dash and not after_dash.startswith(("'", '"')):
                    k, v = _split_yaml_key_value(after_dash)
                    item_obj: dict[str, Any] = {}
                    item_obj[k], pos = read_mapping_value(pos, v, cur_indent + 1)
                    while pos < len(tokens) and tokens[pos][0] > cur_indent and not tokens[pos][1].startswith("- "):
                        sub_indent, sub_text = tokens[pos]
                        sk, sv = _split_yaml_key_value(sub_text)
                        pos += 1
                        item_obj[sk], pos = read_mapping_value(pos, sv, sub_indent)
                    items.append(item_obj)
                else:
                    items.append(_parse_yaml_scalar(after_dash))
            return items, pos

        mapping: dict[str, Any] = {}
        while pos < len(tokens):
            cur_indent, cur_text = tokens[pos]
            if cur_indent < min_indent or cur_indent < indent:
                break
            if cur_text.startswith("- "):
                break
            key, val_part = _split_yaml_key_value(cur_text)
            pos += 1
            mapping[key], pos = read_mapping_value(pos, val_part, cur_indent)
        return mapping, pos

    result, _ = parse_block(0, 0)
    return result


def load_yaml_or_json(path: Path) -> Any:
    """Load YAML or JSON safely using PyYAML if available, else stdlib subset parser."""
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    if _pyyaml is not None:
        return _pyyaml.safe_load(text)
    return _parse_yaml_stdlib(text)


def extract_frontmatter(markdown_text: str) -> tuple[dict[str, Any], str]:
    """Extract YAML frontmatter and body from a SKILL.md document."""
    lines = markdown_text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with YAML frontmatter delimiter '---'.")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("SKILL.md frontmatter closing delimiter '---' not found.")
    fm_text = "\n".join(lines[1:end_idx])
    body = "\n".join(lines[end_idx + 1 :])
    parsed = _pyyaml.safe_load(fm_text) if _pyyaml is not None else _parse_yaml_stdlib(fm_text)
    if not isinstance(parsed, dict):
        raise ValueError("SKILL.md frontmatter must parse as a YAML mapping.")
    return parsed, body


_SUPPORTED_SCHEMA_KEYWORDS = {
    "$schema",
    "$id",
    "$comment",
    "title",
    "description",
    "type",
    "required",
    "properties",
    "additionalProperties",
    "items",
    "enum",
    "pattern",
    "minimum",
    "maximum",
    "minLength",
    "maxLength",
    "format",
    "default",
    "examples",
}
_SUPPORTED_FORMATS = {"date-time", "uri"}


def validate_against_schema(data: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate JSON-compatible data against an explicit JSON Schema subset (M-4).

    Rejects unsupported schema keywords and validates format='date-time' and format='uri'.
    """
    errors: list[str] = []
    if not isinstance(schema, dict):
        return [f"{path}: schema node must be a JSON object"]

    for kw in sorted(schema):
        if kw not in _SUPPORTED_SCHEMA_KEYWORDS:
            errors.append(f"{path}: unsupported JSON Schema keyword {kw!r} in stdlib validator")

    expected_type = schema.get("type")
    if expected_type is not None:
        type_ok = False
        if expected_type == "object":
            type_ok = isinstance(data, dict)
        elif expected_type == "array":
            type_ok = isinstance(data, list)
        elif expected_type == "string":
            type_ok = isinstance(data, str)
        elif expected_type == "integer":
            type_ok = isinstance(data, int) and not isinstance(data, bool)
        elif expected_type == "number":
            type_ok = isinstance(data, (int, float)) and not isinstance(data, bool)
        elif expected_type == "boolean":
            type_ok = isinstance(data, bool)
        elif expected_type == "null":
            type_ok = data is None
        if not type_ok:
            errors.append(f"{path}: expected type {expected_type!r}, got {type(data).__name__}")
            return errors

    if "enum" in schema and data not in schema["enum"]:
        errors.append(f"{path}: value {data!r} not in allowed enum {schema['enum']!r}")

    if isinstance(data, str):
        min_len = schema.get("minLength")
        if min_len is not None and len(data) < min_len:
            errors.append(f"{path}: string length {len(data)} < minLength {min_len}")
        max_len = schema.get("maxLength")
        if max_len is not None and len(data) > max_len:
            errors.append(f"{path}: string length {len(data)} > maxLength {max_len}")
        pattern = schema.get("pattern")
        if pattern is not None and re.search(pattern, data) is None:
            errors.append(f"{path}: string {data!r} does not match pattern {pattern!r}")
        fmt = schema.get("format")
        if fmt == "date-time":
            try:
                parse_iso_datetime(data)
            except ValueError as exc:
                errors.append(f"{path}: invalid ISO-8601 date-time ({exc})")
        elif fmt == "uri":
            parsed_uri = urlparse(data)
            if not parsed_uri.scheme or (not parsed_uri.netloc and not parsed_uri.path):
                errors.append(f"{path}: invalid URI {data!r}")
        elif fmt is not None and fmt not in _SUPPORTED_FORMATS:
            errors.append(f"{path}: unsupported string format {fmt!r}")

    if isinstance(data, (int, float)) and not isinstance(data, bool):
        if "minimum" in schema and data < schema["minimum"]:
            errors.append(f"{path}: value {data} < minimum {schema['minimum']}")
        if "maximum" in schema and data > schema["maximum"]:
            errors.append(f"{path}: value {data} > maximum {schema['maximum']}")

    if isinstance(data, dict):
        for req_key in schema.get("required", []):
            if req_key not in data:
                errors.append(f"{path}: missing required property {req_key!r}")
        props = schema.get("properties", {})
        for key, value in data.items():
            if key in props:
                errors.extend(validate_against_schema(value, props[key], f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: unexpected property {key!r}")

    if isinstance(data, list) and "items" in schema:
        item_schema = schema["items"]
        for idx, item in enumerate(data):
            errors.extend(validate_against_schema(item, item_schema, f"{path}[{idx}]"))

    return errors
