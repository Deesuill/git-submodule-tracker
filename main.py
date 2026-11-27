
from pathlib import Path

from services.excel_service import ExcelService
from services.git_service import GitService, GitServiceError


BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config" / "repositories.xlsx"
CLIENT_CACHE = BASE_DIR / "cache" / "clients"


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


def main():

    print("Git Submodule Tracker")
    print("=" * 70)

    try:

        excel_service = ExcelService(CONFIG_FILE)
        git_service = GitService(timeout=300)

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

        # Select tracked repository

        tracked_index = select_option(
            "SELECT TRACKED REPOSITORY",
            [repository.name for repository in tracked],
        )

        tracked_repository = tracked[tracked_index]

        tracked_branches = git_service.get_remote_branches(
            tracked_repository.ssh_url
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

        # Select client repository

        client_index = select_option(
            "SELECT CLIENT REPOSITORY",
            [repository.name for repository in clients],
        )

        client_repository = clients[client_index]

        # Prepare client cache

        print("\nPreparing client repository...")

        repo_path = git_service.prepare_client_repository(
            client_repository.ssh_url,
            CLIENT_CACHE,
        )

        # Select client branch

        client_branches = git_service.get_cached_branches(
            repo_path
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

        # Detect matching submodules

        print("\nSearching for matching submodules...")

        matches = git_service.find_matching_submodules(
            repo_path=repo_path,
            client_url=client_repository.ssh_url,
            branch=client_branch,
            tracked_url=tracked_repository.ssh_url,
        )

        latest_commit = git_service.get_latest_commit(
            tracked_repository.ssh_url,
            tracked_branch,
        )

        # Display results

        print("\nSCAN RESULTS")
        print("=" * 70)

        print(f"Client: {client_repository.name}")
        print(f"Client branch: {client_branch}")
        print(f"Tracked repository: {tracked_repository.name}")
        print(f"Tracked branch: {tracked_branch}")
        print(f"Latest commit: {latest_commit}")

        if not matches:
            print("\nNo matching submodules found.")
            return

        print(f"\nMatching submodules: {len(matches)}")

        for submodule in matches:

            print("-" * 70)

            print(f"Name: {submodule.name}")
            print(f"Path: {submodule.path}")
            print(f"URL: {submodule.url}")
            print(
                f"Configured branch: "
                f"{submodule.branch or 'Not specified'}"
            )
            print(
                f"Pinned commit: "
                f"{submodule.commit_hash or 'Not found'}"
            )

            if not submodule.commit_hash:
                status = "UNKNOWN"

            elif submodule.commit_hash == latest_commit:
                status = "UP TO DATE"

            else:
                status = "DIFFERENT COMMIT"

            print(f"Status: {status}")

    except GitServiceError as error:
        print(f"\nGit error: {error}")

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nApplication error: {error}")

    except (KeyboardInterrupt, EOFError):
        print("\nOperation cancelled.")


if __name__ == "__main__":
    main()
