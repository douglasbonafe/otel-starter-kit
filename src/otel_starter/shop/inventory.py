from collections.abc import Iterable


class OutOfStockError(Exception):
    def __init__(self, sku: str, requested: int, available: int):
        super().__init__(f"{sku}: requested {requested}, only {available} available")
        self.sku = sku
        self.requested = requested
        self.available = available


class Inventory:
    """In-memory stock levels with all-or-nothing reservations."""

    def __init__(self, stock: dict[str, int]):
        self._stock = dict(stock)

    def available(self, sku: str) -> int:
        return self._stock.get(sku, 0)

    def reserve(self, lines: Iterable[tuple[str, int]]) -> None:
        lines = list(lines)
        wanted: dict[str, int] = {}
        for sku, qty in lines:
            wanted[sku] = wanted.get(sku, 0) + qty
        # Check every line before touching stock, so a failed order leaves
        # inventory unchanged.
        for sku, qty in wanted.items():
            if qty > self.available(sku):
                raise OutOfStockError(sku, qty, self.available(sku))
        for sku, qty in wanted.items():
            self._stock[sku] -= qty

    def release(self, lines: Iterable[tuple[str, int]]) -> None:
        for sku, qty in lines:
            self._stock[sku] = self._stock.get(sku, 0) + qty
