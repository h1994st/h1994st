"""Read repositories, stars, languages, and streaks from the GitHub GraphQL API."""

import json
import urllib.request
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

API = "https://api.github.com/graphql"
EVENTS = "https://api.github.com/users/{login}/events/public?per_page=100&page={page}"
TIMEOUT_S = 20
MIN_SHARE = 0.005  # the smallest share that rounds to 1 % in the legend

_REPO_FIELDS = """
  nameWithOwner isFork isArchived isPrivate pushedAt stargazerCount
  primaryLanguage { name color }
  languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
    totalSize edges { size node { name color } }
  }
"""

QUERY = f"""
query($login: String!) {{
  user(login: $login) {{
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100,
                 orderBy: {{field: PUSHED_AT, direction: DESC}}) {{
      nodes {{ {_REPO_FIELDS} }}
    }}
    contributionsCollection {{
      contributionCalendar {{ totalContributions }}
      commitContributionsByRepository(maxRepositories: 100) {{
        repository {{ {_REPO_FIELDS} }}
        contributions(first: 1, orderBy: {{field: OCCURRED_AT, direction: DESC}}) {{
          totalCount nodes {{ occurredAt }}
        }}
      }}
      pullRequestContributionsByRepository(maxRepositories: 100) {{
        repository {{ {_REPO_FIELDS} }}
        contributions(first: 1, orderBy: {{direction: DESC}}) {{
          totalCount nodes {{ occurredAt }}
        }}
      }}
    }}
  }}
}}
"""

CALENDAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


class GitHubError(RuntimeError):
    """The GitHub API returned an error or an unexpected response."""


@dataclass(frozen=True)
class RepoRow:
    name: str
    language: str | None
    color: str | None
    stars: int
    active: datetime


@dataclass(frozen=True)
class Stats:
    stars: int
    contributions: int


@dataclass(frozen=True)
class LangShare:
    name: str
    color: str | None
    share: float


@dataclass(frozen=True)
class Streak:
    current: int
    longest: int


def _post(query: str, variables: dict, token: str) -> dict:
    request = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        body = json.load(response)
    if body.get("errors") or not body.get("data"):
        raise GitHubError(f"GraphQL error: {body.get('errors') or 'no data'}")
    return body["data"]


def fetch_graphql(login: str, token: str) -> dict:
    return _post(QUERY, {"login": login}, token)


def fetch_calendar(login: str, token: str, since_year: int, today: date) -> list[tuple[date, int]]:
    days: dict[date, int] = {}
    for year in range(since_year, today.year + 1):
        variables = {
            "login": login,
            "from": f"{year}-01-01T00:00:00Z",
            "to": f"{year}-12-31T23:59:59Z",
        }
        data = _post(CALENDAR_QUERY, variables, token)
        calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                when = date.fromisoformat(day["date"])
                if when <= today:
                    days[when] = day["contributionCount"]
    return sorted(days.items())


def _time(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)


def _contributions(data: dict) -> list[dict]:
    cc = data["user"]["contributionsCollection"]
    return cc["commitContributionsByRepository"] + cc["pullRequestContributionsByRepository"]


def eligible(repo: dict, login: str, exclude: Sequence[str]) -> bool:
    if repo["isPrivate"] or repo["isFork"] or repo["isArchived"]:
        return False
    excluded = {name if "/" in name else f"{login}/{name}" for name in exclude}
    return repo["nameWithOwner"] not in excluded


def select_repos(
    data: dict,
    login: str,
    exclude: Sequence[str],
    rows: int,
    pushes: Mapping[str, datetime] | None = None,
) -> list[RepoRow]:
    """Rank by the last contribution or push of `login`, never by `pushedAt`.

    `pushedAt` changes when any user or bot pushes to any branch. `pushes` comes
    from `fetch_pushes` and covers work on branches that are not merged yet.
    """
    pushes = pushes or {}
    repos = {r["nameWithOwner"]: r for r in data["user"]["repositories"]["nodes"]}
    active: dict[str, datetime] = {}

    def seen(name: str, moment: datetime) -> None:
        if name not in active or moment > active[name]:
            active[name] = moment

    for entry in _contributions(data):
        repo = entry["repository"]
        repos.setdefault(repo["nameWithOwner"], repo)
        for node in entry["contributions"]["nodes"]:
            seen(repo["nameWithOwner"], _time(node["occurredAt"]))
    for name, moment in pushes.items():
        if name in repos:
            seen(name, moment)

    result = []
    for name, repo in repos.items():
        if name not in active or not eligible(repo, login, exclude):
            continue
        owner, short = name.split("/", 1)
        language = repo["primaryLanguage"] or {}
        result.append(
            RepoRow(
                name=short if owner == login else name,
                language=language.get("name"),
                color=language.get("color"),
                stars=repo["stargazerCount"],
                active=active[name],
            )
        )
    result.sort(key=lambda r: (-r.active.timestamp(), r.name))
    return result[:rows]


def fetch_pushes(login: str, token: str, pages: int = 3) -> dict[str, datetime]:
    """The time of the last push by `login` to each repository, from public events.

    The events API keeps up to 300 events from the last 90 days.
    """
    pushes: dict[str, datetime] = {}
    for page in range(1, pages + 1):
        request = urllib.request.Request(
            EVENTS.format(login=login, page=page),
            headers={"Authorization": f"bearer {token}", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            events = json.load(response)
        if not isinstance(events, list):
            raise GitHubError(f"events API error: {events}")
        for event in events:
            if event.get("type") == "PushEvent":
                name, moment = event["repo"]["name"], _time(event["created_at"])
                if name not in pushes or moment > pushes[name]:
                    pushes[name] = moment
        if not events:
            break
    return pushes


def summarize(data: dict) -> Stats:
    owned = data["user"]["repositories"]["nodes"]
    stars = sum(r["stargazerCount"] for r in owned if not r["isFork"] and not r["isPrivate"])
    total = data["user"]["contributionsCollection"]["contributionCalendar"]
    return Stats(stars=stars, contributions=total["totalContributions"])


def relative_age(then: datetime, now: datetime) -> str:
    days = (now - then).days
    if days < 1:
        return "today"
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def language_shares(data: dict, login: str, exclude: Sequence[str], top: int) -> list[LangShare]:
    weight: dict[str, float] = defaultdict(float)
    colors: dict[str, str | None] = {}
    cc = data["user"]["contributionsCollection"]
    for entry in cc["commitContributionsByRepository"]:
        repo = entry["repository"]
        total = repo["languages"]["totalSize"]
        if not total or not eligible(repo, login, exclude):
            continue
        commits = entry["contributions"]["totalCount"]
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            weight[name] += commits * edge["size"] / total
            colors[name] = edge["node"]["color"]
    grand = sum(weight.values())
    if not grand:
        return []
    ranked = sorted(weight.items(), key=lambda kv: (-kv[1], kv[0]))
    # A share under 0.5 % shows as "0%": fold it into Other, and hide Other too
    # if it is that small.
    shares = [
        LangShare(name, colors[name], w / grand)
        for name, w in ranked[:top]
        if w / grand >= MIN_SHARE
    ]
    rest = 1 - sum(s.share for s in shares)
    if rest >= MIN_SHARE:
        shares.append(LangShare("Other", None, rest))
    return shares


def streaks(days: Sequence[tuple[date, int]], today: date) -> Streak:
    counts = {d: n for d, n in days if d <= today}
    longest = run = 0
    previous: date | None = None
    for day in sorted(counts):
        if counts[day] > 0 and previous is not None and day - previous == timedelta(days=1):
            run += 1
        elif counts[day] > 0:
            run = 1
        else:
            run = 0
        longest = max(longest, run)
        previous = day if counts[day] > 0 else None
    cursor = today if counts.get(today, 0) > 0 else today - timedelta(days=1)
    current = 0
    while counts.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)
    return Streak(current=current, longest=longest)
