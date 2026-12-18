import base64
import json
import threading
import requests

class GitHubStoreError(RuntimeError):
    pass

class GitHubStore:
    """Small GitHub Contents API store: reads latest content and writes with its current SHA."""
    def __init__(self, repo: str, branch: str, token: str):
        self.repo = repo
        self.branch = branch
        self.token = token
        self.base = f"https://api.github.com/repos/{repo}/contents"
        self.lock = threading.RLock()

    def _headers(self):
        if not self.token:
            raise GitHubStoreError("GITHUB_TOKEN is missing on the backend.")
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _get(self, path):
        response = requests.get(
            f"{self.base}/{path}",
            headers=self._headers(),
            params={"ref": self.branch},
            timeout=25,
        )
        if response.status_code == 404:
            return None
        if not response.ok:
            raise GitHubStoreError(f"GitHub read failed ({response.status_code}): {response.text[:500]}")
        return response.json()

    def read_bytes(self, path):
        data = self._get(path)
        if data is None:
            return None, None
        if data.get("type") != "file":
            raise GitHubStoreError(f"{path} is not a file.")
        try:
            content = base64.b64decode(data["content"])
        except Exception:
            download = requests.get(data["download_url"], timeout=25)
            if not download.ok:
                raise GitHubStoreError(f"Could not download {path}.")
            content = download.content
        return content, data.get("sha")

    def read_json(self, path, default=None):
        raw, _ = self.read_bytes(path)
        if raw is None:
            return [] if default is None else default
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise GitHubStoreError(f"{path} contains invalid JSON: {exc}")

    def _put(self, path, content_b64, message, sha=None):
        payload = {"message": message, "content": content_b64, "branch": self.branch}
        if sha:
            payload["sha"] = sha
        response = requests.put(
            f"{self.base}/{path}",
            headers=self._headers(),
            json=payload,
            timeout=45,
        )
        if response.status_code in (409, 422):
            raise GitHubStoreError(
                f"GitHub rejected the update for {path} because the file changed or the token lacks Contents write permission. "
                "Refresh the latest file and retry."
            )
        if not response.ok:
            raise GitHubStoreError(f"GitHub write failed ({response.status_code}): {response.text[:500]}")
        return response.json().get("commit", {}).get("sha")

    def write_json(self, path, value, message):
        with self.lock:
            # Pull the latest file immediately before writing; this is the SHA guard.
            _, sha = self.read_bytes(path)
            raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            return self._put(path, base64.b64encode(raw).decode("ascii"), message, sha)

    def write_bytes(self, path, raw, message):
        with self.lock:
            _, sha = self.read_bytes(path)
            return self._put(path, base64.b64encode(raw).decode("ascii"), message, sha)
