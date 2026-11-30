import os
import json
import urllib.request
from datetime import date, timedelta
from html import escape
from pathlib import Path

TOKEN = os.environ["GITHUB_TOKEN"]
USERNAME = "Abdiwasic"

def graphql(query, variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({
            "query": query,
            "variables": variables
        }).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "Profile-Analytics"
        }
    )

    with urllib.request.urlopen(request) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError(result["errors"])

    return result["data"]

query = """
query($username: String!) {
  user(login: $username) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

collection = graphql(query, {
    "username": USERNAME
})["user"]["contributionsCollection"]

calendar = collection["contributionCalendar"]

repo_query = """
query($username: String!, $cursor: String) {
  user(login: $username) {
    repositories(
      first: 50
      after: $cursor
      ownerAffiliations: OWNER
      privacy: PUBLIC
      isFork: false
    ) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        stargazerCount
        languages(first: 100) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""

languages = {}
colors = {}
stars = 0
cursor = None

while True:
    repos = graphql(repo_query, {
        "username": USERNAME,
        "cursor": cursor
    })["user"]["repositories"]

    for repo in repos["nodes"]:
        stars += repo["stargazerCount"]

        for item in repo["languages"]["edges"]:
            name = item["node"]["name"]
            languages[name] = languages.get(name, 0) + item["size"]
            colors[name] = item["node"]["color"] or "#8b949e"

    if not repos["pageInfo"]["hasNextPage"]:
        break

    cursor = repos["pageInfo"]["endCursor"]

days = sorted(
    (day for week in calendar["weeks"]
     for day in week["contributionDays"]),
    key=lambda day: day["date"]
)

counts = {
    date.fromisoformat(day["date"]): day["contributionCount"]
    for day in days
}

today = date.today()
longest = running = 0

for day in days:
    if day["contributionCount"] > 0:
        running += 1
        longest = max(longest, running)
    else:
        running = 0

current = 0
day = today

if not counts.get(day, 0):
    day -= timedelta(days=1)

while counts.get(day, 0) > 0:
    current += 1
    day -= timedelta(days=1)

svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'width="800" height="290" viewBox="0 0 800 290">',
    '<rect x="1" y="1" width="798" height="288" '
    'rx="10" fill="#080e0b" stroke="#254a35"/>',
    '<g font-family="monospace">'
]

def text(x, y, value, size=13,
         color="#d4e4da", anchor="start", bold=False):
    svg.append(
        f'<text x="{x}" y="{y}" fill="{color}" '
        f'font-size="{size}" text-anchor="{anchor}" '
        f'font-weight="{"bold" if bold else "normal"}">'
        f'{escape(str(value))}</text>'
    )

def line(x1, y1, x2, y2):
    svg.append(
        f'<path d="M{x1} {y1} L{x2} {y2}" '
        'stroke="#254a35"/>'
    )

text(25, 29, "GITHUB ACTIVITY", 13, "#39ff88", bold=True)
text(775, 29, "DEVELOPER ANALYTICS", 11, "#91a69a", "end")

line(25, 43, 775, 43)
line(400, 58, 400, 170)

text(25, 66, "Statistics", 14, "#39ff88")
text(425, 66, "Most Used Languages", 14, "#39ff88")

stats = [
    ("Commits (last year)", collection["totalCommitContributions"]),
    ("Pull requests (last year)", collection["totalPullRequestContributions"]),
    ("Stars earned", stars),
    ("Issues (last year)", collection["totalIssueContributions"])
]

for i, (label, value) in enumerate(stats):
    y = 90 + i * 23
    text(25, y, label)
    text(370, y, value, anchor="end")

total = sum(languages.values())

top = sorted(
    languages.items(),
    key=lambda item: item[1],
    reverse=True
)[:4]

remaining = total - sum(value for _, value in top)
segments = list(top)

if remaining > 0:
    segments.append(("Other", remaining))
    colors["Other"] = "#8b949e"

x = 425

for name, value in segments:
    width = 350 * value / total if total else 0
    svg.append(
        f'<rect x="{x}" y="79" width="{width}" '
        f'height="7" fill="{colors[name]}"/>'
    )
    x += width

for i, (name, value) in enumerate(top):
    y = 107 + i * 19
    percentage = value / total * 100 if total else 0

    svg.append(
        f'<circle cx="430" cy="{y-4}" r="3" '
        f'fill="{colors[name]}"/>'
    )

    text(441, y, name, 12)
    text(775, y, f"{percentage:.1f}%", 12,
         "#91a69a", "end")

line(25, 184, 775, 184)
line(267, 201, 267, 269)
line(533, 201, 533, 269)

metrics = [
    (calendar["totalContributions"], "CONTRIBUTIONS / YEAR"),
    (current, "CURRENT STREAK"),
    (longest, "LONGEST STREAK / YEAR")
]

for i, (value, label) in enumerate(metrics):
    x = 134 + i * 266

    text(x, 234, value, 29,
         "#39ff88" if i == 1 else "#e6edf3",
         "middle", True)

    text(x, 258, label, 11, "#91a69a", "middle")

svg.append("</g></svg>")

Path("assets").mkdir(exist_ok=True)
Path("assets/analytics.svg").write_text(
    "\n".join(svg),
    encoding="utf-8"
)

print("Analytics SVG generated successfully.")
