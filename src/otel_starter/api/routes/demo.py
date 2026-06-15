"""
Demo endpoints that showcase different OpenTelemetry instrumentation patterns.
These are the endpoints you would replace with your actual application logic.
"""
import asyncio
import logging
import random
import time

from fastapi import APIRouter, HTTPException
from opentelemetry import trace
from pydantic import BaseModel

from ...telemetry import get_tracer, get_meter

logger = logging.getLogger(__name__)
router = APIRouter()

tracer = get_tracer("otel_starter.demo")
meter = get_meter("otel_starter.demo")

# Metrics instruments
request_counter = meter.create_counter(
    name="demo.requests.total",
    description="Total number of demo requests",
    unit="1",
)
latency_histogram = meter.create_histogram(
    name="demo.request.duration",
    description="Request latency",
    unit="ms",
)
active_operations = meter.create_up_down_counter(
    name="demo.active_operations",
    description="Number of active operations",
    unit="1",
)


class OrderRequest(BaseModel):
    product_id: str
    quantity: int
    user_id: str


class OrderResponse(BaseModel):
    order_id: str
    status: str
    product_id: str
    quantity: int
    total_ms: float


@router.post("/order", response_model=OrderResponse)
async def create_order(payload: OrderRequest):
    """
    Simulates an e-commerce order flow with nested spans, attributes, and events.
    A canonical example of manual instrumentation.
    """
    start = time.perf_counter()
    request_counter.add(1, {"endpoint": "create_order", "product_id": payload.product_id})
    active_operations.add(1)

    with tracer.start_as_current_span("create_order") as span:
        span.set_attributes({
            "order.product_id": payload.product_id,
            "order.quantity": payload.quantity,
            "order.user_id": payload.user_id,
        })

        try:
            # Step 1: Validate inventory
            with tracer.start_as_current_span("check_inventory") as inv_span:
                await asyncio.sleep(random.uniform(0.01, 0.05))
                if payload.quantity > 100:
                    inv_span.set_attribute("inventory.available", False)
                    raise HTTPException(status_code=400, detail="Quantity exceeds stock")
                inv_span.set_attribute("inventory.available", True)
                inv_span.add_event("inventory_confirmed", {"stock_remaining": 200 - payload.quantity})

            # Step 2: Process payment
            with tracer.start_as_current_span("process_payment") as pay_span:
                await asyncio.sleep(random.uniform(0.05, 0.15))
                pay_span.set_attribute("payment.method", "card")
                pay_span.add_event("payment_authorized")

            # Step 3: Create order record
            with tracer.start_as_current_span("persist_order") as db_span:
                await asyncio.sleep(random.uniform(0.01, 0.03))
                order_id = f"ORD-{random.randint(10000, 99999)}"
                db_span.set_attribute("db.operation", "INSERT")
                db_span.set_attribute("db.table", "orders")
                db_span.set_attribute("order.id", order_id)

            span.set_attribute("order.id", order_id)
            span.set_attribute("order.status", "confirmed")

            duration = (time.perf_counter() - start) * 1000
            latency_histogram.record(duration, {"endpoint": "create_order", "status": "success"})

            logger.info(
                "Order created successfully",
                extra={"order_id": order_id, "product_id": payload.product_id},
            )

            return OrderResponse(
                order_id=order_id,
                status="confirmed",
                product_id=payload.product_id,
                quantity=payload.quantity,
                total_ms=round(duration, 2),
            )

        except HTTPException:
            span.set_attribute("order.status", "failed")
            raise
        finally:
            active_operations.add(-1)


@router.get("/simulate/error")
async def simulate_error():
    """Simulates an error with a recorded exception in the trace."""
    with tracer.start_as_current_span("simulate_error") as span:
        try:
            raise ValueError("Simulated application error for demo purposes")
        except ValueError as exc:
            span.record_exception(exc)
            span.set_status(trace.StatusCode.ERROR, str(exc))
            logger.error("Simulated error occurred", exc_info=True)
            raise HTTPException(status_code=500, detail=str(exc))


@router.get("/simulate/slow")
async def simulate_slow(delay_ms: int = 500):
    """Simulates a slow operation to demonstrate latency tracking."""
    with tracer.start_as_current_span("slow_operation") as span:
        delay = min(delay_ms, 5000) / 1000
        span.set_attribute("operation.delay_ms", delay_ms)
        await asyncio.sleep(delay)
        span.add_event("operation_complete")
        logger.warning("Slow operation completed", extra={"delay_ms": delay_ms})
        return {"status": "completed", "delay_ms": delay_ms}


@router.get("/simulate/load")
async def simulate_load(requests: int = 10):
    """Fires multiple synthetic requests to generate telemetry data."""
    results = []
    for i in range(min(requests, 50)):
        with tracer.start_as_current_span(f"load_op_{i}"):
            await asyncio.sleep(random.uniform(0.005, 0.02))
            request_counter.add(1, {"endpoint": "load_simulation"})
            results.append({"op": i, "status": "ok"})
    return {"count": len(results), "results": results}
