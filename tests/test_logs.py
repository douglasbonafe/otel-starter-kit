"""Application logs become OTLP log records correlated with the request trace."""

from opentelemetry._logs import SeverityNumber

from conftest import order


def _records(shop):
    return [entry.log_record for entry in shop.logs.get_finished_logs()]


def test_confirmed_order_log_is_correlated_with_its_trace(shop):
    resp = shop.client.post("/orders", json=order("cus_alice", BB_GRND_01=1))
    order_id = resp.json()["order_id"]

    [record] = _records(shop)
    root = shop.span("checkout.place_order")
    assert record.body == f"order {order_id} confirmed for cus_alice: 1 item(s), $189.00"
    assert record.severity_number == SeverityNumber.INFO
    assert record.trace_id == root.context.trace_id
    assert record.span_id == root.context.span_id


def test_rejected_orders_log_a_warning_with_the_reason(shop):
    shop.client.post("/orders", json=order("cus_carol", BB_SCL_06=5))
    shop.client.post("/orders", json=order("cus_dave", "tok_chargeDeclined", BB_DRP_03=1))

    records = _records(shop)
    assert [(r.severity_number, r.body) for r in records] == [
        (SeverityNumber.WARN, "order rejected (out_of_stock): BB-SCL-06: requested 5, only 2 available"),
        (SeverityNumber.WARN, "order rejected (payment_declined): payment declined: card_declined"),
    ]
    traces = {s.context.trace_id for s in shop.finished() if s.name == "checkout.place_order"}
    assert {r.trace_id for r in records} == traces and len(traces) == 2


def test_log_records_carry_the_service_resource(shop):
    shop.client.post("/orders", json=order("x", BB_FLT_04=1))
    [entry] = shop.logs.get_finished_logs()
    assert entry.resource.attributes["service.name"] == "otel-starter-demo"
