from fastapi import WebSocket
from app.schemas.types import RoomCode
from app.schemas.tabletop_schema import WebSocketMessage
from app.schemas.connection_schema import ConnectionData
import asyncio
import logging
import time
from uuid import uuid4


logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: dict[
            RoomCode,
            dict[
                int,
                ConnectionData
            ]
        ] = {}

        # Auditoria
        self.connection_tasks: dict[str, ConnectionData] = {}

    def set_user_profile(
        self,
        room_code: RoomCode,
        user_id: int,
        profile_image_url: str | None,
    ):
        room = self.active_connections.get(room_code)

        if not room:
            return

        connection = room.get(user_id)

        if connection:
            connection.profile_image_url = profile_image_url

    def get_connected_user_ids(self, room_code: RoomCode) -> list[int]:
        return list(self.active_connections.get(room_code, {}).keys())

    def get_user_profile(
        self,
        room_code: RoomCode,
        user_id: int
    ) -> str | None:
        room = self.active_connections.get(room_code)

        if not room:
            return None

        connection = room.get(user_id)

        if not connection:
            return None

        return connection.profile_image_url

    async def connect(
        self,
        room_code: RoomCode,
        user_id: int,
        websocket: WebSocket
    ) -> str:
        room = self.active_connections.setdefault(
            room_code, {}
        )

        old_connection = room.get(user_id)

        await websocket.accept()

        task = asyncio.current_task()
        connection_id = str(uuid4())

        connection = ConnectionData(
            websocket=websocket,
            connection_id=connection_id,
            room_code=room_code,
            user_id=user_id,
            started_at=time.monotonic(),
            task=task,
        )

        room[user_id] = connection

        self.connection_tasks[connection_id] = connection

        if task:
            task.set_name(
                f"websocket:{room_code}:{user_id}:{connection_id}"
            )

        logger.info(
            "WebSocket connected | id=%s | room=%s | user=%s",
            connection_id,
            room_code,
            user_id,
        )

        if old_connection is not None:
            logger.info(
                "Replacing Socket old_id=%s | new_id=%s | room=%s | user=%s",
                old_connection.connection_id,
                connection_id,
                room_code,
                user_id,
            )

            try:
                await old_connection.websocket.close(
                    code=4001,
                    reason="Another session connected"
                )

            except Exception:
                logger.exception(
                    "Failed to close old WebSocket | id=%s",
                    old_connection.connection_id,
                )

        return connection_id

    def disconnect(
        self,
        room_code: RoomCode,
        user_id: int,
        active_websocket: WebSocket
    ) -> bool:
        room = self.active_connections.get(room_code)

        if not room:
            return False

        old_connection = room.get(user_id)

        if not old_connection:
            return False

        if old_connection.websocket is not active_websocket:
            return False

        room.pop(user_id)

        if not room:
            self.active_connections.pop(room_code, None)

        return True

    async def send_to_user(
        self,
        room_code: RoomCode,
        user_id: int,
        message: WebSocketMessage | dict
    ):
        room = self.active_connections.get(room_code)

        if not room:
            return

        connection = room.get(user_id)

        if connection:
            await connection.websocket.send_json(message)

    #  sequential asynchronous fan-out
    async def _sequential_broadcast(
        self,
        room_code: RoomCode,
        message: dict
    ):
        room = self.active_connections.get(room_code)

        if not room:
            return

        disconnected_users = {}
        for user_id, connection in list(room.items()):
            try:
                await connection.websocket.send_json(message)
            except Exception:
                disconnected_users[user_id] = connection.websocket
                logger.exception(
                    "Failed to send WebSocket message | room=%s | user=%s",
                    room_code,
                    user_id,
                )

        for user_id, websocket in disconnected_users.items():
            disconnected = self.disconnect(
                room_code,
                user_id,
                active_websocket=websocket
            )

            if disconnected:
                try:
                    await connection.websocket.close(
                        code=1011,
                        reason="Message delivery failed"
                    )
                except Exception:
                    logger.exception(
                        "Failed to close WebSocket | id=%s",
                        connection.connection_id,
                    )

    #  Concurrent Asynchronous Fan-out
    async def _send_to_connection(
        self,
        connection: ConnectionData,
        message: dict
    ) -> bool:

        try:
            await connection.websocket.send_json(message)
            return True

        except Exception:
            logger.exception(
                "Failed to send WebSocket message | room=%s | user=%s",
                connection.room_code,
                connection.user_id,
            )

            return False

    #  Concurrent Asynchronous Fan-out
    async def broadcast(
        self,
        room_code: RoomCode,
        message: dict
    ):
        room = self.active_connections.get(room_code)

        if not room:
            return

        connections = list(room.values())

        result = await asyncio.gather(
            *[
                self._send_to_connection(connection, message)
                for connection in connections
            ]
        )

        for connection, success in zip(connections, result):
            if not success:
                disconnected = self.disconnect(
                    room_code=room_code,
                    user_id=connection.user_id,
                    active_websocket=connection.websocket
                )

                if disconnected:
                    try:
                        await connection.websocket.close(
                            code=1011,
                            reason="Message delivery failed"
                        )
                    except Exception:
                        logger.exception(
                            "Failed to close WebSocket | id=%s",
                            connection.connection_id,
                        )

    def finish_connection(self, connection_id: str) -> None:
        connection = self.connection_tasks.pop(
            connection_id,
            None
        )

        if connection:
            duration = time.monotonic() - connection.started_at

            logger.info(
                """WebSocket endpoint
                finished | id=%s | room=%s | user=%s | duration=%.2fs""",
                connection.connection_id,
                connection.room_code,
                connection.user_id,
                duration,
            )

    def get_connection_report(self) -> list[dict]:
        report = []

        for connection in self.connection_tasks.values():
            room = self.active_connections.get(
                connection.room_code,
                {}
            )

            is_active = (
                room.get(connection.user_id) is connection
            )

            task = connection.task

            report.append({
                "connection_id": connection.connection_id,
                "room_code": connection.room_code,
                "user_id": connection.user_id,
                "is_active": is_active,
                "task_done": task.done() if task else None,
                "age_seconds": round(
                    time.monotonic() - connection.started_at,
                    2
                ),
                "task_name": task.get_name() if task else None,
            })

        return report


manager = ConnectionManager()
