from typer.main import get_command

from ipo_radar.cli.bootstrap import _read_only_app


def test_read_only_bootstrap_registers_only_stable_detail_commands():
    commands = get_command(_read_only_app()).commands
    assert set(commands) == {"show", "timeline"}
    options = {option for command in commands.values() for param in command.params for option in param.opts}
    assert "--json" in options
