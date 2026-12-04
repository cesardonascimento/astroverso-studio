from dataclasses import dataclass


@dataclass(frozen=True)
class Tool:
    name: str
    label: str
    url: str
    uses_gpu: bool
