from pathlib import Path

from models.repository import Repository
from models.submodule import Submodule
from models.scan_result import ScanResult, ScanStatus
from services.git_service import GitService, GitServiceError
from collections import Counter
from collections.abc import Callable

ProgressCallback = Callable[[int, int, str], None]

class TrackerService:
    def __init__(
        self,
        git_service: GitService,
        cache_dir: str | Path,
    ):

        self.git_service = git_service
        self.cache_dir = Path(cache_dir)

        self.client_cache = self.cache_dir / "clients"
        self.tracked_cache = self.cache_dir / "tracked"

    def prepare_tracked_repository(
        self,
        repository: Repository,
    ) -> Path:

        return self.git_service.prepare_tracked_repository(
            repository.ssh_url,
            self.tracked_cache,
        )

    def prepare_client_repository(
        self,
        repository: Repository,
    ) -> Path:

        return self.git_service.prepare_client_repository(
            repository.ssh_url,
            self.client_cache,
        )

    def compare_submodule(
        self,
        result: ScanResult,
        submodule: Submodule,
        tracked_repo_path: Path,
    ) -> ScanResult:

        result.submodule_path = submodule.path
        result.submodule_branch = submodule.branch
        result.pinned_commit = submodule.commit_hash

        # A dot means the same branch as the parent repository.

        configured_branch = submodule.branch

        if configured_branch == ".":
            configured_branch = result.client_branch

        # Check the explicitly configured branch.

        if (
            configured_branch
            and configured_branch != result.tracked_branch
        ):

            result.status = ScanStatus.DIFFERENT_BRANCH
            result.message = (
                f"Configured for branch '{configured_branch}'"
            )

            return result

        # Check whether a pinned commit exists.

        if not result.pinned_commit:

            result.status = ScanStatus.UNKNOWN
            result.message = "Pinned commit not found."

            return result

        # Identical commit hashes.

        if result.pinned_commit == result.latest_commit:

            result.commits_ahead = 0
            result.commits_behind = 0

            result.status = ScanStatus.UP_TO_DATE
            result.message = "Using the latest commit."

            return result

        # Check whether the pinned commit is accessible.

        if not self.git_service.commit_exists(
            tracked_repo_path,
            result.pinned_commit,
        ):

            result.status = ScanStatus.UNKNOWN
            result.message = (
                "Pinned commit could not be verified "
                "in the tracked repository."
            )

            return result

        # Compare commit history.

        try:

            ahead, behind = self.git_service.compare_commits(
                tracked_repo_path,
                result.pinned_commit,
                result.latest_commit,
            )

            result.commits_ahead = ahead
            result.commits_behind = behind

            if ahead == 0 and behind == 0:

                result.status = ScanStatus.UP_TO_DATE
                result.message = "Using the latest commit."

            elif ahead == 0 and behind > 0:

                result.status = ScanStatus.BEHIND
                result.message = f"{behind} commit(s) behind."

            elif ahead > 0 and behind == 0:

                result.status = ScanStatus.AHEAD
                result.message = f"{ahead} commit(s) ahead."

            else:

                result.status = ScanStatus.DIVERGED
                result.message = (
                    f"{ahead} commit(s) ahead, "
                    f"{behind} commit(s) behind."
                )

            if not configured_branch:

                result.message += (
                    " Intended submodule branch is unspecified."
                )

        except GitServiceError as error:

            result.status = ScanStatus.ERROR
            result.message = str(error)

        return result

    def scan_client_branch(
        self,
        client: Repository,
        client_branch: str,
        client_repo_path: Path,
        tracked: Repository,
        tracked_branch: str,
        tracked_repo_path: Path,
    ) -> list[ScanResult]:

        def create_result(
            latest_commit: str | None = None,
        ) -> ScanResult:

            return ScanResult(
                client_name=client.name,
                client_branch=client_branch,
                tracked_name=tracked.name,
                tracked_branch=tracked_branch,
                latest_commit=latest_commit,
            )

        latest_commit = None

        try:

            latest_commit = self.git_service.get_cached_commit(
                tracked_repo_path,
                tracked_branch,
            )

            matches = self.git_service.find_matching_submodules(
                repo_path=client_repo_path,
                client_url=client.ssh_url,
                branch=client_branch,
                tracked_url=tracked.ssh_url,
            )

            if not matches:

                result = create_result(latest_commit)

                result.status = ScanStatus.NOT_FOUND
                result.message = "Matching submodule not found."

                return [result]

            results = []

            for submodule in matches:

                result = create_result(latest_commit)

                result = self.compare_submodule(
                    result,
                    submodule,
                    tracked_repo_path,
                )

                results.append(result)

            return results

        except GitServiceError as error:

            result = create_result(latest_commit)

            result.status = ScanStatus.ERROR
            result.message = str(error)

            return [result]

    
    def scan_client(
        self,
        client: Repository,
        tracked: Repository,
        tracked_branch: str,
        tracked_repo_path: Path,
        on_progress: Callable[[str], None] | None = None,
    ) -> list[ScanResult]:

        results = []

        def report(message: str):
            if on_progress:
                on_progress(message)

        try:

            report("Preparing repository cache...")

            client_repo_path = self.prepare_client_repository(
                client
            )

            branches = self.git_service.get_cached_branches(
                client_repo_path
            )

            if not branches:

                return [
                    ScanResult(
                        client_name=client.name,
                        client_branch="-",
                        tracked_name=tracked.name,
                        tracked_branch=tracked_branch,
                        status=ScanStatus.UNKNOWN,
                        message="No client branches found.",
                    )
                ]

            total_branches = len(branches)

            for index, branch in enumerate(
                branches, start=1
            ):

                report(
                    f"Branch {index}/{total_branches}: "
                    f"{branch}"
                )

                branch_results = self.scan_client_branch(
                    client=client,
                    client_branch=branch,
                    client_repo_path=client_repo_path,
                    tracked=tracked,
                    tracked_branch=tracked_branch,
                    tracked_repo_path=tracked_repo_path,
                )

                results.extend(branch_results)

        except (GitServiceError, OSError) as error:

            results.append(
                ScanResult(
                    client_name=client.name,
                    client_branch="-",
                    tracked_name=tracked.name,
                    tracked_branch=tracked_branch,
                    status=ScanStatus.ERROR,
                    message=str(error),
                )
            )

        return results


    
    def scan_all_clients(
        self,
        clients: list[Repository],
        tracked: Repository,
        tracked_branch: str,
        tracked_repo_path: Path,
        on_progress: ProgressCallback | None = None,
    ) -> list[ScanResult]:

        enabled_clients = [
            client for client in clients
            if client.enabled
        ]

        results = []
        total_clients = len(enabled_clients)

        self.git_service.get_cached_commit(
            tracked_repo_path,
            tracked_branch,
        )

        def report(completed: int, message: str):

            if on_progress:

                on_progress(
                    completed,
                    total_clients,
                    message,
                )

        for index, client in enumerate(
            enabled_clients, start=1
        ):

            prefix = (
                f"[{index}/{total_clients}] "
                f"{client.name}"
            )

            report(index - 1, f"{prefix}: Starting scan")

            client_results = self.scan_client(
                client=client,
                tracked=tracked,
                tracked_branch=tracked_branch,
                tracked_repo_path=tracked_repo_path,
                on_progress=lambda message: report(
                    index - 1,
                    f"{prefix}: {message}",
                ),
            )

            results.extend(client_results)

            report(index, f"{prefix}: Completed")

        report(total_clients, "Scan completed.")

        return results


    @staticmethod
    def filter_results(results: list[ScanResult], statuses: list[ScanStatus] | None = None) -> list[ScanResult]:
        if statuses is None:
            return results

        allowed_statuses = set(statuses)

        return [
            result for result in results
            if result.status in allowed_statuses
        ]

    @staticmethod
    def get_summary(
        results: list[ScanResult],
    ) -> dict[str, int]:

        status_counts = Counter(
            result.status for result in results
        )

        return {
            "total_results": len(results),
            **{
                status.value: status_counts.get(status, 0)
                for status in ScanStatus
            },
        }

    @staticmethod
    def filter_results(
        results: list[ScanResult],
        statuses: list[ScanStatus] | None = None,
    ) -> list[ScanResult]:

        if statuses is None:
            return results

        allowed_statuses = set(statuses)

        return [
            result for result in results
            if result.status in allowed_statuses
        ]
