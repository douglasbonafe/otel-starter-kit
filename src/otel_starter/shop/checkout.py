"""
Checkout flow with manual OpenTelemetry instrumentation.

Trace shape for one order (the HTTP server span from FastAPI is the parent):

    checkout.place_order
    ├── inventory.reserve
    ├── payment.authorize
    └── order.persist

Metrics: shop.orders (counter, by outcome), shop.order.value (histogram,
confirmed orders only), shop.items.sold (counter, by SKU).
Logs: one record per order, correlated with the trace through the active span.
"""

from __future__ import annotations

import itertools
import logging
from dataclasses import dataclass

from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode

from .catalog import CATALOG, INITIAL_STOCK, Product
from .inventory import Inventory, OutOfStockError
from .payments import FakePaymentGateway, PaymentDeclinedError

logger = logging.getLogger("otel_starter.checkout")


class UnknownProductError(Exception):
    def __init__(self, sku: str):
        super().__init__(f"unknown product {sku}")
        self.sku = sku


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_id: str
    lines: tuple[OrderLine, ...]
    total_cents: int
    authorization_id: str


def order_total_cents(lines: list[OrderLine], catalog: dict[str, Product]) -> int:
    return sum(catalog[line.sku].unit_price_cents * line.quantity for line in lines)


class CheckoutService:
    def __init__(
        self,
        tracer: trace.Tracer,
        meter: metrics.Meter,
        inventory: Inventory | None = None,
        payments: FakePaymentGateway | None = None,
        catalog: dict[str, Product] | None = None,
    ):
        self.tracer = tracer
        self.catalog = catalog or CATALOG
        self.inventory = inventory or Inventory(INITIAL_STOCK)
        self.payments = payments or FakePaymentGateway()
        self.orders: dict[str, Order] = {}
        self._order_ids = itertools.count(1)

        self.orders_counter = meter.create_counter(
            "shop.orders", unit="{order}", description="Checkout attempts by outcome"
        )
        self.order_value = meter.create_histogram(
            "shop.order.value", unit="USD", description="Value of confirmed orders"
        )
        self.items_sold = meter.create_counter("shop.items.sold", unit="{item}", description="Units sold per SKU")

    def place_order(self, customer_id: str, lines: list[OrderLine], payment_token: str) -> Order:
        with self.tracer.start_as_current_span(
            "checkout.place_order", record_exception=False, set_status_on_exception=False
        ) as span:
            span.set_attribute("shop.customer.id", customer_id)
            span.set_attribute("shop.order.line_count", len(lines))
            span.set_attribute("shop.order.item_count", sum(line.quantity for line in lines))
            try:
                order = self._place(span, customer_id, lines, payment_token)
            except UnknownProductError as exc:
                self._fail(span, "unknown_product", exc)
                raise
            except OutOfStockError as exc:
                self._fail(span, "out_of_stock", exc)
                raise
            except PaymentDeclinedError as exc:
                self._fail(span, "payment_declined", exc)
                raise

            span.set_attribute("shop.order.id", order.order_id)
            span.set_attribute("shop.order.outcome", "confirmed")
            self.orders_counter.add(1, {"shop.order.outcome": "confirmed"})
            self.order_value.record(order.total_cents / 100)
            for line in lines:
                self.items_sold.add(line.quantity, {"shop.product.sku": line.sku})
            logger.info(
                "order %s confirmed for %s: %d item(s), $%.2f",
                order.order_id,
                customer_id,
                sum(line.quantity for line in lines),
                order.total_cents / 100,
            )
            return order

    def _place(self, span: trace.Span, customer_id: str, lines: list[OrderLine], token: str) -> Order:
        for line in lines:
            if line.sku not in self.catalog:
                raise UnknownProductError(line.sku)
        total = order_total_cents(lines, self.catalog)
        span.set_attribute("shop.order.total_cents", total)
        reservation = [(line.sku, line.quantity) for line in lines]

        with self.tracer.start_as_current_span(
            "inventory.reserve", record_exception=False, set_status_on_exception=False
        ) as inv:
            inv.set_attribute("shop.product.skus", sorted({line.sku for line in lines}))
            try:
                self.inventory.reserve(reservation)
            except OutOfStockError as exc:
                inv.add_event(
                    "out_of_stock",
                    {"shop.product.sku": exc.sku, "shop.requested": exc.requested, "shop.available": exc.available},
                )
                inv.set_status(Status(StatusCode.ERROR, str(exc)))
                raise

        with self.tracer.start_as_current_span(
            "payment.authorize", record_exception=False, set_status_on_exception=False
        ) as pay:
            pay.set_attribute("shop.payment.provider", self.payments.provider)
            pay.set_attribute("shop.payment.amount_cents", total)
            try:
                authorization_id = self.payments.authorize(token, total)
            except PaymentDeclinedError as exc:
                pay.set_attribute("shop.payment.outcome", "declined")
                pay.set_attribute("shop.payment.decline_reason", exc.reason)
                pay.set_status(Status(StatusCode.ERROR, str(exc)))
                # Give the stock back; the event makes the compensation visible in the trace.
                self.inventory.release(reservation)
                pay.add_event("inventory.released", {"shop.order.item_count": sum(q for _, q in reservation)})
                raise
            pay.set_attribute("shop.payment.outcome", "authorized")

        with self.tracer.start_as_current_span("order.persist") as persist:
            order_id = f"ORD-{next(self._order_ids):06d}"
            order = Order(order_id, customer_id, tuple(lines), total, authorization_id)
            self.orders[order_id] = order
            persist.set_attribute("shop.order.id", order_id)
        return order

    def _fail(self, span: trace.Span, outcome: str, exc: Exception) -> None:
        span.set_attribute("shop.order.outcome", outcome)
        span.set_status(Status(StatusCode.ERROR, str(exc)))
        self.orders_counter.add(1, {"shop.order.outcome": outcome})
        logger.warning("order rejected (%s): %s", outcome, exc)
