"""Thin async client for the Vercel REST API."""

from __future__ import annotations

import aiohttp

from .const import DEPLOYMENT_LIMIT
from .models import (
    API_BASE,
    VercelData,
    parse_deployments,
    parse_projects,
    parse_user,
)


class VercelApiError(Exception):
    """Raised when Vercel rejects a request."""


class VercelClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        token: str,
        team_id: str | None = None,
    ) -> None:
        self._session = session
        self._token = token
        self._team_id = team_id or None
        self._user: dict | None = None

    def _params(self, extra: dict | None = None) -> dict:
        params = dict(extra or {})
        if self._team_id:
            params["teamId"] = self._team_id
        return params

    async def _request(
        self, method: str, path: str, params: dict | None = None, json: dict | None = None
    ) -> dict:
        async with self._session.request(
            method,
            f"{API_BASE}{path}",
            params=self._params(params),
            json=json,
            headers={"Authorization": f"Bearer {self._token}"},
        ) as response:
            if response.status in (401, 403):
                raise VercelApiError("invalid token or insufficient scope")
            if response.status == 429:
                raise VercelApiError("Vercel rate limit hit; will retry next poll")
            if response.status >= 400:
                body = await response.text()
                raise VercelApiError(
                    f"Vercel API {response.status}: {body[:200]}"
                )
            if response.status == 204:
                return {}
            return await response.json()

    async def async_user(self) -> dict:
        if self._user is None:
            self._user = parse_user(await self._request("GET", "/v2/user"))
        return self._user

    async def async_fetch(self) -> VercelData:
        user = await self.async_user()
        deployments_payload = await self._request(
            "GET", "/v6/deployments", params={"limit": DEPLOYMENT_LIMIT}
        )
        projects_payload = await self._request(
            "GET", "/v9/projects", params={"limit": 100}
        )
        return VercelData(
            deployments=parse_deployments(deployments_payload),
            projects=parse_projects(projects_payload),
            username=user.get("username"),
        )

    async def async_redeploy(self, deployment_id: str, name: str) -> dict:
        """Redeploy an existing deployment (same source, new build)."""
        return await self._request(
            "POST",
            "/v13/deployments",
            json={"deploymentId": deployment_id, "name": name},
        )

    async def async_cancel_deployment(self, deployment_id: str) -> dict:
        return await self._request(
            "PATCH", f"/v12/deployments/{deployment_id}/cancel"
        )
