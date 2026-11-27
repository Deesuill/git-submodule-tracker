
from dataclasses import dataclass
from enum import Enum


class ScanStatus(str, Enum):
    UP_TO_DATE = "UP TO DATE"
    BEHIND = "BEHIND"
    AHEAD = "AHEAD"
    DIVERGED = "DIVERGED"
    DIFFERENT_BRANCH = "DIFFERENT BRANCH"
    NOT_FOUND = "NOT FOUND"
    UNKNOWN = "UNKNOWN"
    ERROR = "ERROR"


@dataclass
class ScanResult:
    client_name: str
    client_branch: str
    tracked_name: str
    tracked_branch: str

    submodule_path: str | None = None
    submodule_branch: str | None = None

    pinned_commit: str | None = None
    latest_commit: str | None = None

    commits_ahead: int | None = None
    commits_behind: int | None = None

    status: ScanStatus = ScanStatus.UNKNOWN
    message: str = ""
