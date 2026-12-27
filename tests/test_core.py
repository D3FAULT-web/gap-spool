import asyncio, json, random
import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner
from app import app
from cli import cli
from core import Window, reconcile, LIMIT


@pytest.mark.parametrize("size", [1, 7, 8, 9, 32, 101, 4097, 20000])
def test_reference(size, tmp_path):
    rng = random.Random(size)
    values = rng.choices(range(31, 31 + size), k=size * 2)
    files = []
    for i in range(7):
        path = tmp_path / str(i)
        path.write_bytes(b"".join(f"{v}\r\n".encode() for v in values[i::7]))
        files.append(path)
    r = asyncio.run(reconcile(files, 31, size + 30))
    seen = set(values)
    assert (r["unique"], r["duplicates"], r["missing"]) == (
        len(seen),
        len(values) - len(seen),
        size - len(seen),
    )
    missing = sorted(set(range(31, 31 + size)) - seen)
    ranges = []
    for x in missing:
        if ranges and ranges[-1][1] == x - 1:
            ranges[-1][1] = x
        else:
            ranges.append([x, x])
    assert r["gaps"] == ranges[:16] and r["truncated"] == (len(ranges) > 16)


@pytest.mark.parametrize(
    "raw", [b"0", b"4", b"01", b"-1", b"1.2", b"\xff", b"\n", b"8" * 300, b"2\r"]
)
def test_reject(tmp_path, raw):
    p = tmp_path / "input"
    p.write_bytes(raw)
    with pytest.raises(ValueError):
        asyncio.run(reconcile([p], 1, 3))


def test_bounds():
    with pytest.raises(ValueError):
        Window(0, LIMIT)
    assert len(Window(1, LIMIT).bits) == 1000000
    assert Window(0, 8).report()["gaps"] == [[0, 8]]


def test_cli(tmp_path):
    runner = CliRunner()
    r = runner.invoke(cli, ["audit", "--simulate", "--json", "--strict"])
    assert r.exit_code == 1 and json.loads(r.stdout)["missing"] == 10
    p = tmp_path / "export"
    p.write_bytes(b"3\n1\n2")
    assert (
        runner.invoke(
            cli, ["audit", "--file", str(p), "--last", "3", "--strict"]
        ).exit_code
        == 0
    )
    assert runner.invoke(cli, ["audit"]).exit_code == 2


def test_ui(monkeypatch, tmp_path):
    p = tmp_path / "export"
    p.write_bytes(b"3\n1\n3")
    for k, v in dict(EXPORT_FILE=str(p), FIRST="1", LAST="4").items():
        monkeypatch.setenv(k, v)
    with TestClient(app) as c:
        assert 'hx-post="/run/file"' in c.get("/").text
        assert c.post("/run/file").status_code == 403
        h = {"HX-Request": "true"}
        assert (
            c.post(
                "/run/file", headers={**h, "sec-fetch-site": "cross-site"}
            ).status_code
            == 403
        )
        assert "Complete" in c.post("/run/file", headers=h).text
        assert c.get("/api/status").json()["gaps"] == [[2, 2], [4, 4]]
        assert 'data-unique="2"' in c.get("/panel").text
        p.write_bytes(b"secret")
        assert "Rejected" in c.post("/run/file", headers=h).text
        assert "gaps" not in c.get("/api/status").json()
        assert "900000" in c.post("/run/simulate", headers=h).text
