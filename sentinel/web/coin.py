# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""The COIN CHECK tab: asks the Guardian about a coin and shows what came back. See sentinel/coincheck.py."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from sentinel import service


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repo: str = Field(max_length=300)


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(max_length=32)


def router() -> APIRouter:
    r = APIRouter(prefix="/api")

    def coins():
        if service.coins is None:
            raise HTTPException(503, "The Sentinel is still starting.")
        return service.coins

    @r.get("/coin")
    def results():
        return coins().view()

    @r.post("/coin")
    def ask(q: Question):
        c = coins()
        try:
            c.ask(q.repo)
        except ValueError as e:
            raise HTTPException(409, str(e))
        return c.view()

    @r.post("/coin/hide")
    def hide(e: Entry):
        c = coins()
        c.hide(e.id)
        return c.view()
    return r
