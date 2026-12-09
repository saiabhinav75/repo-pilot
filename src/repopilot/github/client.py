"""Thin GitHub REST client: fetch PR/diff, create-or-update the RepoPilot comment."""

import httpx

MARKER = "<!-- repopilot-review -->"
API = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: str, repo: str, http: httpx.Client | None = None):
        self.repo = repo
        self.http = http or httpx.Client(
            base_url=API,
            headers={
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30,
        )

    def get_pr(self, number: int) -> dict:
        r = self.http.get(
            f"/repos/{self.repo}/pulls/{number}",
            headers={"Accept": "application/vnd.github+json"},
        )
        r.raise_for_status()
        return r.json()

    def get_diff(self, number: int) -> str:
        r = self.http.get(
            f"/repos/{self.repo}/pulls/{number}",
            headers={"Accept": "application/vnd.github.v3.diff"},
        )
        r.raise_for_status()
        return r.text

    def upsert_summary_comment(self, number: int, body: str) -> None:
        """Create the RepoPilot comment, or update it in place so re-pushes don't duplicate."""
        body = f"{MARKER}\n{body}"
        url = f"/repos/{self.repo}/issues/{number}/comments"
        existing = self._find_marked_comment(url)
        if existing:
            r = self.http.patch(
                f"/repos/{self.repo}/issues/comments/{existing}", json={"body": body}
            )
        else:
            r = self.http.post(url, json={"body": body})
        r.raise_for_status()

    def _find_marked_comment(self, url: str) -> int | None:
        page = 1
        while True:
            r = self.http.get(url, params={"per_page": 100, "page": page})
            r.raise_for_status()
            items = r.json()
            for c in items:
                if MARKER in c.get("body", ""):
                    return c["id"]
            if len(items) < 100:
                return None
            page += 1
