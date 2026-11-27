
import os
import re
import posixpath
import subprocess

from urllib.parse import urlsplit
from models.submodule import Submodule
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

    @staticmethod
    def normalize_url(url: str) -> str:
        url = url.strip()

        if "://" in url:
            parsed = urlsplit(url)
            host = parsed.hostname or ""
            path = parsed.path
        elif ":" in url:
            host_part, path = url.split(":", 1)
            host = host_part.split("@")[-1]
        else:
            raise GitServiceError(f"Unsupported repository URL: {url}")

        path = path.strip("/").removesuffix(".git")

        return f"{host}/{path}".lower()

    def resolve_submodule_url(self, parent_url: str, submodule_url: str) -> str:
        if not submodule_url.startswith(("./", "../")):
            return self.normalize_url(submodule_url)

        parent = self.normalize_url(parent_url)
        host, path = parent.split("/", 1)

        resolved_path = posixpath.normpath(posixpath.join(path, submodule_url))

        return (f"{host}/{resolved_path}".removesuffix(".git").lower())
    
    def get_cache_path(self, ssh_url: str, cache_dir: str | Path) -> Path:
        normalized = self.normalize_url(ssh_url)

        match = re.fullmatch(r"github\.com/([\w.-]+)/([\w.-]+)",normalized)

        if not match:
            raise GitServiceError(f"Unsupported GitHub repository: {ssh_url}")

        organization, repository = match.groups()

        if organization in (".", "..") or repository in (".", ".."):
            raise GitServiceError("Invalid repository path.")

        return (Path(cache_dir) / organization / f"{repository}.git")

    def prepare_client_repository(self, ssh_url: str, cache_dir: str | Path,) -> Path:
        repo_path = self.get_cache_path(ssh_url, cache_dir).resolve()

        if not repo_path.exists():
            repo_path.parent.mkdir(parents=True, exist_ok=True)

            print(f"Creating cache: {repo_path.name}")

            self._run_git([
                "clone",
                "--bare",
                "--depth=1",
                "--filter=blob:none",
                "--no-single-branch",
                "--no-tags",
                "--",
                ssh_url,
                str(repo_path),
            ])
        else:
            print(f"Updating cache: {repo_path.name}")

            self._run_git([
                "-C", str(repo_path),
                "fetch",
                "--prune",
                "--depth=1",
                "--filter=blob:none",
                "--no-tags",
                "--no-recurse-submodules",
                "origin",
                "+refs/heads/*:refs/heads/*",
            ])
        return repo_path

    def get_cached_branches(self, repo_path: str | Path) -> dict[str, str]:
        output = self._run_git([
            "-C", str(repo_path),
            "for-each-ref",
            "--format=%(objectname)%09%(refname:short)",
            "refs/heads/",
        ])

        branches = {}

        for line in output.splitlines():
            commit_hash, branch = line.split("\t", 1)
            branches[branch] = commit_hash
        return dict(sorted(branches.items()))

    def get_submodule_commit(self, repo_path: str | Path, branch: str, submodule_path: str,) -> str | None:
        output = self._run_git([
            "-C", str(repo_path),
            "--literal-pathspecs",
            "ls-tree",
            f"refs/heads/{branch}",
            "--",
            submodule_path,
        ])

        if not output:
            return None

        for line in output.splitlines():
            metadata, _ = line.split("\t", 1)
            mode, object_type, commit_hash = metadata.split()

            if mode == "160000" and object_type == "commit":
                return commit_hash
        return None

    
    def get_submodules(self, repo_path: str | Path, branch: str) -> list[Submodule]:
        reference = f"refs/heads/{branch}"

        exists = self._run_git([
            "-C", str(repo_path),
            "ls-tree",
            reference,
            "--",
            ".gitmodules",
        ])

        if not exists:
            return []

        output = self._run_git([
            "-C", str(repo_path),
            "config",
            "--null",
            "--blob",
            f"{reference}:.gitmodules",
            "--list",
        ])

        entries = {}

        for entry in output.split("\0"):
            if not entry:
                continue

            key, separator, value = entry.partition("\n")

            if not separator:
                continue
            if not key.startswith("submodule."):
                continue

            name, field = key.removeprefix("submodule.").rsplit(".", 1)

            entries.setdefault(name, {})[field] = value

        submodules = []

        for name, values in entries.items():
            path = values.get("path")
            url = values.get("url")

            if not path or not url:
                continue

            commit_hash = self.get_submodule_commit(repo_path,branch,path)
            submodule = Submodule(name=name, path=path, url=url, branch=values.get("branch"), commit_hash=commit_hash)
            submodules.append(submodule)
        return submodules


    def find_matching_submodules(self, repo_path: str | Path, client_url: str, branch: str, tracked_url: str,) -> list[Submodule]:
        tracked_normalized = self.normalize_url(tracked_url)
        submodules = self.get_submodules(repo_path, branch)

        matching = []

        for submodule in submodules:
            try:
                normalized = self.resolve_submodule_url(client_url, submodule.url,)
            except GitServiceError:
                continue

            if normalized == tracked_normalized:
                matching.append(submodule)
        return matching

    def prepare_tracked_repository(self, ssh_url: str, cache_dir: str | Path) -> Path:
        repo_path = self.get_cache_path(ssh_url, cache_dir).resolve()

        if not repo_path.exists():
            repo_path.parent.mkdir(parents=True, exist_ok=True)

            print(f"Creating tracked cache: {repo_path.name}")

            self._run_git([
                "clone",
                "--bare",
                "--filter=blob:none",
                "--no-tags",
                "--",
                ssh_url,
                str(repo_path),
            ])
        else:
            print(f"Updating tracked cache: {repo_path.name}")

            self._run_git([
                "-C", str(repo_path),
                "fetch",
                "--prune",
                "--filter=blob:none",
                "--no-tags",
                "--no-recurse-submodules",
                "origin",
                "+refs/heads/*:refs/heads/*",
            ])
        return repo_path

    def get_cached_commit(self, repo_path: str | Path, branch: str,) -> str:
        return self._run_git([
            "-C", str(repo_path),
            "rev-parse",
            "--verify",
            f"refs/heads/{branch}^{{commit}}",
        ])

    def commit_exists(self, repo_path: str | Path, commit_hash: str,) -> bool:
        try:
            object_type = self._run_git([
                "-C", str(repo_path),
                "cat-file",
                "-t",
                commit_hash,
            ])
            return object_type == "commit"
        except GitServiceError:
            return False

    def compare_commits(self, repo_path: str | Path, pinned_commit: str, latest_commit: str,) -> tuple[int, int]:
        output = self._run_git([
            "-C", str(repo_path),
            "rev-list",
            "--left-right",
            "--count",
            f"{pinned_commit}...{latest_commit}",
        ])

        ahead, behind = map(int, output.split())
        return ahead, behind
