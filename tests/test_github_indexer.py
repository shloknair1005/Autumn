"""Unit tests for GitHub repository indexer and AST parser."""

from pathlib import Path
import pytest
from shared.github_indexer import (
    parse_github_url,
    scan_code_files,
    extract_code_blocks_from_file,
    _extract_python_ast,
    _extract_generic_blocks,
)


def test_parse_github_url_standard():
    res = parse_github_url("https://github.com/pallets/flask")
    assert res["owner"] == "pallets"
    assert res["repo"] == "flask"
    assert res["branch"] == "main"
    assert res["subpath"] == ""
    assert res["clean_url"] == "https://github.com/pallets/flask"


def test_parse_github_url_with_git_suffix():
    res = parse_github_url("https://github.com/psf/requests.git")
    assert res["owner"] == "psf"
    assert res["repo"] == "requests"
    assert res["clean_url"] == "https://github.com/psf/requests"


def test_parse_github_url_with_branch_and_subpath():
    res = parse_github_url("https://github.com/tiangolo/fastapi/tree/master/fastapi/routing")
    assert res["owner"] == "tiangolo"
    assert res["repo"] == "fastapi"
    assert res["branch"] == "master"
    assert res["subpath"] == "fastapi/routing"


def test_parse_github_url_ssh():
    res = parse_github_url("git@github.com:octocat/Hello-World.git")
    assert res["owner"] == "octocat"
    assert res["repo"] == "Hello-World"
    assert res["clean_url"] == "https://github.com/octocat/Hello-World"


def test_parse_github_url_invalid():
    with pytest.raises(ValueError):
        parse_github_url("https://notgithub.com/justonepart")


def test_scan_code_files_filtering(tmp_path: Path):
    # Setup mock repo tree
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "worker.py").write_text("def run(): pass\n" * 10)
    (tmp_path / "src" / "client.ts").write_text("export function connect() {}\n" * 10)

    # Ignored directories
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "dep.js").write_text("console.log('vendor');\n" * 10)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_worker.py").write_text("def test_it(): pass\n" * 10)

    # Ignored file prefixes/suffixes
    (tmp_path / "src" / "test_mock.py").write_text("def test(): pass\n" * 10)
    (tmp_path / "src" / "worker.spec.ts").write_text("describe('test', () => {});\n" * 10)

    files = scan_code_files(tmp_path)
    rel_names = [f.name for f in files]

    assert "worker.py" in rel_names
    assert "client.ts" in rel_names
    assert "dep.js" not in rel_names
    assert "test_worker.py" not in rel_names
    assert "test_mock.py" not in rel_names
    assert "worker.spec.ts" not in rel_names


def test_extract_python_ast_blocks(tmp_path: Path):
    code = '''"""Module docstring."""

import os

class PipelineWorker:
    """Manages asynchronous batch processing."""
    def __init__(self, name: str):
        self.name = name
        self.active = True

    def process_item(self, item_id: str) -> dict:
        """Process an individual work unit."""
        data = {"id": item_id, "status": "processed"}
        print(f"Item {item_id} done")
        return data

def standalone_orchestrator(queue_name: str) -> None:
    """Dispatches jobs to workers."""
    print("Starting queue listener")
    worker = PipelineWorker(queue_name)
    item = worker.process_item("item-123")
    print(f"Processed: {item}")
    return None
'''
    py_file = tmp_path / "worker.py"
    py_file.write_text(code, encoding="utf-8")

    blocks = extract_code_blocks_from_file(py_file, tmp_path)
    assert len(blocks) >= 2

    names = [b["name"] for b in blocks]
    assert "standalone_orchestrator" in names

    orch_block = next(b for b in blocks if b["name"] == "standalone_orchestrator")
    assert orch_block["language"] == "python"
    assert orch_block["line_start"] == 17
    assert "Dispatches jobs to workers." in orch_block["docstring"]
    assert "PipelineWorker(queue_name)" in orch_block["code"]


def test_extract_generic_blocks(tmp_path: Path):
    ts_code = '''
export async function initializeGateway(port: number): Promise<void> {
    console.log("Listening on port", port);
    const server = createServer();
    await server.listen(port);
    return;
}

export class EventBroker {
    constructor() {
        this.events = [];
    }
}
'''
    ts_file = tmp_path / "gateway.ts"
    ts_file.write_text(ts_code, encoding="utf-8")

    blocks = extract_code_blocks_from_file(ts_file, tmp_path)
    assert len(blocks) >= 1

    fn_block = next(b for b in blocks if b["name"] == "initializeGateway")
    assert fn_block["language"] == "typescript"
    assert fn_block["line_start"] == 2
    assert "initializeGateway" in fn_block["code"]
