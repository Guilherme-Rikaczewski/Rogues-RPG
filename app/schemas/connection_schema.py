from dataclasses import dataclass
from fastapi import WebSocket
from asyncio import Task, Queue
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


@dataclass(slots=True)
class ConnectionDataWithQueue(ConnectionData):
    consumer_task: Task[None] | None = None
    queue: Queue | None = None
