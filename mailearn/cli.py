"""Admin commands.

    uv run python -m mailearn.cli sync-charts [--region intl]
    uv run python -m mailearn.cli import-file --player-id ID export.json   # migrate an old collector export
    uv run python -m mailearn.cli gen-key                                   # print a TOKEN_ENC_KEY
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import db
from .config import Settings


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("sync-charts")
    sc.add_argument("--region", choices=["intl", "jp", "na"], action="append")
    imp = sub.add_parser("import-file")
    imp.add_argument("--player-id", required=True)
    imp.add_argument("files", nargs="+")
    sub.add_parser("gen-key")
    args = ap.parse_args()

    if args.cmd == "gen-key":
        from cryptography.fernet import Fernet
        print(Fernet.generate_key().decode())
        return

    s = Settings.from_env()
    db.init(s.db_path)
    con = db.connect(s.db_path)
    if args.cmd == "sync-charts":
        from .maishift_client import Maishift
        ms = Maishift(s)
        for region in args.region or list(s.chart_regions):
            print(f"{region}: {ms.sync_charts(con, region)} charts")
    elif args.cmd == "import-file":
        from .ingest import parse_upload, store_plays
        if not con.execute("SELECT 1 FROM players WHERE player_id=?", (args.player_id,)).fetchone():
            raise SystemExit("unknown player id; log in on the site first")
        for f in args.files:
            data = json.loads(Path(f).read_text(encoding="utf-8"))
            print(f, store_plays(con, args.player_id, parse_upload(data)))


if __name__ == "__main__":
    main()
