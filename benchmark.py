"""Measure local reconciliation with warm filesystem caches."""

import tempfile, time, asyncio, statistics
from pathlib import Path
from core import reconcile, synthetic


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        files = [Path(tmp) / str(n) for n in range(4)]
        for k, path in enumerate(files):
            with path.open("w", encoding="ascii") as out:
                out.writelines(f"{n}\n" for n in synthetic(1000000) if n % 4 == k)
        times = []
        for _ in range(5):
            start = time.perf_counter()
            r = await reconcile(files, 1, 1000000)
            times.append(time.perf_counter() - start)
            assert (r["missing"], r["duplicates"]) == (100000, 81819)
        print(r, times, r["rows"] / statistics.median(times))


if __name__ == "__main__":
    asyncio.run(main())
