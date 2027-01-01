# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""The answers to "KRX left your wallet": that was me, or that was not me. See sentinel/walletwatch.py."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from sentinel import service


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(max_length=32)
    do: Literal["mine", "theft", "report", "close"]
    remember: bool = False           # mine: do not warn again when KRX go to these addresses


def router() -> APIRouter:
    r = APIRouter(prefix="/api")

    @r.post("/wallet")
    def answer(a: Answer):
        """theft makes the letter and sends nothing. Only report sends, the page has shown before what goes out."""
        guard = service.guard
        if guard is None:
            raise HTTPException(503, "The Sentinel is still starting.")
        try:
            if a.do == "mine":
                guard.mine(a.id, a.remember)
            elif a.do == "close":
                guard.close(a.id)
            else:
                guard.theft(a.id, a.do == "report")
        except ValueError as e:
            raise HTTPException(409, str(e))
        return guard.view()
    return r
