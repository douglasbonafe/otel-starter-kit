from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ...shop.checkout import CheckoutService, OrderLine, UnknownProductError
from ...shop.inventory import OutOfStockError
from ...shop.payments import PaymentDeclinedError

router = APIRouter()


class LineIn(BaseModel):
    sku: str
    quantity: int = Field(gt=0, le=50)


class OrderIn(BaseModel):
    customer_id: str = Field(min_length=1)
    payment_token: str = Field(min_length=1)
    lines: list[LineIn] = Field(min_length=1)


class OrderOut(BaseModel):
    order_id: str
    total_cents: int
    authorization_id: str


def _checkout(request: Request) -> CheckoutService:
    return request.app.state.checkout


@router.get("/products")
async def list_products(request: Request) -> list[dict]:
    svc = _checkout(request)
    return [
        {
            "sku": p.sku,
            "name": p.name,
            "unit_price_cents": p.unit_price_cents,
            "in_stock": svc.inventory.available(p.sku),
        }
        for p in svc.catalog.values()
    ]


@router.post("/orders", status_code=201, response_model=OrderOut)
async def place_order(payload: OrderIn, request: Request) -> OrderOut:
    svc = _checkout(request)
    lines = [OrderLine(line.sku, line.quantity) for line in payload.lines]
    try:
        order = svc.place_order(payload.customer_id, lines, payload.payment_token)
    except UnknownProductError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OutOfStockError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PaymentDeclinedError as exc:
        raise HTTPException(status_code=402, detail=exc.reason) from exc
    return OrderOut(order_id=order.order_id, total_cents=order.total_cents, authorization_id=order.authorization_id)


@router.get("/orders/{order_id}", response_model=OrderOut)
async def get_order(order_id: str, request: Request) -> OrderOut:
    order = _checkout(request).orders.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    return OrderOut(order_id=order.order_id, total_cents=order.total_cents, authorization_id=order.authorization_id)
