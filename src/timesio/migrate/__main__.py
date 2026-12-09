"""CLI entry: ``python -m timesio.migrate`` (default dry-run)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from timesio.enums import MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError
from timesio.migrate.runner import MigrationRunner


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m timesio.migrate",
        description=(
            "Timeline MySQL → Times.io Postgres migration scaffold. "
            "Default mode is dry-run (map + report, no writes)."
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Map entities without writing (default)",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Write mapped rows into Times.io Postgres (destructive-capable)",
    )
    parser.add_argument(
        "--entities",
        default=None,
        help=(
            "Comma-separated entity keys "
            "(penguins,inventory,assets,igloo_homes,igloo_placements,friendships,"
            "avatars,coins,bans,ignores,friendship_requests)"
        ),
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Source fetch batch size (default from settings)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON summary",
    )
    return parser


def _settings_from_args(args: argparse.Namespace) -> MigrationSettings:
    overrides: dict[str, object] = {}
    if args.apply:
        overrides["mode"] = MigrationMode.APPLY
    elif args.dry_run:
        overrides["mode"] = MigrationMode.DRY_RUN
    if args.entities is not None:
        overrides["entities"] = args.entities
    if args.batch_size is not None:
        overrides["batch_size"] = args.batch_size
    return MigrationSettings(**overrides)  # type: ignore[arg-type]


async def _async_main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    settings = _settings_from_args(args)

    try:
        async with MigrationRunner(settings) as runner:
            report = await runner.run()
    except MigrationError as exc:
        print(f"migration error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        payload = {
            "mode": report.mode,
            "mapped": report.total_mapped,
            "written": report.total_written,
            "entities": [
                {
                    "entity": item.entity,
                    "mapped": item.mapped,
                    "written": item.written,
                    "dry_run": item.dry_run,
                    "samples": [
                        {
                            "source_id": sample.source_id,
                            "preview": sample.preview,
                        }
                        for sample in item.samples
                    ],
                }
                for item in report.entities
            ],
        }
        print(json.dumps(payload, indent=2, default=str))
    else:
        for line in report.summary_lines():
            print(line)
        for entity in report.entities:
            for sample in entity.samples:
                print(f"  sample {sample.entity}#{sample.source_id}: {sample.preview}")
    return 0


def main(argv: list[str] | None = None) -> None:
    raise SystemExit(asyncio.run(_async_main(argv)))


if __name__ == "__main__":
    main()
