"""Checkout rules, independent of HTTP and telemetry."""

import pytest

from otel_starter.shop.catalog import CATALOG
from otel_starter.shop.checkout import OrderLine, order_total_cents
from otel_starter.shop.inventory import Inventory, OutOfStockError
from otel_starter.shop.payments import FakePaymentGateway, PaymentDeclinedError


def test_order_total_multiplies_unit_price_by_quantity():
    lines = [OrderLine("BB-KTL-02", 2), OrderLine("BB-FLT-04", 3)]
    assert order_total_cents(lines, CATALOG) == 2 * 6450 + 3 * 650


def test_reservation_is_all_or_nothing():
    inv = Inventory({"A": 5, "B": 1})
    with pytest.raises(OutOfStockError) as err:
        inv.reserve([("A", 2), ("B", 2)])
    assert (err.value.sku, err.value.requested, err.value.available) == ("B", 2, 1)
    assert (inv.available("A"), inv.available("B")) == (5, 1)


def test_reservation_sums_repeated_lines_for_the_same_sku():
    inv = Inventory({"A": 3})
    with pytest.raises(OutOfStockError):
        inv.reserve([("A", 2), ("A", 2)])
    inv.reserve([("A", 1), ("A", 2)])
    assert inv.available("A") == 0


def test_exact_stock_can_be_sold_and_released():
    inv = Inventory({"A": 2})
    inv.reserve([("A", 2)])
    assert inv.available("A") == 0
    inv.release([("A", 2)])
    assert inv.available("A") == 2


def test_payment_gateway_outcomes():
    gw = FakePaymentGateway()
    assert gw.authorize("tok_visa", 1000) == "auth_000001"
    assert gw.authorize("tok_visa", FakePaymentGateway.MAX_AMOUNT_CENTS) == "auth_000002"
    with pytest.raises(PaymentDeclinedError, match="insufficient_funds"):
        gw.authorize("tok_insufficientFunds", 1000)
    with pytest.raises(PaymentDeclinedError, match="amount_over_limit"):
        gw.authorize("tok_visa", FakePaymentGateway.MAX_AMOUNT_CENTS + 1)


def test_api_validates_quantities(shop):
    from conftest import order

    assert shop.client.post("/orders", json=order("x", BB_FLT_04=0)).status_code == 422
    assert shop.client.post("/orders", json={"customer_id": "x", "payment_token": "t", "lines": []}).status_code == 422
    assert shop.client.get("/orders/ORD-999999").status_code == 404
    created = shop.client.post("/orders", json=order("x", BB_FLT_04=1)).json()
    assert shop.client.get(f"/orders/{created['order_id']}").json() == created
