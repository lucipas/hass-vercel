"""Standalone tests for Vercel response parsing (no HA imports)."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).parent.parent / "custom_components" / "vercel_hass")
)

from models import (  # noqa: E402
    VercelData,
    filter_projects,
    parse_deployments,
    parse_project_names,
    parse_projects,
    parse_user,
    state_transitions,
)

NOW_MS = int(datetime.now(timezone.utc).timestamp() * 1000)
OLD_MS = NOW_MS - 48 * 3600 * 1000

DEPLOYMENTS_PAYLOAD = {
    "deployments": [
        {
            "uid": "dpl_old",
            "name": "blog",
            "url": "blog-old.vercel.app",
            "readyState": "ERROR",
            "target": "production",
            "created": OLD_MS,
            "inspectorUrl": "https://vercel.com/x/blog/dpl_old",
            "meta": {"githubCommitMessage": "old fail", "githubCommitRef": "main"},
            "creator": {"username": "lucipas"},
        },
        {
            "uid": "dpl_new",
            "name": "blog",
            "url": "blog-new.vercel.app",
            "readyState": "BUILDING",
            "target": None,
            "created": NOW_MS,
            "meta": {},
            "creator": {"username": "lucipas"},
        },
        {
            "uid": "dpl_fail",
            "name": "portfolio",
            "url": "portfolio.vercel.app",
            "readyState": "ERROR",
            "target": "production",
            "created": NOW_MS - 3600 * 1000,
            "meta": {"githubCommitMessage": "break it"},
        },
    ]
}

PROJECTS_PAYLOAD = {
    "projects": [
        {
            "id": "prj_1",
            "name": "blog",
            "framework": "nextjs",
            "updatedAt": NOW_MS,
            "latestDeployments": [{"readyState": "READY", "url": "blog.vercel.app"}],
        },
        {"id": "prj_2", "name": "portfolio", "framework": None, "latestDeployments": []},
    ]
}


def test_parse_deployments_sorted_and_fields():
    deployments = parse_deployments(DEPLOYMENTS_PAYLOAD)
    assert [d.id for d in deployments] == ["dpl_new", "dpl_fail", "dpl_old"]
    assert deployments[0].is_in_progress
    assert deployments[0].url == "https://blog-new.vercel.app"
    assert deployments[1].is_failed and deployments[1].is_production
    assert deployments[1].commit_message == "break it"


def test_failed_recent_window():
    data = VercelData(deployments=parse_deployments(DEPLOYMENTS_PAYLOAD))
    assert [d.id for d in data.failed_recent] == ["dpl_fail"]
    assert [d.id for d in data.in_progress] == ["dpl_new"]
    assert data.latest.id == "dpl_new"


def test_parse_projects_and_user():
    projects = parse_projects(PROJECTS_PAYLOAD)
    assert projects[0].latest_state == "READY"
    assert projects[0].latest_url == "https://blog.vercel.app"
    assert projects[1].latest_state is None
    assert parse_user({"user": {"username": "lucipas"}})["username"] == "lucipas"


def test_filter_projects():
    data = VercelData(
        deployments=parse_deployments(DEPLOYMENTS_PAYLOAD),
        projects=parse_projects(PROJECTS_PAYLOAD),
    )
    filtered = filter_projects(data, ["Blog"])
    assert {d.project_name for d in filtered.deployments} == {"blog"}
    assert [p.name for p in filtered.projects] == ["blog"]
    assert filter_projects(data, []) is data
    assert parse_project_names("blog, portfolio; blog") == ["blog", "portfolio"]


def test_state_transitions():
    deployments = parse_deployments(DEPLOYMENTS_PAYLOAD)
    previous = {"dpl_new": "BUILDING", "dpl_fail": "BUILDING", "dpl_old": "ERROR"}
    changed = state_transitions(previous, deployments)
    # dpl_new still building, dpl_old already error -> only dpl_fail newly terminal
    assert [d.id for d in changed] == ["dpl_fail"]
    # unseen deployment already terminal counts (fast build between polls)
    changed = state_transitions({}, deployments)
    assert {d.id for d in changed} == {"dpl_fail", "dpl_old"}
