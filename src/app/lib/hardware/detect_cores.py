import os


class DetectCores:
    def execute(self) -> int:
        return len(os.sched_getaffinity(0))
