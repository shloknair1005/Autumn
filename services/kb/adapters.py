"""Strategy-pattern Knowledge Base storage adapters for Local, GitHub, and SharePoint."""

from abc import ABC, abstractmethod
import base64
import logging
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse

import httpx

logger = logging.getLogger("kb.adapters")

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_LOCAL_KB_DIR = ROOT_DIR / "data" / "knowledge_base"
GITHUB_API_MAX_BYTES = 25 * 1024 * 1024  # 25 MB REST Contents API ceiling


class KBStorageAdapter(ABC):
    """Abstract Strategy interface for Knowledge Base read/write/list/test operations."""

    backend_name: str = "base"

    @abstractmethod
    def write_text(self, rel_path: str, content: str) -> Dict[str, Any]:
        """Write UTF-8 text/Markdown content to rel_path."""

    @abstractmethod
    def write_binary(self, rel_path: str, data: bytes) -> Dict[str, Any]:
        """Write binary asset (PNG/MP4) to rel_path."""

    @abstractmethod
    def read_text(self, rel_path: str) -> str:
        """Read UTF-8 text/Markdown content from rel_path."""

    @abstractmethod
    def list_files(self, prefix: str = "") -> List[str]:
        """List relative file paths under optional prefix."""

    @abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        """Verify credentials and read/write reachability."""


class LocalKBAdapter(KBStorageAdapter):
    """Local filesystem Knowledge Base adapter (Obsidian-compatible directory)."""

    backend_name = "local"

    def __init__(self, base_dir: str = ""):
        raw = (base_dir or "").strip()
        self.base_dir = Path(raw) if raw else DEFAULT_LOCAL_KB_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, rel_path: str) -> Path:
        clean = rel_path.replace("\\", "/").lstrip("/")
        target = (self.base_dir / clean).resolve()
        if not str(target).startswith(str(self.base_dir.resolve())):
            raise ValueError(f"Path traversal blocked: {rel_path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def write_text(self, rel_path: str, content: str) -> Dict[str, Any]:
        target = self._resolve(rel_path)
        target.write_text(content, encoding="utf-8")
        return {"ok": True, "path": rel_path, "full_path": str(target)}

    def write_binary(self, rel_path: str, data: bytes) -> Dict[str, Any]:
        target = self._resolve(rel_path)
        target.write_bytes(data)
        return {"ok": True, "path": rel_path, "full_path": str(target), "size": len(data)}

    def read_text(self, rel_path: str) -> str:
        target = self._resolve(rel_path)
        if not target.exists():
            raise FileNotFoundError(f"KB note not found: {rel_path}")
        return target.read_text(encoding="utf-8")

    def list_files(self, prefix: str = "") -> List[str]:
        if not self.base_dir.exists():
            return []
        clean_prefix = prefix.replace("\\", "/").strip("/")
        results: List[str] = []
        for fp in sorted(self.base_dir.rglob("*")):
            if fp.is_file():
                rel = fp.relative_to(self.base_dir).as_posix()
                if not clean_prefix or rel.startswith(clean_prefix):
                    results.append(rel)
        return results

    def test_connection(self) -> Dict[str, Any]:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        probe = self.base_dir / ".autumn_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return {"ok": True, "backend": "local", "message": f"Local KB ready at {self.base_dir}"}


class GitHubKBAdapter(KBStorageAdapter):
    """GitHub REST Contents API Knowledge Base adapter."""

    backend_name = "github"

    def __init__(self, token: str, repo: str, branch: str = "main", base_folder: str = "AutumnKB"):
        self.token = (token or "").strip()
        self.repo = (repo or "").strip().strip("/")
        self.branch = (branch or "main").strip()
        self.base_folder = (base_folder or "AutumnKB").strip().strip("/")
        if not self.token or not self.repo:
            raise ValueError("GitHub KB requires both Personal Access Token and owner/repo.")

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _full_path(self, rel_path: str) -> str:
        clean = rel_path.replace("\\", "/").lstrip("/")
        return f"{self.base_folder}/{clean}" if self.base_folder else clean

    def _put_bytes(self, rel_path: str, raw_bytes: bytes, message: str) -> Dict[str, Any]:
        if len(raw_bytes) >= GITHUB_API_MAX_BYTES:
            return {"ok": False, "skipped_large_file": True, "size": len(raw_bytes), "path": rel_path}

        full_path = self._full_path(rel_path)
        url = f"https://api.github.com/repos/{self.repo}/contents/{full_path}"
        with httpx.Client(timeout=20.0) as client:
            sha = None
            get_resp = client.get(url, headers=self._headers(), params={"ref": self.branch})
            if get_resp.status_code == 200:
                sha = get_resp.json().get("sha")

            body: Dict[str, Any] = {
                "message": message,
                "content": base64.b64encode(raw_bytes).decode("ascii"),
                "branch": self.branch,
            }
            if sha:
                body["sha"] = sha

            put_resp = client.put(url, headers=self._headers(), json=body)
            if put_resp.status_code not in (200, 201):
                raise RuntimeError(f"GitHub write failed ({put_resp.status_code}): {put_resp.text[:300]}")
            return {"ok": True, "path": rel_path, "github_path": full_path}

    def write_text(self, rel_path: str, content: str) -> Dict[str, Any]:
        return self._put_bytes(rel_path, content.encode("utf-8"), f"Autumn KB sync: {rel_path}")

    def write_binary(self, rel_path: str, data: bytes) -> Dict[str, Any]:
        return self._put_bytes(rel_path, data, f"Autumn KB asset: {rel_path}")

    def read_text(self, rel_path: str) -> str:
        full_path = self._full_path(rel_path)
        url = f"https://api.github.com/repos/{self.repo}/contents/{full_path}"
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(url, headers=self._headers(), params={"ref": self.branch})
            if resp.status_code != 200:
                raise FileNotFoundError(f"GitHub KB file not found ({resp.status_code}): {full_path}")
            b64 = resp.json().get("content", "")
            return base64.b64decode(b64).decode("utf-8", errors="replace")

    def list_files(self, prefix: str = "") -> List[str]:
        url = f"https://api.github.com/repos/{self.repo}/git/trees/{self.branch}"
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(url, headers=self._headers(), params={"recursive": "1"})
            if resp.status_code != 200:
                return []
            tree = resp.json().get("tree", [])
            base_pre = f"{self.base_folder}/" if self.base_folder else ""
            clean_pre = prefix.replace("\\", "/").strip("/")
            out: List[str] = []
            for item in tree:
                if item.get("type") != "blob":
                    continue
                p = item.get("path", "")
                if base_pre and not p.startswith(base_pre):
                    continue
                rel = p[len(base_pre):] if base_pre else p
                if not clean_pre or rel.startswith(clean_pre):
                    out.append(rel)
            return sorted(out)

    def test_connection(self) -> Dict[str, Any]:
        url = f"https://api.github.com/repos/{self.repo}"
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, headers=self._headers())
            if resp.status_code != 200:
                raise RuntimeError(f"GitHub connection failed ({resp.status_code}): {resp.text[:200]}")
            perms = resp.json().get("permissions") or {}
            if perms and not perms.get("push", True):
                raise RuntimeError("GitHub token lacks write/push permission on this repository.")
            return {"ok": True, "backend": "github", "message": f"Connected to GitHub repo {self.repo} ({self.branch})"}


class SharePointKBAdapter(KBStorageAdapter):
    """Microsoft Graph API SharePoint Document Library Knowledge Base adapter."""

    backend_name = "sharepoint"

    def __init__(self, tenant_id: str, client_id: str, client_secret: str, site_url: str, folder: str = "AutumnKB"):
        self.tenant_id = (tenant_id or "").strip()
        self.client_id = (client_id or "").strip()
        self.client_secret = (client_secret or "").strip()
        self.site_url = (site_url or "").strip().rstrip("/")
        self.folder = (folder or "AutumnKB").strip().strip("/")
        if not all([self.tenant_id, self.client_id, self.client_secret, self.site_url]):
            raise ValueError("SharePoint KB requires Tenant ID, Client ID, Client Secret, and Site URL.")

    def _get_token(self, client: httpx.Client) -> str:
        token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        resp = client.post(
            token_url,
            data={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "scope": "https://graph.microsoft.com/.default",
                "grant_type": "client_credentials",
            },
        )
        if resp.status_code != 200:
            raise RuntimeError(f"SharePoint auth failed ({resp.status_code}): {resp.text[:200]}")
        return resp.json()["access_token"]

    def _resolve_site_id(self, client: httpx.Client, token: str) -> str:
        parsed = urlparse(self.site_url)
        host = parsed.netloc
        site_path = parsed.path.strip("/")
        url = f"https://graph.microsoft.com/v1.0/sites/{host}:/{site_path}" if site_path else f"https://graph.microsoft.com/v1.0/sites/{host}"
        resp = client.get(url, headers={"Authorization": f"Bearer {token}"})
        if resp.status_code != 200:
            raise RuntimeError(f"SharePoint site lookup failed ({resp.status_code}): {resp.text[:200]}")
        return resp.json()["id"]

    def _full_path(self, rel_path: str) -> str:
        clean = rel_path.replace("\\", "/").lstrip("/")
        return f"{self.folder}/{clean}" if self.folder else clean

    def write_binary(self, rel_path: str, data: bytes) -> Dict[str, Any]:
        full_path = self._full_path(rel_path)
        with httpx.Client(timeout=30.0) as client:
            token = self._get_token(client)
            site_id = self._resolve_site_id(client, token)
            upload_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/root:/{full_path}:/content"
            resp = client.put(
                upload_url,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"},
                content=data,
            )
            if resp.status_code not in (200, 201):
                raise RuntimeError(f"SharePoint upload failed ({resp.status_code}): {resp.text[:250]}")
            return {"ok": True, "path": rel_path, "sharepoint_path": full_path}

    def write_text(self, rel_path: str, content: str) -> Dict[str, Any]:
        return self.write_binary(rel_path, content.encode("utf-8"))

    def read_text(self, rel_path: str) -> str:
        full_path = self._full_path(rel_path)
        with httpx.Client(timeout=20.0) as client:
            token = self._get_token(client)
            site_id = self._resolve_site_id(client, token)
            dl_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/root:/{full_path}:/content"
            resp = client.get(dl_url, headers={"Authorization": f"Bearer {token}"}, follow_redirects=True)
            if resp.status_code != 200:
                raise FileNotFoundError(f"SharePoint KB file not found ({resp.status_code}): {full_path}")
            return resp.text

    def list_files(self, prefix: str = "") -> List[str]:
        with httpx.Client(timeout=20.0) as client:
            token = self._get_token(client)
            site_id = self._resolve_site_id(client, token)
            results: List[str] = []

            def _walk(folder_rel: str) -> None:
                graph_rel = f"{self.folder}/{folder_rel}".strip("/") if folder_rel else self.folder
                url = (
                    f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/root:/{graph_rel}:/children"
                    if graph_rel
                    else f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/root/children"
                )
                r = client.get(url, headers={"Authorization": f"Bearer {token}"})
                if r.status_code != 200:
                    return
                for item in r.json().get("value", []):
                    name = item.get("name", "")
                    rel = f"{folder_rel}/{name}".strip("/") if folder_rel else name
                    if "folder" in item:
                        _walk(rel)
                    else:
                        results.append(rel)

            _walk("")
            clean_pre = prefix.replace("\\", "/").strip("/")
            return sorted([p for p in results if not clean_pre or p.startswith(clean_pre)])

    def test_connection(self) -> Dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            token = self._get_token(client)
            site_id = self._resolve_site_id(client, token)
            return {"ok": True, "backend": "sharepoint", "message": f"Connected to SharePoint site ({site_id[:20]}...)"}


def get_kb_adapter(settings: Dict[str, str]) -> KBStorageAdapter:
    """Factory returning the configured KBStorageAdapter strategy."""
    backend = (settings.get("kb_backend") or "local").lower().strip()
    if backend == "github":
        return GitHubKBAdapter(
            token=settings.get("kb_github_token", ""),
            repo=settings.get("kb_github_repo", ""),
            branch=settings.get("kb_github_branch", "main"),
            base_folder=settings.get("kb_github_folder", "AutumnKB"),
        )
    if backend == "sharepoint":
        return SharePointKBAdapter(
            tenant_id=settings.get("kb_sharepoint_tenant_id", ""),
            client_id=settings.get("kb_sharepoint_client_id", ""),
            client_secret=settings.get("kb_sharepoint_client_secret", ""),
            site_url=settings.get("kb_sharepoint_site_url", ""),
            folder=settings.get("kb_sharepoint_folder", "AutumnKB"),
        )
    return LocalKBAdapter(base_dir=settings.get("kb_local_path", ""))
