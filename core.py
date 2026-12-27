"""Exact reconciliation for one closed, contiguous sequence window."""

import itertools
import asyncio
import re
from pathlib import Path
from collections import deque

LIMIT = 8_000_000
BLOCK = 4096
LINE = re.compile(rb"(?:0|[1-9][0-9]{0,15})\r?\n?")


def synthetic(size):
    for i in range(size, 0, -1):
        if i % 10:
            yield i
            if i % 11 == 0:
                yield i


def batches(path, size):
    if path is None:
        for batch in itertools.batched(synthetic(size), BLOCK):
            yield batch
        return
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected a regular file")
    with path.open("rb") as stream:
        batch = []
        while raw := stream.readline(20):
            if not LINE.fullmatch(raw) or raw.endswith(b"\r"):
                raise ValueError("Invalid sequence line")
            batch.append(int(raw))
            if len(batch) == BLOCK:
                yield batch
                batch = []
        if batch:
            yield batch


class Window:
    def __init__(self, start, end):
        if not 0 <= start <= end <= 9007199254740991 or end - start >= LIMIT:
            raise ValueError("Invalid sequence window")
        self.start = start
        self.size = end - start + 1
        self.bits = bytearray((self.size + 7) // 8)
        self.rows = self.unique = 0

    def add(self, batch):
        self.rows += len(batch)
        if self.rows > 2 * LIMIT:
            raise ValueError("Input row limit exceeded")
        for value in batch:
            offset = value - self.start
            if not 0 <= offset < self.size:
                raise ValueError("Sequence outside the declared window")
            slot, bit = divmod(offset, 8)
            mask = 1 << bit
            if not self.bits[slot] & mask:
                self.bits[slot] |= mask
                self.unique += 1

    def report(self):
        samples = []
        opened = None
        for i, byte in enumerate(self.bits):
            if byte == 255 and opened is None:
                continue
            for j in range(8):
                k = i * 8 + j
                if k >= self.size:
                    break
                if byte & (1 << j):
                    if opened is not None:
                        samples.append([opened, self.start + k - 1])
                        opened = None
                        if len(samples) == 16:
                            break
                elif opened is None:
                    opened = self.start + k
            if len(samples) == 16:
                break
        if opened is not None:
            samples.append([opened, self.start + self.size - 1])
        missing = self.size - self.unique
        return dict(
            first=self.start,
            last=self.start + self.size - 1,
            expected=self.size,
            rows=self.rows,
            unique=self.unique,
            duplicates=self.rows - self.unique,
            missing=missing,
            gaps=samples,
            truncated=sum(b - a + 1 for a, b in samples) < missing,
        )


async def reconcile(
    paths: list[Path], first: int, last: int, progress=None, simulate=False
):
    window = Window(first, last)
    if (
        len(paths) > 32
        or (simulate and (paths or first != 1))
        or (not simulate and not paths)
    ):
        raise ValueError("Choose simulation starting at one or 1 to 32 files")
    pending = deque(paths or [None])
    queue = asyncio.Queue(maxsize=4)
    workers = min(4, len(pending))

    async def reader():
        while pending:
            iterator = batches(pending.popleft(), window.size)
            try:
                while (
                    chunk := await asyncio.to_thread(next, iterator, None)
                ) is not None:
                    await queue.put(chunk)
            finally:
                if not iterator.gi_running:
                    iterator.close()
        await queue.put(None)

    async def reduce_rows():
        remaining = workers
        while remaining:
            batch = await queue.get()
            if batch is None:
                remaining -= 1
            else:
                window.add(batch)
                if progress:
                    progress(window.rows)

    try:
        async with asyncio.TaskGroup() as group:
            for _ in range(workers):
                group.create_task(reader())
            group.create_task(reduce_rows())
    except* (OSError, ValueError) as errors:
        raise ValueError(
            "Rejected export. Check syntax, bounds and file access."
        ) from errors
    return await asyncio.to_thread(window.report)
