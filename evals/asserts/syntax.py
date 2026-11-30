"""Code-based grader (replaces validate_json/python/regex in eval/prompt_eval.py).

Passes only if the whole output parses as the expected format, so code fences or
commentary around the answer make it fail, exactly like in the original eval.
"""

import ast
import json
import re


def get_assert(output: str, context: dict) -> dict:
    fmt = context["vars"]["format"]
    text = output.strip()

    try:
        if fmt == "json":
            json.loads(text)
        elif fmt == "python":
            ast.parse(text)
        elif fmt == "regex":
            re.compile(text)
        else:
            return {"pass": False, "score": 0, "reason": f"Unknown format: {fmt}"}
    except (json.JSONDecodeError, SyntaxError, re.error) as e:
        return {"pass": False, "score": 0, "reason": f"Invalid {fmt}: {e}"}

    return {"pass": True, "score": 1, "reason": f"Valid {fmt}"}
