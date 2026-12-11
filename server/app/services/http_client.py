from __future__ import annotations

import httpx

UA = {"User-Agent": "zhuanglema/1.0"}


def make_client(read: float = 30) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(15.0, read=read),
        follow_redirects=True,
        headers=UA,
    )
