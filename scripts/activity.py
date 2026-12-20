"""Render the two featured projects' public default-branch activity."""
import json
import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

PROJECTS = {"flow-sentinel": "Flow Sentinel", "hanpyeong": "Hanpyeong"}
KST = timezone(timedelta(hours=9))
DAYS = 14


def get(endpoint):
    headers = {"User-Agent": "jo-seungho-profile"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        # Use the workflow token so scheduled runs stay inside the authenticated rate limit.
        headers["Authorization"] = "Bearer " + token
        headers["Accept"] = "application/vnd.github+json"
    req = Request("https://api.github.com/repos/jo-seungho/" + endpoint, headers=headers)
    with urlopen(req, timeout=20) as res:
        return json.load(res)


def day(commit):
    stamp = commit["commit"]["committer"]["date"]
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(KST).date()


def history(repo, start):
    since = datetime.combine(start, datetime.min.time(), KST).astimezone(timezone.utc)
    query = since.strftime("since=%Y-%m-%dT%H:%M:%SZ&per_page=100")
    counts = Counter()
    for page in range(1, 21):
        batch = get(f"{repo}/commits?{query}&page={page}")
        counts.update(day(c) for c in batch)
        if len(batch) < 100:
            return counts
    raise RuntimeError("Unexpectedly long history. Keeping the last valid snapshot.")


def render():
    heads = {repo: get(repo + "/commits?per_page=1")[0] for repo in PROJECTS}
    end = max(map(day, heads.values()))
    start = end - timedelta(days=DAYS - 1)
    days = [start + timedelta(days=i) for i in range(DAYS)]
    rows = []
    for repo, head in heads.items():
        counts = history(repo, start)
        sha = head["sha"]
        if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", sha):
            raise ValueError("Unexpected Git revision")
        rows.append((PROJECTS[repo], day(head), sha[:7], [counts[d] for d in days]))
    peak = max(max(r[-1]) for r in rows) or 1
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="232" viewBox="0 0 1080 232">',
           '<title>Default branch commits over 14 days ending with the latest project update, KST</title>',
           '<rect width="1080" height="232" rx="22" fill="#0e202e"/>',
           '<g font-family="Arial, Helvetica, sans-serif" fill="#edf6fa">',
           '<text x="36" y="43" font-size="21" font-weight="bold">Project activity</text>',
           f'<text x="1044" y="43" font-size="20" fill="#b7cdd6" text-anchor="end">{start:%d %b %Y} – {end:%d %b %Y}  ·  KST</text>',
           '<path d="M36 62H1044 M36 142H1044" stroke="#2a4353"/>']
    for i, (name, updated, revision, values) in enumerate(rows):
        y = 118 + 80*i
        color = ["#7af1c9", "#a4d2ff"][i]
        total = sum(values)
        svg.extend([
            f'<text x="36" y="{y-7}" font-size="26" font-weight="bold">{name}</text>',
            f'<text x="240" y="{y-8}" font-size="22" fill="{color}">{total} commit{"s" if total != 1 else ""}</text>',
            f'<text x="1044" y="{y-8}" text-anchor="end" font-size="20" fill="#c3d7df">{updated:%d %b %Y}  ·  {revision}</text>'])
        for j, n in enumerate(values):
            height = 4 + round(40*n/peak)
            fill = color if n else "#38505e"
            svg.append(f'<rect x="{406+27*j}" y="{y-height}" width="19" height="{height}" rx="3" fill="{fill}"><title>{days[j]}: {n}</title></rect>')
    return "\n".join(svg + ["</g></svg>", ""])


if __name__ == "__main__":
    Path("assets/activity.svg").write_text(render(), encoding="utf-8")
