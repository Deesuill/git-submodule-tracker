
from pathlib import Path

from models.scan_result import ScanResult
from services.excel_service import ExcelService
from services.git_service import GitService, GitServiceError
from services.tracker_service import TrackerService


BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config" / "repositories.xlsx"
CACHE_DIR = BASE_DIR / "cache"


def select_option(
    title: str,
    options: list[str],
) -> int:

    print(f"\n{title}")
    print("-" * 70)

    for index, option in enumerate(options, start=1):
        print(f"{index}. {option}")

    while True:

        try:

            selected = int(input("\nSelect option: "))

            if 1 <= selected <= len(options):
                return selected - 1

        except ValueError:
            pass

        print("Invalid option. Please try again.")


def print_results(results: list[ScanResult]):

    print("\nSCAN RESULTS")
    print("=" * 70)

    for result in results:

        print(f"Client: {result.client_name}")
        print(f"Client branch: {result.client_branch}")
        print(f"Tracked repository: {result.tracked_name}")
        print(f"Tracked branch: {result.tracked_branch}")

        print(
            f"Submodule path: "
            f"{result.submodule_path or '-'}"
        )

        print(
            f"Submodule branch: "
            f"{result.submodule_branch or 'Not specified'}"
        )

        print(
            f"Latest commit: "
            f"{result.latest_commit or '-'}"
        )

        print(
            f"Pinned commit: "
            f"{result.pinned_commit or '-'}"
        )

        ahead = (
            result.commits_ahead
            if result.commits_ahead is not None
            else "-"
        )

        behind = (
            result.commits_behind
            if result.commits_behind is not None
            else "-"
        )

        print(f"Commits ahead: {ahead}")
        print(f"Commits behind: {behind}")
        print(f"Status: {result.status.value}")
        print(f"Message: {result.message}")

        print("-" * 70)


def main():

    print("Git Submodule Tracker")
    print("=" * 70)

    try:

        excel_service = ExcelService(CONFIG_FILE)
        git_service = GitService(timeout=300)

        tracker_service = TrackerService(
            git_service,
            CACHE_DIR,
        )

        clients = [
            repository
            for repository in excel_service.load_clients()
            if repository.enabled
        ]

        tracked = [
            repository
            for repository in excel_service.load_tracked_repositories()
            if repository.enabled
        ]

        if not clients:
            print("No enabled client repositories.")
            return

        if not tracked:
            print("No enabled tracked repositories.")
            return

        # Select tracked repository.

        tracked_index = select_option(
            "SELECT TRACKED REPOSITORY",
            [repository.name for repository in tracked],
        )

        tracked_repository = tracked[tracked_index]

        # Prepare tracked repository.

        print("\nPreparing tracked repository...")

        tracked_repo_path = (
            tracker_service.prepare_tracked_repository(
                tracked_repository,
            )
        )

        tracked_branches = git_service.get_cached_branches(
            tracked_repo_path,
        )

        if not tracked_branches:
            print("No tracked branches found.")
            return

        tracked_branch_names = list(tracked_branches)

        tracked_branch_index = select_option(
            "SELECT TRACKED BRANCH",
            tracked_branch_names,
        )

        tracked_branch = tracked_branch_names[
            tracked_branch_index
        ]

        # Select client repository.

        client_index = select_option(
            "SELECT CLIENT REPOSITORY",
            [repository.name for repository in clients],
        )

        client_repository = clients[client_index]

        # Prepare client repository.

        print("\nPreparing client repository...")

        client_repo_path = (
            tracker_service.prepare_client_repository(
                client_repository,
            )
        )

        client_branches = git_service.get_cached_branches(
            client_repo_path,
        )

        if not client_branches:
            print("No client branches found.")
            return

        client_branch_names = list(client_branches)

        client_branch_index = select_option(
            "SELECT CLIENT BRANCH",
            client_branch_names,
        )

        client_branch = client_branch_names[
            client_branch_index
        ]

        # Scan and compare.

        print("\nScanning repository...")

        results = tracker_service.scan_client_branch(
            client=client_repository,
            client_branch=client_branch,
            client_repo_path=client_repo_path,
            tracked=tracked_repository,
            tracked_branch=tracked_branch,
            tracked_repo_path=tracked_repo_path,
        )

        print_results(results)

    except GitServiceError as error:
        print(f"\nGit error: {error}")

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nApplication error: {error}")

    except (KeyboardInterrupt, EOFError):
        print("\nOperation cancelled.")


if __name__ == "__main__":
    main()
