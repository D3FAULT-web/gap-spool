import asyncio
import json
from pathlib import Path
import typer
from rich.progress import Progress
from rich.console import Console
from core import reconcile

cli = typer.Typer(add_completion=False)


@cli.command()
def audit(
    file: list[Path] = typer.Option(None, "--file"),
    simulate: bool = False,
    first: int = 1,
    last: int = 100,
    as_json: bool = typer.Option(False, "--json"),
    strict: bool = False,
):
    """Reconcile one sequence window across local shards."""
    try:
        with Progress(console=Console(stderr=True), disable=as_json) as bar:
            task = bar.add_task("Reading rows", total=None)
            result = asyncio.run(
                reconcile(
                    file or [],
                    first,
                    last,
                    lambda n: bar.update(
                        task, completed=n, description=f"Read {n:,} rows"
                    ),
                    simulate,
                )
            )
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2)
    if as_json:
        typer.echo(json.dumps(result))
    else:
        for k, v in result.items():
            Console().print(f"{k:12} {v}", markup=False)
    if strict and (result["missing"] or result["duplicates"]):
        raise typer.Exit(1)


@cli.command()
def serve():
    """Start the local review dashboard."""
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    cli()
