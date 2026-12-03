"""Business metrics are recorded with the right values and attributes."""

from conftest import order


def test_order_counter_by_outcome_and_order_value_histogram(shop):
    post = shop.client.post
    assert post("/orders", json=order("a", BB_GRND_01=1, BB_BNS_05=2)).status_code == 201  # $220.98
    assert post("/orders", json=order("b", BB_KTL_02=1, BB_DRP_03=1, BB_FLT_04=2)).status_code == 201  # $105.50
    assert post("/orders", json=order("c", BB_SCL_06=3)).status_code == 409
    assert post("/orders", json=order("d", "tok_insufficientFunds", BB_DRP_03=1)).status_code == 402
    assert post("/orders", json=order("e", BB_MUG_99=1)).status_code == 422

    assert shop.counter_by("shop.orders", "shop.order.outcome") == {
        "confirmed": 2,
        "out_of_stock": 1,
        "payment_declined": 1,
        "unknown_product": 1,
    }

    [value] = shop.metric_points("shop.order.value")
    assert value.count == 2  # only confirmed orders are valued
    assert round(value.sum, 2) == round(220.98 + 105.50, 2)
    assert value.min == 105.50 and value.max == 220.98

    assert shop.counter_by("shop.items.sold", "shop.product.sku") == {
        "BB-GRND-01": 1,
        "BB-BNS-05": 2,
        "BB-KTL-02": 1,
        "BB-DRP-03": 1,  # the declined dripper order sold nothing
        "BB-FLT-04": 2,
    }


def test_http_server_duration_metric_is_recorded_per_route(shop):
    shop.client.post("/orders", json=order("a", BB_FLT_04=1))
    shop.client.post("/orders", json=order("b", BB_SCL_06=9))
    points = shop.metric_points("http.server.duration")
    by_status = {
        p.attributes["http.status_code"]: p.count for p in points if p.attributes.get("http.target") == "/orders"
    }
    assert by_status == {201: 1, 409: 1}
