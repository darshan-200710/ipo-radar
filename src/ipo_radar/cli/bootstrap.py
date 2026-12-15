"""Lightweight command bootstrap for read-only detail views.

The broad Typer application remains the source of the complete command tree.
`show` and `timeline` avoid importing unrelated training, alert, and data-build
commands so short-lived read-only CLI/GUI calls do less startup work.
"""
from __future__ import annotations

import sys

import typer


def _read_only_app() -> typer.Typer:
    from ipo_radar.cli.commands import market
    from ipo_radar.cli.ui import Ui

    app = typer.Typer(name="ipo", help="IPO radar: local read-only detail views.", no_args_is_help=True,
                      add_completion=False)

    @app.callback()
    def root(ctx: typer.Context, plain: bool = typer.Option(False, "--plain", help="No colour or boxes.")) -> None:
        ctx.obj = Ui(plain=plain)

    app.command("show")(market.show)
    app.command("timeline")(market.timeline)
    return app


def main() -> None:
    argv = sys.argv[1:]
    if argv == ["__detail_worker"]:
        from ipo_radar.cli.detail_worker import serve
        serve()
        return
    command_index = 1 if argv[:1] == ["--plain"] else 0
    if len(argv) > command_index and argv[command_index] in {"show", "timeline"}:
        _read_only_app()()
        return
    from ipo_radar.cli.app import app
    app()


if __name__ == "__main__":
    main()
