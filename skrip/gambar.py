"""Makes the pictures of the README from real output:  uv run --group live --with playwright python skrip/gambar.py [<name>...]

Each terminal picture runs its command now and shows what came back, unchanged. The text is kept next to it as a .txt file,
except the reply to curl: its hashes look like keys to scanners.
The chart is drawn from rekod/adapter/. Needs a Chromium of playwright; the colours are the ones of brand/logo.svg.
"""
from __future__ import annotations

import html
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "skrip")]
import readme  # noqa: E402
import ulang  # noqa: E402

WITHOUT_TEXT = {"curl"}
IMAGES = ROOT / "docs" / "images"
COMMANDS = {
    "ask-the-judge": "uv run --group live python skrip/tanya.py hotel-availability --pair 269",
    "curl": "curl -s https://gantang.aimanmalib.com/skor/hotel-availability \\\n    -d @docs/examples/hotel-availability.json | python3 -m json.tool",
    "repeat-the-test": "uv run python skrip/ulang.py",
}
STYLE = """
:root { --ink: #12261F; --paper: #F4F1EA; --amber: #E8A23A; --quiet: #A9BBB1; --line: #2C473C }
* { margin: 0; box-sizing: border-box }
body { background: var(--ink); color: var(--paper); width: max-content }
pre { font: 15px/1.6 "DejaVu Sans Mono", monospace; padding: 28px 32px; max-width: 980px; white-space: pre-wrap; overflow-wrap: anywhere }
pre b { color: var(--amber); font-weight: 700 }
pre i { color: var(--quiet); font-style: normal }
svg { display: block; font-family: "DejaVu Sans", sans-serif }
.over { stroke: var(--ink); stroke-width: 5px; paint-order: stroke }
"""
MARKED = re.compile(r"(prefers the WRONG answer)")


def terminal(command: str, output: str) -> str:
    return f"<pre><i>$</i> {html.escape(command)}\n\n{MARKED.sub(r'<b>\1</b>', html.escape(output.rstrip()))}</pre>"


def chart() -> str:
    """One row for each family: the opponent's share of right orders, the adapter's, and the distance between them. The axis starts at 50 %, which is guessing."""
    found, left, top, row, width = ulang.records(), 330, 96, 34, 980
    right, height = width - 110, top + row * len(found) + 50

    def x(share: float) -> float:
        return left + (share - 0.5) / 0.5 * (right - left)

    pairs = found[0][1]["gate"]["pairs"]
    out = [f'<text x="32" y="40" font-size="19" font-weight="700" fill="var(--paper)">{pairs} held-out pairs per family, share in the right order</text>',
           '<circle cx="40" cy="65" r="6" fill="none" stroke="var(--quiet)" stroke-width="2.5"/><text x="54" y="70" font-size="14" fill="var(--quiet)">opponent</text>',
           '<circle cx="146" cy="65" r="6.5" fill="var(--amber)"/><text x="160" y="70" font-size="14" fill="var(--quiet)">adapter</text>']
    for tick in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        out.append(f'<line x1="{x(tick)}" x2="{x(tick)}" y1="{top}" y2="{height - 40}" stroke="var(--line)"/>'
                   f'<text x="{x(tick)}" y="{height - 18}" font-size="13" text-anchor="middle" fill="var(--quiet)">{tick:.0%}{" (a guess)" if tick == 0.5 else ""}</text>')
    for n, (_, r) in enumerate(sorted(found, key=lambda f: readme.opponent_share(f[1]))):
        y, theirs, ours = top + row * n + row / 2, readme.opponent_share(r), r["gate"]["accuracy"]
        name = r["family"].replace("_", " ").capitalize().replace(" eta", " and ETA")
        out.append(f'<text x="32" y="{y + 5}" font-size="15" fill="var(--paper)">{name}</text>'
                   f'<line x1="{x(theirs) + 7}" x2="{x(ours)}" y1="{y}" y2="{y}" stroke="var(--amber)" stroke-width="3"/>'
                   f'<circle cx="{x(theirs)}" cy="{y}" r="6" fill="none" stroke="var(--quiet)" stroke-width="2.5"/>'
                   f'<text x="{x(theirs) - 14}" y="{y + 5}" font-size="13" text-anchor="end" fill="var(--quiet)" class="over">{theirs:.1%}</text>'
                   f'<circle cx="{x(ours)}" cy="{y}" r="6.5" fill="var(--amber)"/>'
                   f'<text x="{right + 16}" y="{y + 5}" font-size="15" font-weight="700" fill="var(--paper)">{ours:.1%}</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">{"".join(out)}</svg>'


def main(names: list[str]) -> int:
    from playwright.sync_api import sync_playwright

    pages = {}
    for name in names or [*COMMANDS, "chart"]:
        if name == "chart":
            pages[name] = chart()
            continue
        done = subprocess.run(["bash", "-o", "pipefail", "-c", COMMANDS[name]], cwd=ROOT, capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f"{COMMANDS[name]}: exit {done.returncode} {done.stderr[-400:]}")
        if name not in WITHOUT_TEXT:
            (IMAGES / f"{name}.txt").write_text(f"$ {COMMANDS[name]}\n\n{done.stdout}")
        pages[name] = terminal(COMMANDS[name], done.stdout)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(device_scale_factor=2, viewport={"width": 1100, "height": 800})
        for name, body in pages.items():
            page.set_content(f"<!doctype html><meta charset=utf-8><style>{STYLE}</style>{body}")
            page.locator("body").screenshot(path=IMAGES / f"{name}.png")
            print(name)
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
