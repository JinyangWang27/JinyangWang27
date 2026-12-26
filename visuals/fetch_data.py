"""Collect the numbers and the lunar date used by the README visuals into data/profile.json.

Needs the `gh` CLI (signed in, or GH_TOKEN set). When a source can't be read, its last good values stay in place.
"""

import json
import subprocess
import urllib.request
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from lunar_lite import solar_to_lunar

USER = "JinyangWang27"
OUT = Path(__file__).parent / "data" / "profile.json"


def gh(path: str, **params: str) -> dict:
    """Call the GitHub REST API and return the parsed response."""
    args = [arg for key, value in params.items() for arg in ("-f", f"{key}={value}")]
    result = subprocess.run(["gh", "api", "-X", "GET", path, *args], capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "gh api failed")
    data = json.loads(result.stdout)
    if data.get("incomplete_results"):
        raise RuntimeError(f"GitHub returned incomplete results for {path}")
    return data


def lunar_lite_downloads() -> dict:
    """Return the all-time crates.io downloads of lunar-lite."""
    request = urllib.request.Request(
        "https://crates.io/api/v1/crates/lunar-lite", headers={"User-Agent": "readme-visuals"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return {"lunar_lite_downloads": json.load(response)["crate"]["downloads"]}


def people_context_stars() -> dict:
    """Return the stars of people-context."""
    found = gh("search/repositories", q=f"repo:{USER}/people-context")
    return {"people_context_stars": found["items"][0]["stargazers_count"]}


def main() -> None:
    """Refresh every source that answers, then write the file in one step."""
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    sources: list[Callable[[], dict]] = [lunar_lite_downloads, people_context_stars]
    for source in sources:
        try:
            data |= source()
        except Exception as error:  # any failure means: keep the last good values
            print(f"::warning::{source.__name__} kept its last good values: {error}")
    today = datetime.now(ZoneInfo("Asia/Dubai")).date()
    data |= {"date": today.isoformat(), "lunar_date": solar_to_lunar(today).to_chinese_string()}
    staged = OUT.with_suffix(".tmp")
    staged.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    staged.replace(OUT)


if __name__ == "__main__":
    main()
