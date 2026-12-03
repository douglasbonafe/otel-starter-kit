import itertools


class PaymentDeclinedError(Exception):
    def __init__(self, reason: str):
        super().__init__(f"payment declined: {reason}")
        self.reason = reason


class FakePaymentGateway:
    """
    Deterministic stand-in for a card processor. Like most processors'
    sandbox modes, the outcome is chosen by the test token.
    """

    provider = "fakepay"
    DECLINES = {
        "tok_chargeDeclined": "card_declined",
        "tok_insufficientFunds": "insufficient_funds",
    }
    # Single charges above this amount are refused as a fraud rule.
    MAX_AMOUNT_CENTS = 200_000

    def __init__(self) -> None:
        self._ids = itertools.count(1)

    def authorize(self, token: str, amount_cents: int) -> str:
        if token in self.DECLINES:
            raise PaymentDeclinedError(self.DECLINES[token])
        if amount_cents > self.MAX_AMOUNT_CENTS:
            raise PaymentDeclinedError("amount_over_limit")
        return f"auth_{next(self._ids):06d}"
