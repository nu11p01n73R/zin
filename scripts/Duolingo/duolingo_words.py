#!/usr/bin/env python3
"""Download the words you have learned on Duolingo (Dutch course) as a CSV.

The CSV has the same shape as the Anki export (words.csv): no header,
column 1 Dutch, column 2 English.

Setup:
    cp scripts/Duolingo/config.json.example scripts/Duolingo/config.json

Fill in config.json (it is gitignored, so it is never committed):
    cookie         value of the Cookie request header
    authorization  value of the Authorization header ("Bearer " is optional)
    user_id        your Duolingo user id (digits only)
    body           the request body: the JSON object after --data-raw,
                   with lastTotalLexemeCount and progressedSkills
The script checks config.json before it sends any request, and stops if
a key is missing, empty or of the wrong type.
Copy the headers from your browser's dev tools (Network tab, the request
to "learned-lexemes"). The body is sent unchanged for every page; only
startIndex in the URL changes.

Usage:
    python3 scripts/Duolingo/duolingo_words.py [-o duolingo.csv] [--config PATH]

Only the Python standard library is used.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

URL = (
    "https://www.duolingo.com/2017-06-30/users/{user_id}/courses/nl-NL/en/"
    "learned-lexemes?limit={limit}&sortBy=LEARNED_DATE&startIndex={start}"
)
PAGE_SIZE = 50
DEFAULT_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def fetch_page(user_id, start, cookie, token, body):
    url = URL.format(user_id=user_id, limit=PAGE_SIZE, start=start)
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Content-Type": "application/json; charset=UTF-8",
            "Accept": "application/json; charset=UTF-8",
            "Authorization": f"Bearer {token}",
            "Cookie": cookie,
            "Origin": "https://www.duolingo.com",
            "Referer": "https://www.duolingo.com/practice-hub/words",
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "Mozilla/5.0 (compatible; zin-word-export)",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_all(user_id, cookie, token, body):
    lexemes, start, total = [], 0, 0
    while start is not None:
        page = fetch_page(user_id, start, cookie, token, body)
        lexemes.extend(page.get("learnedLexemes", []))
        pagination = page.get("pagination", {})
        total = pagination.get("totalLexemes", total)
        nxt = pagination.get("nextStartIndex")
        # Stop on the last page, or if the server would not move forward.
        start = nxt if nxt is not None and nxt > start and nxt < total else None
        print(f"  {len(lexemes)}/{total} words", file=sys.stderr)
    return lexemes


def clean_translations(translations, limit):
    """Drop possessives like "sister's" or "kim's" and keep the first few."""
    out = []
    for t in translations:
        t = t.strip()
        if not t or t.endswith("'s") or t.endswith("'") or t in out:
            continue
        out.append(t)
    return ", ".join(out[:limit])


def to_rows(lexemes, limit):
    rows, seen = [], set()
    for lex in lexemes:
        dutch = lex.get("text", "").strip()
        english = clean_translations(lex.get("translations", []), limit)
        if dutch and english and dutch.lower() not in seen:
            seen.add(dutch.lower())
            rows.append((dutch, english))
    return rows


def write_csv(rows, path):
    """Quote like the Anki export: only values with a space, comma or quote."""

    def field(value):
        if any(c in value for c in ' ,"'):
            return '"' + value.replace('"', '""') + '"'
        return value

    with open(path, "w", encoding="utf-8", newline="") as f:
        for dutch, english in rows:
            f.write(f"{field(dutch)},{field(english)}\n")


def load_config(path):
    """Read and check config.json. Return (cookie, token, user_id, body) or exit."""
    try:
        with open(path, encoding="utf-8") as f:
            config = json.load(f)
    except FileNotFoundError:
        sys.exit(f"No config at {path}. Copy config.json.example to config.json and fill it in.")
    except json.JSONDecodeError as e:
        sys.exit(f"{path} is not valid JSON: {e}")
    if not isinstance(config, dict):
        sys.exit(f"{path} must hold a JSON object with cookie, authorization, user_id and body")

    errors = []
    values = {}
    for key in ("cookie", "authorization", "user_id"):
        value = config.get(key)
        if key == "user_id" and isinstance(value, int) and not isinstance(value, bool):
            value = str(value)
        if value is None:
            errors.append(f"{key} is missing")
        elif not isinstance(value, str):
            errors.append(f"{key} must be a string")
        elif not value.strip():
            errors.append(f"{key} is empty")
        else:
            values[key] = value.strip()

    token = values.get("authorization", "")
    if token.lower() == "bearer" or token.lower().startswith("bearer "):
        token = token[6:].strip()
        if not token:
            errors.append("authorization has no token after 'Bearer'")
    if "user_id" in values and not values["user_id"].isdigit():
        errors.append("user_id must contain digits only")

    body = config.get("body")
    if body is None:
        errors.append("body is missing")
    elif not isinstance(body, dict):
        errors.append("body must be a JSON object (the request body after --data-raw)")
    elif not isinstance(body.get("progressedSkills"), list):
        errors.append("body needs progressedSkills (a list), copied from the browser request")
    if errors:
        sys.exit(f"{path} is not filled in correctly:\n  - " + "\n  - ".join(errors))

    return values["cookie"], token, values["user_id"], body


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("-o", "--output", default="duolingo.csv", help="CSV path (default: duolingo.csv)")
    p.add_argument("--config", default=DEFAULT_CONFIG,
                   help="JSON file with cookie, authorization, user_id and body "
                        "(default: config.json next to this script)")
    p.add_argument("--max-translations", type=int, default=3,
                   help="English meanings kept per word (default: 3)")
    args = p.parse_args()

    # Check the config before anything is sent.
    cookie, token, user_id, body = load_config(args.config)

    try:
        lexemes = fetch_all(user_id, cookie, token, body)
    except urllib.error.HTTPError as e:
        sys.exit(f"Duolingo answered {e.code} {e.reason}. Are the cookie and token fresh?")

    rows = to_rows(lexemes, args.max_translations)
    write_csv(rows, args.output)
    print(f"Wrote {len(rows)} words to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
