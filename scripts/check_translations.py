"""
Check that en.json, hi.json and mr.json contain exactly the same keys,
and that every t('...') key used in templates/Python exists.

Run:  python scripts/check_translations.py
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRANSLATIONS = ROOT / "frontend" / "translations"
LANGUAGES = ["en", "hi", "mr"]
KEY_PATTERN = re.compile(r"""\bt\(\s*['"]([a-z_]+\.[a-z0-9_]+)['"]""")


def load_keys(language):
    with open(TRANSLATIONS / f"{language}.json", encoding="utf-8") as handle:
        return set(json.load(handle))


def used_keys():
    files = list((ROOT / "frontend" / "templates").rglob("*.html")) + list((ROOT / "backend" / "pawcare").rglob("*.py"))
    found = set()
    for path in files:
        found |= set(KEY_PATTERN.findall(path.read_text(encoding="utf-8")))
    return found


def find_problems():
    problems = []
    english = load_keys("en")
    for language in LANGUAGES[1:]:
        keys = load_keys(language)
        problems += [f"{language}.json is missing '{key}'" for key in sorted(english - keys)]
        problems += [f"{language}.json has extra key '{key}'" for key in sorted(keys - english)]
    problems += [f"key '{key}' is used in code but missing in en.json" for key in sorted(used_keys() - english)]
    return problems


if __name__ == "__main__":
    issues = find_problems()
    print("\n".join(issues) if issues else f"OK - all {len(LANGUAGES)} translation files have the same {len(load_keys('en'))} keys.")
    sys.exit(1 if issues else 0)
