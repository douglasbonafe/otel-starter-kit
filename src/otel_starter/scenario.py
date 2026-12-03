"""
A fixed morning of traffic for the Bean & Burr shop, used by
`otel-starter demo` (against a running API) and `otel-starter simulate`
(in-process, no Docker needed).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScenarioStep:
    description: str
    payload: dict
    expected_status: int


def _order(customer: str, token: str, *lines: tuple[str, int]) -> dict:
    return {
        "customer_id": customer,
        "payment_token": token,
        "lines": [{"sku": sku, "quantity": qty} for sku, qty in lines],
    }


MORNING_RUSH: list[ScenarioStep] = [
    ScenarioStep(
        "grinder + 2 bags of beans", _order("cus_alice", "tok_visa", ("BB-GRND-01", 1), ("BB-BNS-05", 2)), 201
    ),
    ScenarioStep(
        "pour-over starter kit",
        _order("cus_bob", "tok_visa", ("BB-KTL-02", 1), ("BB-DRP-03", 1), ("BB-FLT-04", 2)),
        201,
    ),
    ScenarioStep("3 scales, only 2 in stock", _order("cus_carol", "tok_visa", ("BB-SCL-06", 3)), 409),
    ScenarioStep("dripper, card declined", _order("cus_dave", "tok_chargeDeclined", ("BB-DRP-03", 1)), 402),
    ScenarioStep(
        "last 2 scales + beans", _order("cus_erin", "tok_mastercard", ("BB-SCL-06", 2), ("BB-BNS-05", 1)), 201
    ),
    ScenarioStep("one more scale, sold out", _order("cus_frank", "tok_visa", ("BB-SCL-06", 1)), 409),
    ScenarioStep("discontinued SKU", _order("cus_gina", "tok_visa", ("BB-MUG-99", 1)), 422),
]
