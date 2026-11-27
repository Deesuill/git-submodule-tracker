from pathlib import Path

from models.repository import Repository
from services.excel_service import ExcelService

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config" / "repositories.xlsx"

def print_repositories(title: str, repositories: list[Repository]):
    print(f"\n{title}")
    print("-" * 70)

    for repository in repositories:
        status = "ENABLED" if repository.enabled else "DISABLED"

        print(f"[{status}] {repository.name} | {repository.ssh_url}")

    print(f"\n Total: {len(repositories)}")
    print(f"Enabled: {sum(r.enabled for r in repositories)}")

def main():
    print("Git Submodule Tracker")
    print("=" * 70)

    try:
        excel_service = ExcelService(CONFIG_FILE)

        clients = excel_service.load_clients()
        tracked = excel_service.load_tracked_repositories()

        print_repositories("CLIENT REPOSITORIES", clients)
        print_repositories("TRACKED REPOSITORIES", tracked)

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nConfiguration error: {error}")

if __name__ == "__main__":
    main()