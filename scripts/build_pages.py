#!/usr/bin/env python3
"""Build a static catalog page from the repository's published subscriptions."""
from __future__ import annotations

import argparse
import html
import json
import shutil
from pathlib import Path
from urllib.parse import quote

from scripts.validate_subscriptions import validate_repository


def build_site(root: Path, output: Path) -> None:
    validate_repository(root)
    index = json.loads((root / "index.json").read_text(encoding="utf-8"))
    groups = index["groups"]
    output.mkdir(parents=True, exist_ok=True)

    rows = []
    for name, metadata in sorted(groups.items()):
        filename = metadata["file"]
        rows.append(
            "<tr>"
            f'<th scope="row"><a href="{quote(filename)}">{html.escape(name)}</a></th>'
            f'<td>{metadata["count"]}</td>'
            "</tr>"
        )
        shutil.copyfile(root / filename, output / filename)
    shutil.copyfile(root / "index.json", output / "index.json")
    shutil.copytree(root / "pwa", output / "app", dirs_exist_ok=True)

    generated = html.escape(str(index.get("generated", "unknown")))
    table_rows = "\n".join(rows)
    page = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="color-scheme" content="light">
    <title>Public subscription files</title>
    <style>
      body {{ max-width: 52rem; margin: 2rem auto; padding: 0 1rem; color: #202a26;
             background: #f5f4ed; font: 1rem/1.55 system-ui, sans-serif; }}
      table {{ width: 100%; border-collapse: collapse; background: #fffefa; }}
      th, td {{ padding: .65rem .8rem; border: 1px solid #c8d0c7; text-align: left; }}
      a {{ color: #194d3b; }}
      .note {{ max-width: 44rem; }}
      @media (max-width: 34rem) {{ body {{ margin-top: 1.25rem; }} }}
    </style>
  </head>
  <body>
    <main>
      <h1>Public subscription files</h1>
      <p>These files contain configuration links collected from the sources
         described in the project README. Add a file URL to a compatible client.</p>
      <table>
        <caption>Published groups, last generated {generated}</caption>
        <thead><tr><th scope="col">Group</th><th scope="col">Entries</th></tr></thead>
        <tbody>{table_rows}</tbody>
      </table>
      <p class="note">A reachable or listed configuration is not proof that its
         server works or is safe. Review the project README before importing it.</p>
      <p><a href="app/">Open the installable iPhone app</a></p>
      <p><a href="https://github.com/BlnkEric/recentexportedsubs">Project README and source</a></p>
    </main>
  </body>
</html>
"""
    (output / "index.html").write_text(page, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("site"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    build_site(root, args.output.resolve())
    print(f"Built static subscription catalog at {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
