# gap-spool

[![CI](https://github.com/D3FAULT-web/gap-spool/actions/workflows/ci.yml/badge.svg)](https://github.com/D3FAULT-web/gap-spool/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![License](https://img.shields.io/badge/License-MIT-teal)

**Gap Spool** checks whether every expected sequence number appears in a closed audit export. It reconciles shuffled local shards with a single bitmap. It never contacts the source system.

![Gap Spool blueprint](cover_article.png)

## Quickstart

Run from the repository root on Linux or Windows with Docker Desktop in Linux container mode.

```sh
docker compose up -d
docker compose exec -T web python cli.py audit --simulate --json
```

Open [Audit coverage](http://127.0.0.1:8000), select **Simulate 1 million IDs**, and inspect JSON or the first missing ranges. Stop with `docker compose down`. The default CLI simulation uses 100 IDs. Use `--last 1000000` to reproduce the dashboard.

For local use, activate a Python 3.12 virtual environment and run

```sh
python -m pip install -r requirements.txt
python cli.py audit --simulate
python cli.py audit --file west.seq --file east.seq --first 301 --last 900 --strict --json
python cli.py serve
```

Supply your own files for the second audit. Repeat `--file` for each shard. Use immutable, trusted regular files with one unsigned ASCII decimal integer per line, LF or CRLF, no header, blanks or leading zeros. A final newline is optional. Only use a single contiguous counter epoch. Obtain both inclusive endpoints independently from the producer. Separate partitions, filters, rollbacks and resets invalidate the assumption unless normalized first.

| Control | Limit or behavior |
| --- | --- |
| Window | 1 to 8,000,000 positions, IDs from 0 to 9,007,199,254,740,991 |
| Input | Up to 32 shards and 16,000,000 rows combined |
| Result | Exact totals and up to 16 inclusive missing ranges |
| Exit | 0 completed, 1 findings with strict mode, 2 invalid input |
| Dashboard | One worker, one active review, latest state in memory |

## Architecture

```mermaid
flowchart TD
  A[Local exports] --> B[Up to four readers]
  S[Synthetic generator] --> B
  B --> Q[Bounded batch queue]
  Q --> R[Single bitmap writer]
  R --> G[Coverage and gap ranges]
  G --> C[Typer and JSON]
  G --> F[FastAPI state]
  F --> H[HTMX and Chart.js]
```

The bit array costs one byte per eight expected IDs rounded up. Queued batches, threads and the interpreter use additional memory. Every repeated occurrence beyond the first counts once. Empty input files mean the entire declared window is missing. Invalid rows reject the review.

## Dashboard with a real export

Set EXPORT_FILE, FIRST and LAST in the server environment before starting the process. For Compose, place an immutable file at ./audit.seq and add the following under services.web in docker-compose.override.yml.

```yaml
services:
  web:
    volumes:
      - ./audit.seq:/input/audit.seq:ro
    environment:
      EXPORT_FILE: /input/audit.seq
      FIRST: "301"
      LAST: "900"
```

Ensure UID 10001 can read the mount. Run `docker compose up -d` again. Choose **Read configured export**. The UI polls /panel every second. GET /api/status exposes aggregate progress and sequence ranges. No path is accepted over HTTP. The dashboard has no authentication. Keep it on loopback, on a trusted single-user host. CDN scripts run in the browser and could read the page. Use the offline CLI for sensitive exports. A gap is a reconciliation discrepancy, never proof of tampering or completeness of event contents.

## Reproduce

```sh
python -m pytest -q
python render_visuals.py
python verify.py
python benchmark.py
```

The benchmark creates four temporary synthetic shards, times five reconciliations and excludes fixture generation. Results depend on filesystem cache and CPU. CI tests owner-controlled changes on isolated hosted runners. External PR code is skipped pending trusted review. See [walkthrough](article.md) and [visual captions](COVER.md).

![Synthetic CLI replay](cli_demo.gif)
