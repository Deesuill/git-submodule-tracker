
# Git Submodule Tracker

A lightweight Python desktop application for monitoring
Git submodule commits across multiple client repositories.

## Version

v0.1.0

## Purpose

Git Submodule Tracker helps developers identify client
repositories that reference outdated commits of shared
repositories, particularly Odoo module repositories.

The application is local and read-only. It does not
modify, commit or push changes to remote repositories.

## Features

- Excel-based repository configuration
- GitHub authentication through SSH
- Automatic remote branch detection
- Submodule detection across client branches
- Commit ancestry comparison
- Ahead and behind commit counts
- Multiple client repository scanning
- Lightweight local Git caching
- Tkinter desktop interface
- Background scanning
- Scan progress reporting
- Result filtering
- Sortable result columns
- Detailed comparison information
- Repository-level error isolation

## Requirements

- Ubuntu or another compatible Linux distribution
- Python 3.10 or newer
- Git
- Tkinter
- OpenPyXL
- GitHub SSH access to configured repositories

## Installation

Install system dependencies:

    sudo apt update
    sudo apt install git python3 python3-venv python3-tk

Clone the project and enter its directory.

Create a virtual environment:

    python3 -m venv .venv
    source .venv/bin/activate

Install Python dependencies:

    pip install -r requirements.txt

## Configuration

Create the following file:

    config/repositories.xlsx

The workbook must contain two worksheets:

1. Clients
2. Tracked Repositories

Both worksheets must contain these columns:

| Name | SSH URL | Enabled |
|------|---------|---------|
| Example | git@github.com:org/repo.git | TRUE |

The Clients worksheet contains repositories to scan.

The Tracked Repositories worksheet contains shared
repositories that should be detected as submodules.

Use FALSE to temporarily disable a repository.

The Excel configuration is excluded from Git because
it may contain private repository information.

## SSH Authentication

Verify GitHub authentication:

    ssh -T git@github.com

Verify access to a configured repository:

    git ls-remote --heads git@github.com:org/repo.git

If using passphrase-protected SSH keys, ensure the keys
are available through your SSH agent.

## Running the Application

From the project directory:

    source .venv/bin/activate
    python main.py

Alternatively, launch the application through a
configured desktop entry.

## Usage

1. Select a tracked repository.
2. Select the branch to monitor.
3. Press Scan clients.
4. Review the scan results.
5. Filter results by status.
6. Click column headings to sort results.
7. Select a result to inspect its details.

Use Reload Excel after modifying the repository
configuration.

## Result Statuses

| Status | Description |
|--------|-------------|
| UP TO DATE | Commit matches the selected branch tip |
| BEHIND | Commit is an ancestor of the selected branch tip |
| AHEAD | Commit is a descendant of the selected branch tip |
| DIVERGED | Both sides contain exclusive commits |
| DIFFERENT BRANCH | Submodule configured for another branch |
| NOT FOUND | Matching submodule was not detected |
| UNKNOWN | Commit relationship could not be verified |
| ERROR | Repository or Git operation failed |

## Repository Cache

Client repositories use shallow partial bare clones.

Tracked repositories use partial bare clones with
complete reachable branch history.

No source checkout or submodule initialization is
performed.

Partial cloning requires remote server support.

The local cache is stored in:

    cache/clients/
    cache/tracked/

Existing cached repositories are refreshed on each scan.

The cache is excluded from Git and can be rebuilt
if necessary.

Close the application before manually deleting a cache.

## Architecture

    git-submodule-tracker/
    ├── main.py
    ├── requirements.txt
    ├── README.md
    ├── .gitignore
    ├── config/
    │   └── repositories.xlsx
    ├── models/
    │   ├── repository.py
    │   ├── submodule.py
    │   └── scan_result.py
    ├── services/
    │   ├── excel_service.py
    │   ├── git_service.py
    │   └── tracker_service.py
    ├── ui/
    │   └── main_window.py
    └── cache/

## Limitations

- Direct submodules only
- Standard GitHub repository URLs
- Sequential repository scanning
- No persistent scan result history
- No automatic submodule updates
- No automatic commits or pushes
- No cancellation of an active scan
- Unreachable commits may return UNKNOWN

When a submodule branch is unspecified, the intended
branch cannot always be determined reliably.

Review commit comparisons before updating a client.

## Security

The application uses existing SSH authentication.

It does not require GitHub API tokens or passwords
stored in the Excel configuration.

Private repository configuration and cached Git
repositories must not be committed to source control.

## Release

v0.1.0 - Initial MVP release.
