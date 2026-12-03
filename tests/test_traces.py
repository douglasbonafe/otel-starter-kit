"""The checkout produces the documented trace shape with the right attributes."""

from opentelemetry.trace import SpanKind, StatusCode

from conftest import order


def test_confirmed_order_trace_shape_and_attributes(shop):
    resp = shop.client.post("/orders", json=order("cus_alice", BB_GRND_01=1, BB_BNS_05=2))
    assert resp.status_code == 201
    # 1 x $189.00 + 2 x $15.99 = $220.98
    assert resp.json()["total_cents"] == 22098

    http = shop.span("POST /orders")
    root = shop.span("checkout.place_order")
    reserve = shop.span("inventory.reserve")
    pay = shop.span("payment.authorize")
    persist = shop.span("order.persist")

    # One trace: HTTP server span -> place_order -> three steps.
    assert http.kind == SpanKind.SERVER
    assert http.attributes["http.route"] == "/orders"
    assert http.attributes["http.status_code"] == 201
    assert {s.context.trace_id for s in (http, root, reserve, pay, persist)} == {http.context.trace_id}
    assert root.parent.span_id == http.context.span_id
    for child in (reserve, pay, persist):
        assert child.parent.span_id == root.context.span_id
    # Steps run in order.
    assert reserve.end_time <= pay.start_time and pay.end_time <= persist.start_time

    assert dict(root.attributes) == {
        "shop.customer.id": "cus_alice",
        "shop.order.line_count": 2,
        "shop.order.item_count": 3,
        "shop.order.total_cents": 22098,
        "shop.order.id": resp.json()["order_id"],
        "shop.order.outcome": "confirmed",
    }
    assert root.status.status_code == StatusCode.UNSET
    assert tuple(reserve.attributes["shop.product.skus"]) == ("BB-BNS-05", "BB-GRND-01")
    assert pay.attributes["shop.payment.amount_cents"] == 22098
    assert pay.attributes["shop.payment.outcome"] == "authorized"
    assert persist.attributes["shop.order.id"] == resp.json()["order_id"]


def test_out_of_stock_marks_trace_as_error_and_skips_payment(shop):
    # The brew scale starts with 2 units.
    resp = shop.client.post("/orders", json=order("cus_carol", BB_SCL_06=3))
    assert resp.status_code == 409

    root = shop.span("checkout.place_order")
    reserve = shop.span("inventory.reserve")
    assert root.status.status_code == StatusCode.ERROR
    assert root.attributes["shop.order.outcome"] == "out_of_stock"
    assert "shop.order.id" not in root.attributes
    assert reserve.status.status_code == StatusCode.ERROR
    [event] = reserve.events
    assert event.name == "out_of_stock"
    assert dict(event.attributes) == {"shop.product.sku": "BB-SCL-06", "shop.requested": 3, "shop.available": 2}
    assert [s.name for s in shop.finished() if s.name in ("payment.authorize", "order.persist")] == []
    assert shop.span("POST /orders").attributes["http.status_code"] == 409


def test_declined_card_records_reason_and_returns_stock(shop):
    before = shop.client.get("/products").json()
    resp = shop.client.post("/orders", json=order("cus_dave", "tok_chargeDeclined", BB_DRP_03=2))
    assert resp.status_code == 402
    assert resp.json()["detail"] == "card_declined"

    pay = shop.span("payment.authorize")
    assert pay.status.status_code == StatusCode.ERROR
    assert pay.attributes["shop.payment.outcome"] == "declined"
    assert pay.attributes["shop.payment.decline_reason"] == "card_declined"
    assert [e.name for e in pay.events] == ["inventory.released"]
    assert shop.span("checkout.place_order").attributes["shop.order.outcome"] == "payment_declined"
    # The reservation was compensated: stock is back where it was.
    assert shop.client.get("/products").json() == before


def test_every_span_carries_the_service_resource():
    from conftest import make_harness
    from otel_starter.config import Settings

    h = make_harness(Settings(_env_file=None, app_name="checkout-api", app_version="9.9.9", app_env="staging"))
    try:
        h.client.post("/orders", json=order("cus_x", BB_FLT_04=1))
        for span in h.finished():
            assert span.resource.attributes["service.name"] == "checkout-api"
            assert span.resource.attributes["service.version"] == "9.9.9"
            assert span.resource.attributes["deployment.environment.name"] == "staging"
    finally:
        h.client.close()


def test_health_and_proxy_routes_are_not_traced(shop):
    assert shop.client.get("/health").status_code == 200
    assert shop.finished() == []
