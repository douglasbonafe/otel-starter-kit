from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    unit_price_cents: int


# Fixture catalog of "Bean & Burr", a fictional coffee-equipment shop.
CATALOG: dict[str, Product] = {
    p.sku: p
    for p in [
        Product("BB-GRND-01", "Conical burr grinder", 18900),
        Product("BB-KTL-02", "Gooseneck pour-over kettle", 6450),
        Product("BB-DRP-03", "Ceramic pour-over dripper", 2800),
        Product("BB-FLT-04", "Paper filters (100 pack)", 650),
        Product("BB-BNS-05", "Single-origin beans 250 g", 1599),
        Product("BB-SCL-06", "Brew scale with timer", 4999),
    ]
}

# Units on hand when the service starts. The scale is nearly sold out so the
# out-of-stock path is easy to reach.
INITIAL_STOCK: dict[str, int] = {
    "BB-GRND-01": 12,
    "BB-KTL-02": 30,
    "BB-DRP-03": 45,
    "BB-FLT-04": 200,
    "BB-BNS-05": 80,
    "BB-SCL-06": 2,
}
