import subprocess, sys, json
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parent
r = json.loads(
    subprocess.check_output(
        [sys.executable, "cli.py", "audit", "--simulate", "--json"], cwd=root
    )
)
assert (r["rows"], r["unique"], r["missing"], r["duplicates"]) == (99, 90, 10, 9)
for name in ["editorial.png", "cover_article.png", "cli_demo.gif"]:
    with Image.open(root / name) as img:
        if name == "cli_demo.gif":
            assert img.n_frames >= 10
            for i in range(img.n_frames):
                img.seek(i)
                img.load()
        else:
            assert abs(img.width / img.height - 16 / 9) < 0.002
            if name == "cover_article.png":
                assert img.size == (1600, 900)
            img.verify()
print("Validated synthetic counts and all visual assets.")
