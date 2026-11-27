
import os
import subprocess
from pathlib import Path

class GitServiceError(Exception):
    pass

class GitService:
    def __init__(self, timeout: int = 60):
        self.timeout = timeout

    def _run_git(self, arguments: list[str], cwd: str | Path | None = None) -> str:
        command = ["git", *arguments]

        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_SSH_COMMAND"] = ("ssh -o BatchMode=yes -o ConnectTimeout=15")

        try:
            result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=self.timeout, env=env, check=True)
            return result.stdout.strip()
        except subprocess.CalledProcessError as error:
            message = error.stderr.strip() or error.stdout.strip()
            raise GitServiceError(f"Git command failed: {message}") from error
        except subprocess.TimeoutExpired as error:
            raise GitServiceError(f"Git command timed out after {self.timeout} seconds.") from error
        except FileNotFoundError as error:
            raise GitServiceError("Git executable was not found.") from error

    def check_access(self, ssh_url: str) -> bool:
        self._run_git(["ls-remote", "--", ssh_url])
        return True

    def get_remote_branches(self, ssh_url: str) -> dict[str, str]:
        output = self._run_git(["ls-remote", "--heads", "--", ssh_url])

        branches = {}

        for line in output.splitlines():
            commit_hash, reference = line.split("\t", 1)
            branch_name = reference.removeprefix("refs/heads/")
            branches[branch_name] = commit_hash
        return dict(sorted(branches.items()))

    def get_latest_commit(self, ssh_url: str, branch: str) -> str:
        branches = self.get_remote_branches(ssh_url)

        if branch not in branches:
            raise GitServiceError(f"Branch '{branch}' not found in {ssh_url}")
        return branches[branch]
