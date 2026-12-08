"""CLI entry: ``python -m timesio`` or ``timesio``."""

from __future__ import annotations

import argparse
import asyncio
import sys

from timesio import __version__
from timesio.infra.config import Settings


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="timesio", description="Times.io CPPS gateways")
    parser.add_argument("--version", action="version", version=f"timesio {__version__}")
    parser.add_argument(
        "role",
        nargs="?",
        choices=("login", "world", "admin", "info"),
        default="info",
        help="Process role to start (info prints settings)",
    )
    args = parser.parse_args(argv)
    settings = Settings()

    if args.role == "info":
        print(f"timesio {__version__}")
        print(f"client_mode={settings.client_mode}")
        print(f"sync_mode={settings.sync_mode}")
        print(f"login={settings.login_host}:{settings.login_port}")
        print(f"world={settings.world_host}:{settings.world_port}")
        print(f"admin={settings.admin_host}:{settings.admin_port}")
        return

    if args.role == "login":
        from timesio.gateway.login import serve_login

        asyncio.run(serve_login(settings))
        return

    if args.role == "world":
        from timesio.gateway.world import serve_world

        asyncio.run(serve_world(settings))
        return

    if args.role == "admin":
        import uvicorn

        from timesio.admin import create_admin_app

        app = create_admin_app(settings)
        uvicorn.run(app, host=settings.admin_host, port=settings.admin_port)
        return

    raise SystemExit(f"unknown role: {args.role}")


if __name__ == "__main__":
    main(sys.argv[1:])
