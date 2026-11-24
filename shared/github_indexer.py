"""GitHub repository code indexer and structural AST parser.
Extracts authentic functions and classes with line ranges for blog embedding.
Zero paid APIs, 0 LLM tokens.
"""

import ast
import logging
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from shared.config import DATA_DIR

logger = logging.getLogger("shared.github_indexer")

REPOS_DIR = DATA_DIR / "repos"
REPOS_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED_EXTENSIONS = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".cpp": "cpp",
    ".c": "c",
    ".cs": "csharp",
}

IGNORED_DIRS = {
    ".git",
    "node_modules",
    "tests",
    "test",
    "testing",
    "__pycache__",
    "venv",
    ".venv",
    "dist",
    "build",
    "target",
    "vendor",
    ".github",
    "docs",
    "fixtures",
    ".pytest_cache",
    ".idea",
    ".vscode",
}

IGNORED_FILE_PREFIXES = ("test_", "mock_")
IGNORED_FILE_SUFFIXES = (
    "_test.py",
    "_test.go",
    ".spec.ts",
    ".spec.js",
    ".test.ts",
    ".test.js",
    ".d.ts",
    ".min.js",
    ".min.css",
)


def parse_github_url(url: str) -> Dict[str, Any]:
    """Parse a GitHub repository URL into owner, repo, branch, and optional subpath."""
    clean_url = (url or "").strip()
    clean_url = re.sub(r"\.git$", "", clean_url)

    # Support SSH format git@github.com:owner/repo
    ssh_match = re.match(r"^git@github\.com:([^/]+)/([^/]+)", clean_url)
    if ssh_match:
        owner = ssh_match.group(1)
        repo = ssh_match.group(2)
        return {
            "owner": owner,
            "repo": repo,
            "branch": "main",
            "subpath": "",
            "clean_url": f"https://github.com/{owner}/{repo}",
        }

    parsed = urlparse(clean_url)
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        raise ValueError(f"Invalid GitHub URL format: '{url}'. Expected 'https://github.com/owner/repo'")

    owner = parts[0]
    repo = parts[1]
    branch = "main"
    subpath = ""

    # Parse /tree/branch/subpath if present
    if len(parts) >= 4 and parts[2] == "tree":
        branch = parts[3]
        if len(parts) > 4:
            subpath = "/".join(parts[4:])

    return {
        "owner": owner,
        "repo": repo,
        "branch": branch,
        "subpath": subpath,
        "clean_url": f"https://github.com/{owner}/{repo}",
    }


def fetch_github_repository(
    url: str,
    target_dir: Optional[Path] = None,
    token: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Fetch repository snapshot via shallow git clone or tarball archive."""
    parsed = parse_github_url(url)
    owner = parsed["owner"]
    repo = parsed["repo"]
    branch = parsed["branch"]

    repo_dest = target_dir or (REPOS_DIR / f"{owner}_{repo}")

    # Check cache
    if repo_dest.exists() and not force_refresh:
        code_files = list(scan_code_files(repo_dest))
        if code_files:
            logger.info(f"Using cached repository at {repo_dest} ({len(code_files)} code files)")
            return {
                "repo_dir": repo_dest,
                "parsed": parsed,
                "cached": True,
            }

    if repo_dest.exists():
        try:
            shutil.rmtree(repo_dest)
        except Exception:
            pass
    repo_dest.mkdir(parents=True, exist_ok=True)

    clone_url = parsed["clean_url"]
    if token:
        clone_url = f"https://{token}@github.com/{owner}/{repo}.git"
    else:
        clone_url = f"{parsed['clean_url']}.git"

    # 1. Attempt shallow git clone
    try:
        cmd = [
            "git",
            "clone",
            "--depth",
            "1",
            "--single-branch",
        ]
        if branch and branch != "main":
            cmd.extend(["--branch", branch])
        cmd.extend([clone_url, str(repo_dest)])

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode == 0:
            logger.info(f"Successfully shallow-cloned {owner}/{repo} to {repo_dest}")
            return {
                "repo_dir": repo_dest,
                "parsed": parsed,
                "cached": False,
            }
        else:
            logger.warning(f"Git clone returned {res.returncode}: {res.stderr[:200]}")
    except Exception as exc:
        logger.warning(f"Git clone failed for {url}: {exc}")

    # 2. Fallback: Download GitHub archive tarball
    import urllib.request

    archive_urls = [
        f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.tar.gz",
        f"https://github.com/{owner}/{repo}/archive/refs/heads/master.tar.gz",
        f"https://api.github.com/repos/{owner}/{repo}/tarball",
    ]

    tar_path = REPOS_DIR / f"{owner}_{repo}.tar.gz"
    downloaded = False

    for a_url in archive_urls:
        try:
            req = urllib.request.Request(a_url)
            req.add_header("User-Agent", "Autumn-Code-Indexer")
            if token:
                req.add_header("Authorization", f"Bearer {token}")
            with urllib.request.urlopen(req, timeout=30) as response, open(tar_path, "wb") as out_file:
                shutil.copyfileobj(response, out_file)
            downloaded = True
            break
        except Exception as e:
            logger.debug(f"Tarball download failed from {a_url}: {e}")

    if downloaded and tar_path.exists():
        try:
            with tarfile.open(tar_path, "r:gz") as tar:
                # Extract stripping top-level container folder
                for member in tar.getmembers():
                    parts = member.name.split("/", 1)
                    if len(parts) > 1 and parts[1]:
                        target_member = member
                        target_member.name = parts[1]
                        tar.extract(target_member, path=repo_dest)
            try:
                tar_path.unlink()
            except Exception:
                pass
            logger.info(f"Successfully extracted tarball archive to {repo_dest}")
            return {
                "repo_dir": repo_dest,
                "parsed": parsed,
                "cached": False,
            }
        except Exception as e:
            logger.error(f"Failed to unpack tarball for {owner}/{repo}: {e}")

    # If both failed and directory is empty, raise
    if not list(scan_code_files(repo_dest)):
        raise RuntimeError(f"Could not clone or download repository '{url}'. Verify repository exists and is accessible.")

    return {
        "repo_dir": repo_dest,
        "parsed": parsed,
        "cached": False,
    }


def scan_code_files(repo_dir: Path, subpath: Optional[str] = None) -> List[Path]:
    """Scan directory for relevant source code files, ignoring tests and build directories."""
    root = (repo_dir / subpath) if (subpath and (repo_dir / subpath).exists()) else repo_dir
    files: List[Path] = []

    for p in root.rglob("*"):
        if not p.is_file():
            continue

        # Check ignored path components
        parts = set(p.parts)
        if any(ignored in parts for ignored in IGNORED_DIRS):
            continue

        ext = p.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            continue

        # Filter out tests and minified files
        fname = p.name.lower()
        if fname.startswith(IGNORED_FILE_PREFIXES) or fname.endswith(IGNORED_FILE_SUFFIXES):
            continue

        # Skip very small files or very large binaries (> 500 KB)
        try:
            sz = p.stat().st_size
            if sz < 60 or sz > 500 * 1024:
                continue
        except Exception:
            continue

        files.append(p)

    return sorted(files)


def extract_code_blocks_from_file(file_path: Path, repo_root: Path) -> List[Dict[str, Any]]:
    """Parse a source code file and extract functions, classes, and significant blocks."""
    ext = file_path.suffix.lower()
    language = SUPPORTED_EXTENSIONS.get(ext, "text")

    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return []

    lines = content.splitlines()
    if not lines:
        return []

    rel_path = str(file_path.relative_to(repo_root)).replace("\\", "/")
    blocks: List[Dict[str, Any]] = []

    if ext == ".py":
        blocks.extend(_extract_python_ast(content, lines, rel_path))
    else:
        blocks.extend(_extract_generic_blocks(content, lines, rel_path, language))

    return blocks


def _extract_python_ast(content: str, lines: List[str], rel_path: str) -> List[Dict[str, Any]]:
    """Extract functions and classes from Python source code using standard library AST."""
    blocks: List[Dict[str, Any]] = []
    try:
        tree = ast.parse(content)
    except Exception:
        # Fallback to generic extractor if AST fails (e.g. syntax error in file)
        return _extract_generic_blocks(content, lines, rel_path, "python")

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = node.name
            docstring = ast.get_docstring(node) or ""
            start_line = node.lineno
            end_line = getattr(node, "end_lineno", start_line + 25)

            line_count = end_line - start_line + 1

            # If class is very large (> 80 lines), also extract its major methods
            if isinstance(node, ast.ClassDef) and line_count > 60:
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if item.name.startswith("__") and item.name != "__init__":
                            continue
                        m_start = item.lineno
                        m_end = getattr(item, "end_lineno", m_start + 20)
                        m_count = m_end - m_start + 1
                        if 5 <= m_count <= 80:
                            m_code = "\n".join(lines[m_start - 1 : m_end])
                            blocks.append({
                                "name": f"{name}.{item.name}",
                                "type": "method",
                                "language": "python",
                                "docstring": ast.get_docstring(item) or "",
                                "line_start": m_start,
                                "line_end": m_end,
                                "line_count": m_count,
                                "code": m_code,
                                "relative_path": rel_path,
                            })

            # Include the function/class itself if within reasonable bounds (5 to 90 lines)
            if 5 <= line_count <= 90:
                snippet = "\n".join(lines[start_line - 1 : end_line])
                blocks.append({
                    "name": name,
                    "type": "class" if isinstance(node, ast.ClassDef) else "function",
                    "language": "python",
                    "docstring": docstring,
                    "line_start": start_line,
                    "line_end": end_line,
                    "line_count": line_count,
                    "code": snippet,
                    "relative_path": rel_path,
                })

    return blocks


def _extract_generic_blocks(content: str, lines: List[str], rel_path: str, language: str) -> List[Dict[str, Any]]:
    """Structural block extractor for TypeScript, JavaScript, Go, Rust, Java."""
    blocks: List[Dict[str, Any]] = []

    # Regex patterns for function/class definitions
    patterns = [
        re.compile(r"^(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z0-9_]+)"),
        re.compile(r"^(?:export\s+)?(?:const|let|var)\s+([a-zA-Z0-9_]+)\s*=\s*(?:async\s*)?\("),
        re.compile(r"^(?:export\s+)?class\s+([a-zA-Z0-9_]+)"),
        re.compile(r"^func\s+(?:\([^)]+\)\s+)?([a-zA-Z0-9_]+)\s*\("),  # Go
        re.compile(r"^(?:pub\s+)?(?:async\s+)?fn\s+([a-zA-Z0-9_]+)"),  # Rust
        re.compile(r"^(?:public|private|protected)?\s*(?:static\s+)?(?:[\w<>\[\]]+\s+)+([a-zA-Z0-9_]+)\s*\("),  # Java/C#
    ]

    for i, line in enumerate(lines):
        stripped = line.strip()
        matched_name = None
        block_type = "function"

        for p in patterns:
            m = p.match(stripped)
            if m:
                matched_name = m.group(1)
                if "class" in stripped:
                    block_type = "class"
                break

        if matched_name:
            start_line = i + 1
            # Scan bracket balance to find ending line
            brace_count = 0
            found_opening = False
            end_line = start_line

            for j in range(i, min(len(lines), i + 100)):
                cur_line = lines[j]
                brace_count += cur_line.count("{") - cur_line.count("}")
                if "{" in cur_line:
                    found_opening = True
                if found_opening and brace_count <= 0:
                    end_line = j + 1
                    break

            line_count = end_line - start_line + 1
            if 5 <= line_count <= 85:
                snippet = "\n".join(lines[start_line - 1 : end_line])
                blocks.append({
                    "name": matched_name,
                    "type": block_type,
                    "language": language,
                    "docstring": "",
                    "line_start": start_line,
                    "line_end": end_line,
                    "line_count": line_count,
                    "code": snippet,
                    "relative_path": rel_path,
                })

    return blocks


def index_repository(
    url: str,
    token: Optional[str] = None,
    max_blocks: int = 80,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Fetch and index a GitHub repository, returning structured code blocks ready for semantic matching."""
    fetched = fetch_github_repository(url, token=token, force_refresh=force_refresh)
    repo_dir = fetched["repo_dir"]
    parsed = fetched["parsed"]
    subpath = parsed.get("subpath")

    code_files = scan_code_files(repo_dir, subpath=subpath)
    all_blocks: List[Dict[str, Any]] = []

    for f in code_files:
        extracted = extract_code_blocks_from_file(f, repo_dir)
        for b in extracted:
            b["github_url"] = f"{parsed['clean_url']}/blob/{parsed['branch']}/{b['relative_path']}#L{b['line_start']}-L{b['line_end']}"
            all_blocks.append(b)
        if len(all_blocks) >= max_blocks * 2:
            break

    # Prioritize balanced 15-45 line blocks with docstrings or descriptive identifiers
    def _rank_block(b: Dict[str, Any]) -> float:
        score = 10.0
        lc = b.get("line_count", 0)
        if 15 <= lc <= 45:
            score += 15.0
        elif lc < 10 or lc > 70:
            score -= 10.0
        if b.get("docstring"):
            score += 8.0
        # Give higher weight to core architectural names
        name_lower = b.get("name", "").lower()
        if any(k in name_lower for k in ["worker", "pipeline", "service", "handler", "manager", "router", "client"]):
            score += 12.0
        return score

    all_blocks.sort(key=_rank_block, reverse=True)
    selected = all_blocks[:max_blocks]

    return {
        "repo_url": parsed["clean_url"],
        "owner": parsed["owner"],
        "repo": parsed["repo"],
        "branch": parsed["branch"],
        "total_files": len(code_files),
        "total_blocks": len(all_blocks),
        "blocks": selected,
    }
