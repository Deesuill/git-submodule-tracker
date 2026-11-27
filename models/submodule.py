from dataclasses import dataclass

@dataclass
class Submodule:
    name: str
    path: str
    url: str
    branch: str | None = None
    commit_hash: str | None = None
