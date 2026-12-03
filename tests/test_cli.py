"""The documented one-command demo runs end to end and reports what it emitted."""

from typer.testing import CliRunner

from otel_starter.cli import app
from otel_starter.scenario import MORNING_RUSH


def test_simulate_replays_the_scenario_with_expected_outcomes():
    result = CliRunner().invoke(app, ["simulate"], env={"COLUMNS": "200"})
    assert result.exit_code == 0, result.output
    assert "UNEXPECTED" not in result.output
    assert result.output.count("checkout.place_order") == len(MORNING_RUSH)
    # 3 confirmed orders: 220.98 + 105.50 + 115.97
    assert "count=3 sum=442.45" in result.output
    assert f"Log records: {len(MORNING_RUSH)}" in result.output


def test_scenario_expectations_are_consistent():
    statuses = [step.expected_status for step in MORNING_RUSH]
    assert statuses.count(201) == 3 and 409 in statuses and 402 in statuses and 422 in statuses
