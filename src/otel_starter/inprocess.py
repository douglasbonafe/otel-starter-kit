"""Drive the ASGI app in-process (no server, no network) with a blocking API."""

from __future__ import annotations

import asyncio

import httpx
from fastapi import FastAPI


class InProcessClient:
    def __init__(self, app: FastAPI):
        self.app = app
        self._loop = asyncio.new_event_loop()
        self._client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://shop.local")

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        return self._loop.run_until_complete(self._client.request(method, url, **kwargs))

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def close(self) -> None:
        """Close the clients and flush/shut down the app's telemetry providers."""
        self._loop.run_until_complete(self._client.aclose())
        self._loop.run_until_complete(self.app.state.http.aclose())
        self.app.state.telemetry.shutdown()
        self._loop.close()

    def __enter__(self) -> InProcessClient:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
