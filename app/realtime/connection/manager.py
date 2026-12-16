from fastapi import WebSocket
from app.schemas.types import RoomCode
from app.schemas.connection_schema import ConnectionDataWithQueue
import asyncio
import logging
import time
from uuid import uuid4


logger = logging.getLogger(__name__)


#  Manager com Producer-Consumer e controle de backpressure
class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: dict[
            RoomCode,
            dict[
                int,
                ConnectionDataWithQueue
            ]
        ] = {}

        # Auditoria
        self.connection_tasks: dict[str, ConnectionDataWithQueue] = {}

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

    async def _consume_message(
        self,
        connection: ConnectionDataWithQueue
    ):
        if not connection.queue:
            return

        while True:
            message = await connection.queue.get()

            try:
                await connection.websocket.send_json(message)

            except asyncio.CancelledError:
                raise

            except Exception:
                logger.exception(
                    "Error sending message | id=%s | room=%s | user=%s",
                    connection.connection_id,
                    connection.room_code,
                    connection.user_id,
                )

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

                return

            finally:
                connection.queue.task_done()

    async def _stop_consumer(
        self,
        connection: ConnectionDataWithQueue,
    ):
        if connection.consumer_task is None:
            return

        connection.consumer_task.cancel()

        try:
            await connection.consumer_task

        except asyncio.CancelledError:
            pass

    async def connect(
        self,
        room_code: RoomCode,
        user_id: int,
        websocket: WebSocket
    ) -> str:

        await websocket.accept()

        room = self.active_connections.setdefault(
            room_code, {}
        )

        old_connection = room.get(user_id)

        task = asyncio.current_task()
        connection_id = str(uuid4())

        connection = ConnectionDataWithQueue(
            websocket=websocket,
            connection_id=connection_id,
            room_code=room_code,
            user_id=user_id,
            started_at=time.monotonic(),
            task=task,
            queue=asyncio.Queue(maxsize=200),
            consumer_task=None
        )

        connection.consumer_task = asyncio.create_task(
            self._consume_message(connection)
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

            await self._stop_consumer(old_connection)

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

    async def disconnect(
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

        await self._stop_consumer(old_connection)

        return True

    async def send_to_user(
        self,
        room_code: RoomCode,
        user_id: int,
        message: dict
    ):
        room = self.active_connections.get(room_code)

        if not room:
            return

        connection = room.get(user_id)

        if connection:
            try:
                self._put_message_on_queue(
                    connection, message
                )
            except Exception:
                disconnected = await self.disconnect(
                    room_code,
                    user_id,
                    active_websocket=connection.websocket
                )

                if disconnected:
                    try:
                        await connection.websocket.close(
                            code=4001,
                            reason="Another session connected"
                        )

                    except Exception:
                        logger.exception(
                            "Failed to close old WebSocket | id=%s",
                            connection.connection_id,
                        )

    def _put_message_on_queue(
        self,
        connection: ConnectionDataWithQueue,
        message: dict
    ):

        try:
            if not connection.queue:
                logger.exception(
                    """"Tried to put message on a non-existent queue
                    | room=%s | user=%s""",
                    connection.room_code,
                    connection.user_id,
                )
                raise

            connection.queue.put_nowait(message)

        except asyncio.QueueFull:
            logger.warning(
                "Connection queue is full | id=%s | room=%s | user=%s",
                connection.connection_id,
                connection.room_code,
                connection.user_id,
            )
            raise

        except Exception:
            logger.exception(
                "Failed to put message on queue | room=%s | user=%s",
                connection.room_code,
                connection.user_id,
            )

            raise

    async def broadcast(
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
                self._put_message_on_queue(connection, message)
            except Exception:
                disconnected_users[user_id] = connection
                logger.exception(
                    "Failed to send WebSocket message | room=%s | user=%s",
                    room_code,
                    user_id,
                )

        for user_id, connection in disconnected_users.items():

            disconnected = await self.disconnect(
                room_code,
                user_id,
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
