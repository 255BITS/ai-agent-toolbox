"""Exercise the workflow's actual merge lookup with a local GitHub API stub."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")  # Installed by the CI test matrix.
WORKFLOW = Path(__file__).parents[1] / ".github/workflows/main-merge-prerelease.yml"
REPO = "255BITS/ai-agent-toolbox"
SHA = "013d24df2374086c6cec33fcd4d99f9e0555c5e6"
MERGED = {
    "number": 46,
    "merged_at": "2026-12-26T21:22:49Z",
    "base": {"ref": "main", "repo": {"full_name": REPO}},
    "merge_commit_sha": SHA,
}


@pytest.fixture
def workflow():
    return yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)


def test_only_main_pushes_can_reach_the_publisher(workflow):
    assert workflow["on"] == {"push": {"branches": ["main"]}}
    lookup = workflow["jobs"]["lookup"]
    assert lookup["permissions"] == {"pull-requests": "read"}
    assert lookup["outputs"]["number"] == "${{ steps.merge.outputs.number }}"
    publish = workflow["jobs"]["publish"]
    assert publish["needs"] == "lookup"
    assert publish["if"] == "needs.lookup.outputs.number != ''"
    assert publish["steps"][0]["env"]["MERGE_SHA"] == "${{ github.sha }}"
    assert publish["steps"][0]["env"]["PR_NUMBER"] == "${{ needs.lookup.outputs.number }}"


@pytest.fixture
def lookup(workflow, tmp_path):
    bash, jq = shutil.which("bash"), shutil.which("jq")
    if not bash or not jq:
        pytest.skip("Workflow tests require bash and jq")
    # Isolate PATH so even an unexpected command cannot invoke a real gh.
    (tmp_path / "jq").symlink_to(jq)
    output = tmp_path / "output"
    output.touch()
    stub = r"""
    sleep() { :; }
    gh() {
      [[ "$*" == "api --paginate repos/$GITHUB_REPOSITORY/commits/$GITHUB_SHA/pulls" ]] || return 1
      if [[ ! -e attempted ]]; then
        : > attempted
        echo '[]'
      else
        echo "$PULLS"
        return "$STATUS"
      fi
    }
    """

    def run(pulls, status=0):
        result = subprocess.run(
            [bash, "-eo", "pipefail", "-c", stub + workflow["jobs"]["lookup"]["steps"][0]["run"]],
            cwd=tmp_path,
            env={
                "PATH": str(tmp_path),
                "GITHUB_REPOSITORY": REPO,
                "GITHUB_SHA": SHA,
                "GITHUB_OUTPUT": str(output),
                "PULLS": json.dumps(pulls),
                "STATUS": str(status),
            },
            capture_output=True,
            text=True,
        )
        return result.returncode, output.read_text()

    return run


def test_merge_indexed_after_push(lookup):
    assert lookup([MERGED]) == (0, "number=46\n")


@pytest.mark.parametrize("pulls", [
    [],
    [dict(MERGED, merged_at=None)],
    [dict(MERGED, merge_commit_sha="a" * 40)],
    [dict(MERGED, base={"ref": "develop", "repo": {"full_name": REPO}})],
    [dict(MERGED, base={"ref": "main", "repo": {"full_name": "other/fork"}})],
])
def test_unrelated_pushes_do_not_publish(lookup, pulls):
    assert lookup(pulls) == (0, "")


def test_ambiguous_match_fails_closed(lookup):
    assert lookup([MERGED, dict(MERGED, number=47)]) == (1, "")


def test_api_error_is_not_a_successful_lookup(lookup):
    assert lookup([MERGED], status=1) == (1, "")
