#!/usr/bin/env python3
"""Read-only, exact arithmetic audit of an explicitly weighted mean."""
import argparse
import json
import os
import stat
import re
import sys
from fractions import Fraction
from pathlib import Path

MAX_BYTES = 65536
MAX_ITEMS = 256
RATIONAL = re.compile(r"-?(?:0|[1-9][0-9]{0,63})(?:\.[0-9]{1,63}|/[1-9][0-9]{0,63})?", re.ASCII)
CLAIM_RATIONAL = re.compile(r"-?(?:0|[1-9][0-9]{0,65535})(?:\.[0-9]{1,65536}|/[1-9][0-9]{0,65535})?", re.ASCII)
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", re.ASCII)
CLAIMS = ("weighted_sum", "weight_sum", "rounded_average")


def strict_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate object key")
        out[key] = value
    return out


def reject_constant(token):
    raise ValueError(f"non-JSON constant: {token}")


def obj(value, required, optional=()):
    if type(value) is not dict:
        raise ValueError("expected object")
    if set(required) - value.keys() or value.keys() - set(required) - set(optional):
        raise ValueError("missing or unexpected object keys")
    return value


def rational(text, claim=False):
    pattern = CLAIM_RATIONAL if claim else RATIONAL
    if type(text) is not str or len(text) > MAX_BYTES or not pattern.fullmatch(text):
        raise ValueError("expected bounded explicit rational string")
    return Fraction(text)


def format_fixed(number, places):
    scaled = number * 10**places
    n = round(scaled)  # Fraction rounding is exact, ties to even.
    sign = "-" if n < 0 else ""
    digits = str(abs(n)).zfill(places + 1)
    return sign + (digits[:-places] + "." + digits[-places:] if places else digits)


def exact_text(q):
    # Intermediate rational representations may exceed Python's default
    # int-to-string safety threshold even for bounded input. The limit is
    # deliberately raised only in CLI main, not in imported helper calls.
    return str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"


def audit(doc):
    obj(doc, ("schema_version", "items", "decimal_places", "claims"))
    if type(doc["schema_version"]) is not int or doc["schema_version"] != 1:
        raise ValueError("schema_version must equal integer 1")
    places = doc["decimal_places"]
    if type(places) is not int or not 0 <= places <= 12:
        raise ValueError("decimal_places must be an integer in [0,12]")
    items = doc["items"]
    if type(items) is not list or not 1 <= len(items) <= MAX_ITEMS:
        raise ValueError("items must contain 1..256 records")
    seen = set()
    weighted_sum = Fraction()
    weight_sum = Fraction()
    for item in items:
        obj(item, ("id", "value", "weight"))
        label = item["id"]
        if type(label) is not str or not LABEL.fullmatch(label) or label in seen:
            raise ValueError("item id must be unique and match the ASCII id pattern")
        seen.add(label)
        value, weight = rational(item["value"]), rational(item["weight"])
        if weight < 0:
            raise ValueError("weights must be nonnegative")
        weighted_sum += value * weight
        weight_sum += weight
    if weight_sum == 0:
        raise ValueError("at least one weight must be positive")
    claims = obj(doc["claims"], (), CLAIMS)
    rounded = format_fixed(weighted_sum / weight_sum, places)
    expected = {"weighted_sum": exact_text(weighted_sum),
                "weight_sum": exact_text(weight_sum), "rounded_average": rounded}
    checks = {}
    for k in CLAIMS:
        if k not in claims:
            checks[k] = {"status": "REVIEW", "expected": expected[k]}
            continue
        claim = claims[k]
        if k == "rounded_average":
            pattern = r"-?(?:0|[1-9][0-9]{0,128})" + (r"\.[0-9]{" + str(places) + "}" if places else "")
            if type(claim) is not str or not re.fullmatch(pattern, claim, re.ASCII):
                raise ValueError("rounded_average must be fixed decimal text at declared places")
            matches = claim == rounded
        else:
            matches = rational(claim, claim=True) == (weighted_sum if k == "weighted_sum" else weight_sum)
        checks[k] = {"status": "PASS" if matches else "FAIL", "expected": expected[k], "claim": claim}
    statuses = {c["status"] for c in checks.values()}
    return {"status": "FAIL" if "FAIL" in statuses else "REVIEW" if "REVIEW" in statuses else "PASS",
            "item_count": len(items), "decimal_places": places, "rounding": "half-even",
            "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local UTF-8 JSON input file; never overwritten")
    args = parser.parse_args()
    # Worst case denominators of 256 products and a weight sum are bounded
    # by 256*2*64 digits; 70k digits accommodates outputs while retaining a cap.
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(70000)
    try:
        # lstat rejects symlinks and special files before opening; POSIX
        # NOFOLLOW and NONBLOCK plus fstat protect against replacement races.
        if not stat.S_ISREG(args.input.lstat().st_mode):
            raise ValueError("input must be a regular non-symlink file")
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        fd = os.open(args.input, flags)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("input must be a regular file")
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("input exceeds 65536 bytes")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=strict_pairs,
                          parse_constant=reject_constant)
        result = audit(data)
    except (OSError, ValueError, UnicodeError, RecursionError, ZeroDivisionError) as err:
        print(json.dumps({"status": "INVALID", "error": str(err)}, ensure_ascii=True, sort_keys=True))
        return 2
    print(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2))
    return {"PASS": 0, "REVIEW": 3, "FAIL": 1}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
