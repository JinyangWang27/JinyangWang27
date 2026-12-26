"""Collect the numbers and the lunar date used by the README visuals into data/profile.json.

Needs the `gh` CLI (signed in, or GH_TOKEN set). When a source can't be read, its last good values stay in place.
"""

import json
import subprocess
import urllib.request
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from lunar_lite import solar_to_lunar

USER = "JinyangWang27"
# Left out of the contributions graphic; keep in step with the search link in README.md.
EXCLUDED = ["Sung-Huang/Calculation-of-commute-fee"]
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


def star_counts(repos: list[str]) -> dict[str, int]:
    """Return the stars of each repository, asking for ten at a time."""
    stars = {}
    for start in range(0, len(repos), 10):
        query = " ".join(f"repo:{repo}" for repo in repos[start : start + 10])
        stars |= {repo["full_name"]: repo["stargazers_count"] for repo in gh("search/repositories", q=query)["items"]}
    return stars


def pull_requests(old: dict) -> dict:
    """Return the merged pull requests in repositories the user doesn't own, by month and by repository."""
    query = " ".join([f"author:{USER} is:pr is:merged is:public -user:{USER}", *(f"-repo:{repo}" for repo in EXCLUDED)])
    found = gh("search/issues", q=query, per_page="100")
    if not found["items"] or found["total_count"] > len(found["items"]):
        raise RuntimeError(f"got {len(found['items'])} of {found['total_count']} pull requests; add paging past 100")
    pulls = [
        (item["pull_request"]["merged_at"][:7], item["repository_url"].split("/repos/")[1]) for item in found["items"]
    ]
    counts, known = Counter(repo for _, repo in pulls), {repo["repo"]: repo["stars"] for repo in old.get("repos", [])}
    stars = known | star_counts(sorted(counts))
    repos = [{"repo": repo, "count": count, "stars": stars.get(repo, 0)} for repo, count in counts.items()]
    return {
        "merged": [{"month": month, "repo": repo} for month, repo in sorted(pulls)],
        "repos": sorted(repos, key=lambda repo: (-repo["stars"], repo["repo"])),
    }


def lunar_lite_downloads(_: dict) -> dict:
    """Return the all-time crates.io downloads of lunar-lite."""
    request = urllib.request.Request(
        "https://crates.io/api/v1/crates/lunar-lite", headers={"User-Agent": "readme-visuals"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return {"lunar_lite_downloads": json.load(response)["crate"]["downloads"]}


def people_context_stars(_: dict) -> dict:
    """Return the stars of people-context."""
    repo = f"{USER}/people-context"
    return {"people_context_stars": star_counts([repo])[repo]}


def main() -> None:
    """Refresh every source that answers, then write the file in one step."""
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    sources: list[Callable[[dict], dict]] = [pull_requests, lunar_lite_downloads, people_context_stars]
    for source in sources:
        try:
            data |= source(data)
        except Exception as error:  # any failure means: keep the last good values
            print(f"::warning::{source.__name__} kept its last good values: {error}")
    today = datetime.now(ZoneInfo("Asia/Dubai")).date()
    data |= {"date": today.isoformat(), "lunar_date": solar_to_lunar(today).to_chinese_string()}
    staged = OUT.with_suffix(".tmp")
    staged.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    staged.replace(OUT)


if __name__ == "__main__":
    main()
