"""GitHub and GitLab pull/merge request adapters."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Any
from urllib.parse import quote

import httpx

from repo_doctor.models import PullRequestRequest


class ProviderError(RuntimeError):
    """Predictable provider failure without token disclosure."""


class ChangeRequestProvider(ABC):
    """Common provider interface."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        # Injection permits HTTP-boundary tests without contacting the real hosting service.
        # Bound waiting in the default client; this is not a retry or delivery guarantee.
        self.client = client or httpx.Client(timeout=10.0)

    @abstractmethod
    def create(self, request: PullRequestRequest) -> dict[str, Any]:
        """Create a pull or merge request."""

    @staticmethod
    def _token(name: str) -> str:
        # Read credentials at the API boundary, keeping them out of YAML and preview payloads.
        token = os.getenv(name)
        if not token:
            # Name the missing variable without echoing any supplied credential value.
            raise ProviderError(f"Required environment variable is not set: {name}")
        return token

    @staticmethod
    def _response(response: httpx.Response) -> dict[str, Any]:
        if response.is_success:
            # A successful status alone does not satisfy the JSON object response contract.
            try:
                data = response.json()
            except ValueError as exc:
                raise ProviderError("Provider returned invalid JSON") from exc
            if not isinstance(data, dict):
                raise ProviderError("Provider returned an unexpected response")
            # Preserve provider metadata for the caller instead of inventing a common result.
            return data
        # Map failures to bounded messages; server response bodies may contain sensitive data.
        hints = {
            401: "authentication failed",
            403: "access forbidden or rate limited",
            404: "repository or endpoint not found",
            409: "request conflicts with provider state",
            429: "rate limit exceeded",
        }
        reason = hints.get(response.status_code, "provider request failed")
        # Unknown codes retain their status number without exposing the original response body.
        raise ProviderError(f"HTTP {response.status_code}: {reason}")


class GitHubProvider(ChangeRequestProvider):
    """GitHub REST API adapter."""

    def create(self, request: PullRequestRequest) -> dict[str, Any]:
        token = self._token("GITHUB_TOKEN")
        try:
            # One POST requests a PR for an already published head; no Git operation occurs here.
            response = self.client.post(
                f"https://api.github.com/repos/{request.owner}/{request.repository}/pulls",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                },
                json={
                    "title": request.title,
                    "body": request.body,
                    "head": request.source_branch,
                    "base": request.target_branch,
                },
            )
        except httpx.TimeoutException as exc:
            # A lost response does not prove the PR was absent; automatic retry could duplicate it.
            raise ProviderError("GitHub request timed out") from exc
        except httpx.NetworkError as exc:
            # Keep user-facing failures independent of transport details and authentication headers.
            raise ProviderError("GitHub network error") from exc
        return self._response(response)


class GitLabProvider(ChangeRequestProvider):
    """GitLab REST API adapter."""

    def create(self, request: PullRequestRequest) -> dict[str, Any]:
        token = self._token("GITLAB_TOKEN")
        # Encode the full namespace/project pair as one path parameter, including nested groups.
        project = quote(f"{request.owner}/{request.repository}", safe="")
        try:
            # GitLab uses a different endpoint and field names for the same request model.
            response = self.client.post(
                f"https://gitlab.com/api/v4/projects/{project}/merge_requests",
                headers={"PRIVATE-TOKEN": token},
                json={
                    "title": request.title,
                    "description": request.body,
                    "source_branch": request.source_branch,
                    "target_branch": request.target_branch,
                },
            )
        except httpx.TimeoutException as exc:
            # Inspect remote state before retrying a POST whose result is unknown.
            raise ProviderError("GitLab request timed out") from exc
        except httpx.NetworkError as exc:
            # Translate transport errors while preserving the exception chain for diagnostics.
            raise ProviderError("GitLab network error") from exc
        return self._response(response)
