# How 99 audit rows can hide 10 missing events

A collector owes you 100 events. Its export contains 99 rows. How many events should you look for? In the small example below, the answer is ten. Nine repeated deliveries make the file look almost complete.

AI generated this walkthrough, the implementation and the synthetic examples. The reported measurements come from local executions. The optional editorial image is AI-generated, and the blueprint and terminal replay were drawn with Python.

[INSERT_COVER_IMAGE]

*AI-generated editorial illustration of a gap in a data bus. The hardware is illustrative.*

## Start with a question the export can answer

Imagine that a producer closed a batch covering sequence numbers 301 through 306. The first collector delivered 304, 301 and 304. The second delivered 305, 303 and 301. Six rows arrived for six expected positions. Even a perfect row-count check would give the operator no reason to investigate.

Sort the distinct numbers on paper. Only 301, 303, 304 and 305 remain. The first missing position, 302, sits inside the observations. The other, 306, lies beyond the largest value in either file. Any check that infers its upper bound from the observed maximum would miss it.

That last detail determines the interface of Gap Spool. The operator provides a closed interval from an independent producer record. Each file supplies only the identifiers that reached storage. This also lets an operator work without copying message bodies, usernames or authorization details into a diagnostic report.

Repository: https://github.com/D3FAULT-web/gap-spool

## Reproduce the discrepancy

Use Python 3.12 in an activated virtual environment. From the repository root, run

```sh
python -m pip install -r requirements.txt
python cli.py audit --simulate --json
```

The generator walks backward from 100, omits multiples of ten and emits a second copy of every remaining multiple of eleven. That leaves 90 distinct IDs and nine extra deliveries. The output contains 99 rows and ten missing positions. Reverse order makes a useful test because an implementation that closes a gap as soon as it sees a larger number would report too early.

[INSERT_CLI_DEMO.gif]

*Python-rendered replay of the CLI using a shorter 30-position synthetic window. AI-generated code produced the animation.*

For the six-position example, put 304, 301 and 304 on separate lines in west.seq. Put 305, 303 and 301 on separate lines in east.seq. Leave out the commas and file headers.

```sh
python cli.py audit --file west.seq --file east.seq --first 301 --last 306 --strict --json
```

The gaps are [302, 302] and [306, 306]. Both endpoints are inclusive. Strict mode returns exit code 1 after printing the report. Input failures use 2, so an ingestion pipeline can distinguish a rejected export from a valid review that found discrepancies.

## Give one task ownership of the bitmap

Subtract 301 from each observation in our example. For 304, the offset is three. Dividing by eight gives byte zero and bit three. The first visit sets that bit and increments the unique count. The next visit sees the bit already set. It adds a row without increasing coverage.

A million expected positions require 125,000 bytes for the bitmap. That figure excludes Python, file buffers, queued integers and the web application. It depends on the width of the expected interval. A sparse global identifier space would make this design wasteful, so the engine refuses windows wider than eight million positions.

Up to four asynchronous readers move blocking file work into threads. Each submits batches of at most 4,096 integers to an asyncio queue with four slots. When the reducer falls behind, readers wait at the queue boundary. A reader can still hold its own batch, so four queue slots do not bound total process memory.

One task updates the bitmap. It never yields between checking and setting a bit. That makes duplicate accounting independent of the order in which files finish. The trade-off is a serial reduction step. Threads can overlap file waits, but CPU-heavy parsing can still compete for interpreter time. The implementation makes no claim that four readers always beat one.

A task group ties the readers and reducer together. A malformed row cancels the review. No partial coverage figure is presented as final. Once all readers finish, a scan skips complete bytes where possible and records the first 16 missing ranges. Exact missing counts come from the window width and unique count, so truncating the display never truncates the totals.

## Measure the file path

Run `python benchmark.py`. The script writes four local shards for a million expected IDs and measures five reconciliations after fixture creation. In one Python 3.12 sandbox run, each pass processed 981,819 rows. The median was 0.815 seconds, about 1.20 million rows per second. The five passes ranged from 0.758 to 0.958 seconds.

The engine counted 900,000 unique IDs, 81,819 repeats and 100,000 missing positions. Those files had just been written and were likely cached. The measurement excludes service startup, export generation and browser rendering. It gives no estimate for a remote filesystem or a production collector.

The tests also use a different method. A seeded generator spreads repeated identifiers across seven files. A Python set supplies an independent count, and a sorted list of absent positions supplies the expected ranges. This catches errors at the end of a partially filled byte that an easy round-number fixture could conceal.

## Run a private review

```sh
docker compose up -d
```

Open http://127.0.0.1:8000 and select **Simulate 1 million IDs**. HTMX refreshes the review every second. Chart.js shows how much of the expected interval is covered. Repeated rows appear separately because including them in the coverage bar would inflate the denominator. The JSON view is available at /api/status.

For a real export, use the read-only mount in the README and set EXPORT_FILE, FIRST and LAST before starting the service. The server accepts a fixed source selected by its operator. A browser cannot submit an arbitrary filename. Run one worker because progress and the active-review lock live in process memory.

The local dashboard has no user accounts. Keep the loopback binding. Its CDN dependencies execute in the browser, so use the CLI when sequence information must remain isolated. Neither interface should consume a file that is still changing.

## Decide what to investigate

Before escalating a gap, check for a producer restart, a partition boundary, an intentional filter or a late shard. Compare the missing positions with the producer’s closed batch record and repeat the review after the delivery deadline. Preserve the original exports separately.

A complete bitmap says that each expected number was observed. It cannot tell whether a message body changed, whether the producer reserved unused numbers or whether an event was never assigned an ID. Those questions require separate evidence. The most useful output here is a short list of positions an operator can take back to the producer.

### Implementation references

- [Python 3.12 task groups and thread offloading](https://docs.python.org/3.12/library/asyncio-task.html)
- [Python 3.12 queue capacity and blocking behavior](https://docs.python.org/3.12/library/asyncio-queue.html)
