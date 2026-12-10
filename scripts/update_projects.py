#!/usr/bin/env python3
"""Regenerate projects.json: LSaiko's substantial public repos that are not
already listed in curated.json. Standard library only.

Env:
  GITHUB_TOKEN    optional; raises the API rate limit (public data only is read)
  GITHUB_API_URL  optional API base (default https://api.github.com); used for tests
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USER = "LSaiko"
SELF_REPO = "lsaiko.github.io"
API = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
ROOT = Path(__file__).resolve().parent.parent
MIN_README = 500
MIN_COMMITS = 5
MAX_TAGS = 4
DESC_MAX = 200
LANG_KEYS = {"Python": "py", "TypeScript": "ts", "HTML": "html"}


def request(path, accept="application/vnd.github+json"):
    url = path if path.startswith("http") else API + path
    headers = {"Accept": accept, "User-Agent": "lsaiko-site-updater",
               "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30)


def get_json(path):
    with request(path) as r:
        return json.load(r), r.headers


def list_repos():
    repos, page = [], 1
    while True:
        batch, _ = get_json(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(batch)
        if len(batch) < 100:
            return repos
        page += 1


def readme_text(name):
    try:
        with request(f"/repos/{USER}/{name}/readme", accept="application/vnd.github.raw") as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ""
        raise


def commit_count(name):
    try:
        data, headers = get_json(f"/repos/{USER}/{name}/commits?per_page=1")
    except urllib.error.HTTPError as e:
        if e.code == 409:  # empty repository
            return 0
        raise
    m = re.search(r'[?&]page=(\d+)>;\s*rel="last"', headers.get("Link") or "")
    return int(m.group(1)) if m else len(data)


def clean_inline(text):
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)           # images / badges
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)         # links -> text
    text = re.sub(r"<[^>]+>", " ", text)                         # html tags
    text = re.sub(r"[`*_~]+", "", text)                          # emphasis / code marks
    text = re.sub(r"https?://\S+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def sanitize(text, limit=DESC_MAX):
    text = clean_inline(text)
    text = "".join(c for c in text if c.isprintable())
    if len(text) > limit:
        cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:-")
        text = cut + "…"
    return text


def first_paragraph(readme):
    text = re.sub(r"```.*?```", "", readme, flags=re.S)
    for block in re.split(r"\n\s*\n", text):
        lines = [l for l in block.splitlines() if not re.match(r"\s*(#|[-*+>|]|\d+\.|={3,}|-{3,})", l)]
        cleaned = clean_inline(" ".join(lines))
        if len(cleaned) >= 30 and re.search(r"[A-Za-z]{3}", cleaned):
            return sanitize(cleaned)
    return ""


def curated_names():
    path = ROOT / "curated.json"
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {r["name"].lower() for group in data.values() for r in group}


def build():
    curated = curated_names()
    out = []
    for r in list_repos():
        name = r["name"]
        if (r.get("private") or r.get("visibility", "public") != "public" or r.get("fork")
                or r.get("archived") or name.lower() == SELF_REPO):
            continue
        if name.lower() in curated:
            continue
        topics = [t for t in (r.get("topics") or []) if isinstance(t, str)]
        description = (r.get("description") or "").strip()
        if not (description or topics):
            continue
        readme = readme_text(name)
        if len(readme) < MIN_README or commit_count(name) < MIN_COMMITS:
            continue
        language = r.get("language") or ""
        desc = sanitize(description) if description else first_paragraph(readme)
        tags = [sanitize(t, 30) for t in topics[:MAX_TAGS]] or ([language] if language else [])
        out.append({
            "name": name,
            "href": f"https://github.com/{USER}/{name}",
            "lang": LANG_KEYS.get(language, "other"),
            "language": language,
            "desc": desc,
            "tags": tags,
            "pushed_at": r.get("pushed_at") or "",
            "stars": int(r.get("stargazers_count") or 0),
        })
    out.sort(key=lambda x: x["pushed_at"], reverse=True)
    return out


def main():
    try:
        repos = build()
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"error: GitHub API request failed: {e}", file=sys.stderr)
        return 1  # leave projects.json untouched
    target = ROOT / "projects.json"
    if target.exists():
        try:
            old = json.loads(target.read_text(encoding="utf-8"))
            if old.get("repos") == repos:
                print(f"No changes ({len(repos)} recent repos).")
                return 0
        except ValueError:
            pass
    payload = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "repos": repos}
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote projects.json with {len(repos)} recent repos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
