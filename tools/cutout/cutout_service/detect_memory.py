from pathlib import Path

MEMINFO = Path("/proc/meminfo")
CGROUP_LIMIT = Path("/sys/fs/cgroup/memory.max")
CGROUP_USAGE = Path("/sys/fs/cgroup/memory.current")
MEGABYTE = 1024 * 1024


class DetectMemory:
    def execute(self) -> int | None:
        available = self._meminfo_available()
        limit = self._cgroup_free()
        candidates = [value for value in (available, limit) if value is not None]
        return min(candidates) if candidates else None

    def _meminfo_available(self) -> int | None:
        if not MEMINFO.exists():
            return None
        for line in MEMINFO.read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
        return None

    def _cgroup_free(self) -> int | None:
        if not CGROUP_LIMIT.exists() or not CGROUP_USAGE.exists():
            return None
        limit = CGROUP_LIMIT.read_text().strip()
        if limit == "max":
            return None
        return (int(limit) - int(CGROUP_USAGE.read_text().strip())) // MEGABYTE
