
from pathlib import Path

from services.excel_service import ExcelService
from services.git_service import GitService, GitServiceError


BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config" / "repositories.xlsx"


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
        git_service = GitService()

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

        print(f"\nEnabled clients: {len(clients)}")
        print(f"Enabled tracked repositories: {len(tracked)}")

        if not tracked:
            print("No enabled tracked repositories found.")
            return

        repository_index = select_option(
            "SELECT TRACKED REPOSITORY",
            [repository.name for repository in tracked],
        )

        repository = tracked[repository_index]

        print(f"\nRepository: {repository.name}")
        print(f"SSH URL: {repository.ssh_url}")

        print("\nRetrieving remote branches...")

        branches = git_service.get_remote_branches(
            repository.ssh_url
        )

        if not branches:
            print("No branches found.")
            return

        branch_names = list(branches.keys())

        branch_index = select_option(
            "SELECT BRANCH",
            branch_names,
        )

        selected_branch = branch_names[branch_index]

        latest_commit = git_service.get_latest_commit(
            repository.ssh_url,
            selected_branch,
        )

        print("\nTRACKED REPOSITORY INFORMATION")
        print("=" * 70)
        print(f"Repository: {repository.name}")
        print(f"Branch: {selected_branch}")
        print(f"Latest commit: {latest_commit}")
        print(f"Short commit: {latest_commit[:7]}")

    except GitServiceError as error:
        print(f"\nGit error: {error}")

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nConfiguration error: {error}")

    except (KeyboardInterrupt, EOFError):
        print("\nOperation cancelled.")


if __name__ == "__main__":
    main()
