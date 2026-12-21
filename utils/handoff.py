#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Typed handoff between agents: validate a message against a tiny JSON-schema subset.

Subset (strict): every node needs a "type" (object/string/integer/number/boolean/array);
keywords: required, enum, const, maxLength, minLength, pattern, properties, items,
additionalProperties, format, description, title. Objects DENY extra properties unless the
schema says "additionalProperties": true explicitly. Arrays need "items". An unknown schema
keyword (oneOf, anyOf, minimum ...) or a keyword on the wrong type raises ValueError: the
validator never silently ignores a rule. Extra marker "format": "freetext" on a string
field means "prose from another agent": it must have a maxLength, and sanitize() returns it as
{"untrusted": "<text>"} so a reader never mistakes it for an instruction. With
isolate_source (CLI: --isolate) the value is the full utils/isolate.py envelope instead
(preamble, delimiters, forged delimiters defanged); the default stays the bare label.

  validate(message, schema) -> (ok, errors)
  sanitize(message, schema) -> message copy with free-text fields wrapped (call after validate)
  accept(message, schema)   -> (ok, errors, wrapped_or_None)

Ids and enums are safe because they must match a pattern or a fixed list; an injection string
fails there. Free text cannot be made safe by schema, so it is capped and labelled.
Called by: any agent-to-agent step before it reads a message; tests/test_safety_core.py.
Stdlib only.

---
type: code
kind: lib
purpose: Typed handoff between agents: validate a message against a small JSON-schema subset
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/lib]
---
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from isolate import isolate  # noqa: E402

TYPES = {"object": dict, "string": str, "array": list, "boolean": bool,
         "integer": int, "number": (int, float)}


def _type_ok(v: Any, t: str) -> bool:
    if t in ("integer", "number") and isinstance(v, bool):
        return False
    return isinstance(v, TYPES.get(t, ()))


ANNOTATIONS = {"description", "title", "format"}
STRING_ONLY = {"maxLength", "minLength", "pattern"}
OBJECT_ONLY = {"properties", "required", "additionalProperties"}
ALLOWED = ANNOTATIONS | STRING_ONLY | OBJECT_ONLY | {"type", "enum", "const", "items"}


def _same(a: Any, b: Any) -> bool:
    return type(a) is type(b) and a == b  # True != 1


def check_schema(s: Any, path: str = "$") -> None:
    """Raise ValueError unless the schema is inside the supported subset (whole tree)."""
    if not isinstance(s, dict):
        raise ValueError(f"{path}: schema node must be an object")
    t = s.get("type")
    if not isinstance(t, str) or t not in TYPES:
        raise ValueError(f"{path}: schema node needs a supported type, got {t!r}")
    for k in s:
        if k not in ALLOWED:
            raise ValueError(f"{path}: unsupported schema keyword {k!r}")
    if t != "string" and (STRING_ONLY & set(s) or s.get("format") == "freetext"):
        raise ValueError(f"{path}: string keyword on a {t} node")
    if t != "object" and OBJECT_ONLY & set(s):
        raise ValueError(f"{path}: object keyword on a {t} node")
    if "items" in s and t != "array":
        raise ValueError(f"{path}: items on a {t} node")
    if "additionalProperties" in s and not isinstance(s["additionalProperties"], bool):
        raise ValueError(f"{path}: additionalProperties must be true or false")
    if "enum" in s and not isinstance(s["enum"], list):
        raise ValueError(f"{path}: enum must be a list")
    for k in ("maxLength", "minLength"):
        if k in s and (not isinstance(s[k], int) or isinstance(s[k], bool) or s[k] < 0):
            raise ValueError(f"{path}: {k} must be a non-negative integer, got {s[k]!r}")
    if "pattern" in s:
        if not isinstance(s["pattern"], str):
            raise ValueError(f"{path}: pattern must be a string")
        try:
            re.compile(s["pattern"])
        except re.error as e:
            raise ValueError(f"{path}: invalid pattern {s['pattern']!r}: {e}") from None
    req = s.get("required", [])
    if isinstance(req, list) and not all(isinstance(x, str) for x in req):
        raise ValueError(f"{path}: required entries must be strings")
    if t == "array":
        if "items" not in s:
            raise ValueError(f"{path}: array node needs items")
        check_schema(s["items"], f"{path}[]")
    if t == "object":
        props = s.get("properties", {})
        if not isinstance(props, dict) or not isinstance(s.get("required", []), list):
            raise ValueError(f"{path}: bad properties/required")
        for k, sub in props.items():
            check_schema(sub, f"{path}.{k}")


def _walk(v: Any, s: Dict[str, Any], path: str, errs: List[str], wrap: bool) -> Any:
    t = s["type"]
    if not _type_ok(v, t):
        errs.append(f"{path}: expected {t}")
        return v
    if "enum" in s and not any(_same(v, x) for x in s["enum"]):
        errs.append(f"{path}: not one of the allowed values")
    if "const" in s and not _same(v, s["const"]):
        errs.append(f"{path}: does not equal the required constant")
    if isinstance(v, str):
        if "maxLength" in s and len(v) > s["maxLength"]:
            errs.append(f"{path}: longer than {s['maxLength']}")
        if "minLength" in s and len(v) < s["minLength"]:
            errs.append(f"{path}: shorter than {s['minLength']}")
        if s.get("format") == "freetext" and "maxLength" not in s:
            errs.append(f"{path}: freetext field needs maxLength in the schema")
        if "pattern" in s and not re.fullmatch(s["pattern"], v):
            errs.append(f"{path}: does not match the required pattern")
        if s.get("format") == "freetext":
            if not wrap:
                return v
            text = v[: s.get("maxLength", 0)]
            if isinstance(wrap, str):  # opt-in: full isolate() envelope instead of the bare label
                return {"untrusted": isolate(text, f"{wrap} {path}")}
            return {"untrusted": text}
    elif isinstance(v, dict):
        props = s.get("properties", {})
        for k in s.get("required", []):
            if k not in v:
                errs.append(f"{path}.{k}: required")
        out = {}
        for k, val in v.items():
            if k in props:
                out[k] = _walk(val, props[k], f"{path}.{k}", errs, wrap)
            elif s.get("additionalProperties") is True:
                out[k] = val  # explicitly allowed by the schema; passed through raw
            else:
                errs.append(f"{path}.{k}: not allowed")
        return out
    elif isinstance(v, list):
        return [_walk(x, s["items"], f"{path}[{i}]", errs, wrap) for i, x in enumerate(v)]
    return v


def validate(message: Any, schema: Dict[str, Any]) -> Tuple[bool, List[str]]:
    check_schema(schema)
    errs: List[str] = []
    _walk(message, schema, "$", errs, False)
    return not errs, errs


def sanitize(message: Any, schema: Dict[str, Any], isolate_source: Optional[str] = None) -> Any:
    """Wrap free-text fields. With isolate_source set, each value is a utils/isolate.py envelope."""
    check_schema(schema)
    return _walk(message, schema, "$", [], isolate_source or True)


def accept(message: Any, schema: Dict[str, Any], isolate_source: Optional[str] = None):
    ok, errs = validate(message, schema)
    return ok, errs, (sanitize(message, schema, isolate_source) if ok else None)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    src = None
    if a[:1] == ["--isolate"]:  # free text comes back as a full isolate() envelope
        src, a = "handoff", a[1:]
    if len(a) != 2:
        print("usage: python3 utils/handoff.py [--isolate] MESSAGE.json SCHEMA.json")
        return 2
    msg, sch = (json.load(open(p, encoding="utf-8")) for p in a)
    ok, errs, wrapped = accept(msg, sch, src)
    print(json.dumps({"ok": ok, "errors": errs, "message": wrapped}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
