import json
import os
import re
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..", "name-display-app")


def test_layout_tsx_exists_and_non_empty():
    path = os.path.join(ROOT, "app", "layout.tsx")
    assert os.path.isfile(path), f"{path} does not exist"
    assert os.path.getsize(path) > 0, "layout.tsx is empty"


def test_page_tsx_exists_and_non_empty():
    path = os.path.join(ROOT, "app", "page.tsx")
    assert os.path.isfile(path), f"{path} does not exist"
    assert os.path.getsize(path) > 0, "page.tsx is empty"


def test_globals_css_exists():
    path = os.path.join(ROOT, "app", "globals.css")
    assert os.path.isfile(path), f"{path} does not exist"


def test_package_json_has_next_14_plus():
    path = os.path.join(ROOT, "package.json")
    assert os.path.isfile(path), f"{path} does not exist"
    with open(path) as f:
        pkg = json.load(f)
    next_version = pkg.get("dependencies", {}).get("next", "")
    nums = re.findall(r"\d+", next_version)
    assert len(nums) >= 1, f"Cannot parse next version: {next_version}"
    major = int(nums[0])
    assert major >= 14, f"Next.js major version {major} is < 14"
