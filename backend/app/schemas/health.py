from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    service: Literal["novel2film"] = "novel2film"
    status: Literal["ok"] = "ok"
    database: Literal["ok"] = "ok"


class DatabaseUnavailable(BaseModel):
    service: Literal["novel2film"] = "novel2film"
    status: Literal["error"] = "error"
    database: Literal["unavailable"] = "unavailable"
