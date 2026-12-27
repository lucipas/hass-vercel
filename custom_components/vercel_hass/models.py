"""Vercel REST API response parsing.

No Home Assistant imports, so this can be unit-tested standalone.
API: https://api.vercel.com with a personal/team token as Bearer auth.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

API_BASE = "https://api.vercel.com"

# Deployment readyState values.
STATE_READY = "READY"
STATE_ERROR = "ERROR"
STATE_BUILDING = "BUILDING"
STATE_QUEUED = "QUEUED"
STATE_INITIALIZING = "INITIALIZING"
STATE_CANCELED = "CANCELED"

IN_PROGRESS_STATES = (STATE_BUILDING, STATE_QUEUED, STATE_INITIALIZING)
TERMINAL_STATES = (STATE_READY, STATE_ERROR, STATE_CANCELED)


@dataclass
class VercelDeployment:
    id: str
    project_name: str
    state: str
    url: str | None = None
    inspector_url: str | None = None
    target: str | None = None
    created_ms: int | None = None
    commit_message: str | None = None
    commit_ref: str | None = None
    creator: str | None = None

    @property
    def is_failed(self) -> bool:
        return self.state == STATE_ERROR

    @property
    def is_in_progress(self) -> bool:
        return self.state in IN_PROGRESS_STATES

    @property
    def is_production(self) -> bool:
        return self.target == "production"

    @property
    def created(self) -> datetime | None:
        if not self.created_ms:
            return None
        return datetime.fromtimestamp(self.created_ms / 1000, tz=timezone.utc)

    def age_hours(self, now: datetime | None = None) -> float | None:
        created = self.created
        if created is None:
            return None
        return ((now or datetime.now(timezone.utc)) - created).total_seconds() / 3600


@dataclass
class VercelProject:
    id: str
    name: str
    framework: str | None = None
    updated_ms: int | None = None
    latest_state: str | None = None
    latest_url: str | None = None


@dataclass
class VercelData:
    deployments: list[VercelDeployment] = field(default_factory=list)
    projects: list[VercelProject] = field(default_factory=list)
    username: str | None = None

    @property
    def failed_recent(self) -> list[VercelDeployment]:
        """Failed deployments from the last 24h."""
        return [
            d
            for d in self.deployments
            if d.is_failed and (d.age_hours() is None or d.age_hours() <= 24)
        ]

    @property
    def in_progress(self) -> list[VercelDeployment]:
        return [d for d in self.deployments if d.is_in_progress]

    @property
    def latest(self) -> VercelDeployment | None:
        return self.deployments[0] if self.deployments else None


def _https(url: str | None) -> str | None:
    if not url:
        return None
    return url if url.startswith("http") else f"https://{url}"


def parse_deployments(payload: dict) -> list[VercelDeployment]:
    deployments = []
    for node in payload.get("deployments") or []:
        meta = node.get("meta") or {}
        creator = node.get("creator") or {}
        deployments.append(
            VercelDeployment(
                id=node.get("uid") or node.get("id") or "",
                project_name=node.get("name") or "",
                state=node.get("readyState") or node.get("state") or "",
                url=_https(node.get("url")),
                inspector_url=node.get("inspectorUrl"),
                target=node.get("target"),
                created_ms=node.get("created") or node.get("createdAt"),
                commit_message=meta.get("githubCommitMessage")
                or meta.get("gitlabCommitMessage")
                or meta.get("bitbucketCommitMessage"),
                commit_ref=meta.get("githubCommitRef")
                or meta.get("gitlabCommitRef")
                or meta.get("bitbucketCommitRef"),
                creator=creator.get("username") if isinstance(creator, dict) else None,
            )
        )
    deployments.sort(key=lambda d: d.created_ms or 0, reverse=True)
    return deployments


def parse_projects(payload: dict) -> list[VercelProject]:
    projects = []
    for node in payload.get("projects") or []:
        latest = (node.get("latestDeployments") or [{}])[0] or {}
        projects.append(
            VercelProject(
                id=node.get("id") or "",
                name=node.get("name") or "",
                framework=node.get("framework"),
                updated_ms=node.get("updatedAt"),
                latest_state=latest.get("readyState") or latest.get("state"),
                latest_url=_https(latest.get("url")),
            )
        )
    return projects


def parse_user(payload: dict) -> dict:
    return payload.get("user") or payload


def filter_projects(
    data: VercelData, project_names: list[str]
) -> VercelData:
    """Keep only the configured projects (empty = all)."""
    if not project_names:
        return data
    wanted = {name.lower() for name in project_names}
    return VercelData(
        deployments=[
            d for d in data.deployments if d.project_name.lower() in wanted
        ],
        projects=[p for p in data.projects if p.name.lower() in wanted],
        username=data.username,
    )


def parse_project_names(raw: str) -> list[str]:
    names: list[str] = []
    for part in raw.replace(";", ",").replace(" ", ",").split(","):
        name = part.strip()
        if name and name.lower() not in {n.lower() for n in names}:
            names.append(name)
    return names


def state_transitions(
    previous: dict[str, str], deployments: list[VercelDeployment]
) -> list[VercelDeployment]:
    """Deployments that newly reached a terminal state since last poll.

    The coordinator seeds ``previous`` on its first poll so startup
    does not replay history as events.
    """
    changed = []
    for deployment in deployments:
        before = previous.get(deployment.id)
        if deployment.state in TERMINAL_STATES and before != deployment.state:
            changed.append(deployment)
    return changed
