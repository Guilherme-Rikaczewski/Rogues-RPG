from dataclasses import dataclass
from fastapi import WebSocket
from asyncio import Task
from typing import Any
from app.schemas.types import RoomCode


@dataclass
class ConnectionData:
    # Auditoria
    connection_id: str
    room_code: RoomCode
    user_id: int
    started_at: float
    task: Task[Any] | None

    websocket: WebSocket
    profile_image_url: str | None = None
    username: str | None = None
