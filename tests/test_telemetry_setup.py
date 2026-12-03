"""Sampling and provider wiring."""

import pytest

from conftest import make_harness, order
from otel_starter.config import Settings
from otel_starter.telemetry import build_sampler


def test_sample_rate_zero_drops_traces_but_keeps_metrics_and_logs():
    h = make_harness(Settings(_env_file=None, trace_sample_rate=0.0))
    try:
        assert h.client.post("/orders", json=order("a", BB_FLT_04=1)).status_code == 201
        assert h.finished() == []
        assert h.counter_by("shop.orders", "shop.order.outcome") == {"confirmed": 1}
        [entry] = h.logs.get_finished_logs()
        # Unsampled spans still have a valid trace id for correlation.
        assert entry.log_record.trace_id != 0
    finally:
        h.client.close()


@pytest.mark.parametrize("rate", [-0.1, 1.5])
def test_invalid_sample_rate_is_rejected(rate):
    with pytest.raises(ValueError, match="between 0 and 1"):
        build_sampler(rate)


def test_sampler_follows_the_parent_decision():
    assert build_sampler(0.25).get_description().startswith("ParentBased{root:TraceIdRatioBased{0.25}")


def test_shutdown_detaches_the_log_handler():
    import logging

    before = list(logging.getLogger("otel_starter").handlers)
    h = make_harness()
    assert len(logging.getLogger("otel_starter").handlers) == len(before) + 1
    h.client.close()
    assert logging.getLogger("otel_starter").handlers == before
