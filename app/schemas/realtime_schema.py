from dataclasses import dataclass
from typing import Callable, Awaitable
from pydantic import BaseModel


@dataclass(frozen=True, slots=True)
class MessageConfig:
    schema: type[BaseModel]
    handler: Callable[..., Awaitable[bool]]
