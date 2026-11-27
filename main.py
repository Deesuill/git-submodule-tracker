
from pathlib import Path

from models.scan_result import ScanResult, ScanStatus
from services.excel_service import ExcelService
from services.git_service import GitService, GitServiceError
from services.tracker_service import TrackerService


BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config" / "repositories.xlsx"
CACHE_DIR = BASE_DIR / "cache"


def select_option(title: str, options: list[str]) -> int:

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


def print_summary(summary: dict[str, int]):

    print("\nSCAN SUMMARY")
    print("=" * 70)

    print(f"Total results: {summary['total_results']}")
    print("-" * 70)

    for status in ScanStatus:

        count = summary.get(status.value, 0)

        print(f"{status.value:<20} {count:>5}")

    print("=" * 70)


def print_results(results: list[ScanResult]):

    if not results:
        print("\nNo results to display.")
        return

    print("\nSCAN RESULTS")
    print("=" * 116)

    print(
        f"{'#':<4}"
        f"{'Client':<24}"
        f"{'Branch':<20}"
        f"{'Pinned':<10}"
        f"{'Latest':<10}"
        f"{'Ahead':>7}"
        f"{'Behind':>8}  "
        f"{'Status':<20}"
    )

    print("-" * 116)

    for index, result in enumerate(results, start=1):

        pinned = (
            result.pinned_commit[:7]
            if result.pinned_commit
            else "-"
        )

        latest = (
            result.latest_commit[:7]
            if result.latest_commit
            else "-"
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

        print(
            f"{index:<4}"
            f"{result.client_name[:23]:<24}"
            f"{result.client_branch[:19]:<20}"
            f"{pinned:<10}"
            f"{latest:<10}"
            f"{str(ahead):>7}"
            f"{str(behind):>8}  "
            f"{result.status.value:<20}"
        )

    print("=" * 116)
    print(f"Displayed results: {len(results)}")


def print_result_details(result: ScanResult):

    print("\nRESULT DETAILS")
    print("=" * 70)

    print(f"Client: {result.client_name}")
    print(f"Client branch: {result.client_branch}")
    print(f"Tracked repository: {result.tracked_name}")
    print(f"Tracked branch: {result.tracked_branch}")
    print(f"Submodule path: {result.submodule_path or '-'}")
    print(f"Submodule branch: {result.submodule_branch or '-'}")
    print(f"Pinned commit: {result.pinned_commit or '-'}")
    print(f"Latest commit: {result.latest_commit or '-'}")
    print(f"Commits ahead: {result.commits_ahead}")
    print(f"Commits behind: {result.commits_behind}")
    print(f"Status: {result.status.value}")
    print(f"Message: {result.message}")

    print("=" * 70)


def results_menu(
    tracker_service: TrackerService,
    results: list[ScanResult],
):

    displayed_results = results

    print_summary(tracker_service.get_summary(results))
    print_results(displayed_results)

    while True:

        option = select_option(
            "RESULTS MENU",
            [
                "Show all results",
                "Show matching submodules",
                "Show behind",
                "Show up to date",
                "Show ahead or diverged",
                "Show different branches",
                "Show unknown or errors",
                "Inspect result details",
                "Show summary",
                "Exit",
            ],
        )

        if option == 0:

            displayed_results = results

        elif option == 1:

            displayed_results = [
                result for result in results
                if result.submodule_path is not None
            ]

        elif option == 2:

            displayed_results = tracker_service.filter_results(
                results,
                [ScanStatus.BEHIND],
            )

        elif option == 3:

            displayed_results = tracker_service.filter_results(
                results,
                [ScanStatus.UP_TO_DATE],
            )

        elif option == 4:

            displayed_results = tracker_service.filter_results(
                results,
                [
                    ScanStatus.AHEAD,
                    ScanStatus.DIVERGED,
                ],
            )

        elif option == 5:

            displayed_results = tracker_service.filter_results(
                results,
                [ScanStatus.DIFFERENT_BRANCH],
            )

        elif option == 6:

            displayed_results = tracker_service.filter_results(
                results,
                [
                    ScanStatus.UNKNOWN,
                    ScanStatus.ERROR,
                ],
            )

        elif option == 7:

            if not displayed_results:
                print("No displayed results to inspect.")
                continue

            try:

                index = int(
                    input("\nEnter result number: ")
                ) - 1

                if not 0 <= index < len(displayed_results):
                    print("Invalid result number.")
                    continue

                print_result_details(
                    displayed_results[index]
                )

            except ValueError:
                print("Invalid result number.")

            continue

        elif option == 8:

            print_summary(
                tracker_service.get_summary(results)
            )

            continue

        elif option == 9:

            break

        print_results(displayed_results)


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

        print(f"Enabled clients: {len(clients)}")
        print(f"Enabled tracked repositories: {len(tracked)}")

        # Select tracked repository.

        repository_index = select_option(
            "SELECT TRACKED REPOSITORY",
            [repository.name for repository in tracked],
        )

        tracked_repository = tracked[repository_index]

        # Prepare tracked repository cache.

        print("\nPreparing tracked repository...")

        tracked_repo_path = (
            tracker_service.prepare_tracked_repository(
                tracked_repository
            )
        )

        branches = git_service.get_cached_branches(
            tracked_repo_path
        )

        if not branches:
            print("No tracked branches found.")
            return

        branch_names = list(branches)

        # Select tracked branch.

        branch_index = select_option(
            "SELECT TRACKED BRANCH",
            branch_names,
        )

        tracked_branch = branch_names[branch_index]
        latest_commit = branches[tracked_branch]

        print("\nSCAN CONFIGURATION")
        print("=" * 70)
        print(f"Tracked repository: {tracked_repository.name}")
        print(f"Tracked branch: {tracked_branch}")
        print(f"Latest commit: {latest_commit}")
        print(f"Clients to scan: {len(clients)}")

        # Scan all clients.

        print("\nStarting scan...")

        results = tracker_service.scan_all_clients(
            clients=clients,
            tracked=tracked_repository,
            tracked_branch=tracked_branch,
            tracked_repo_path=tracked_repo_path,
        )

        print("\nScan completed.")

        # Display results and filters.

        results_menu(
            tracker_service,
            results,
        )

    except GitServiceError as error:
        print(f"\nGit error: {error}")

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nApplication error: {error}")

    except (KeyboardInterrupt, EOFError):
        print("\nOperation cancelled.")


if __name__ == "__main__":
    main()
