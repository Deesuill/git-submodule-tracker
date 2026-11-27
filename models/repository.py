from dataclasses import dataclass


@dataclass
class Repository:
    name: str
    ssh_url: str
    enabled: bool = True