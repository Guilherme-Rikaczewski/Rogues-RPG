from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
    Depends
)
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.room_schema import RoomCode
# from app.realtime.connection.manager import manager
from app.realtime.connection.fifo_manager import manager
from app.services.auth_service import (
    get_current_user_ws_id
)
from app.services.user_service import (
    update_user, get_user, get_user_profiles_by_ids
)
from app.schemas.user_schema import (
    UserUpdate
)
from app.realtime.handlers.validator import validate
from app.db.session import get_db
from datetime import datetime, timezone, timedelta
from typing import Callable
import asyncio
import logging
from app.realtime.constants import MESSAGE_REGISTRY


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/ws",
    tags=["websocket"]
)


@router.websocket("/tabletop/{room_code}")
async def tabletop_socket(
    websocket: WebSocket,
    room_code: RoomCode,
    user_id: int = Depends(get_current_user_ws_id),
    db: AsyncSession = Depends(get_db),
):
    connection_id = None

    try:
        connection_id = await manager.connect(
            room_code=room_code,
            user_id=user_id,
            websocket=websocket
        )

        user = await update_user(
            db,
            user_id,
            user_data=UserUpdate(
                last_room_enter_at=datetime.now(timezone.utc)
            )
        )

        profile_image_url = user.profilepic_image_url if user else None

        manager.set_user_profile(room_code, user_id, str(profile_image_url))

        connected_user_ids = manager.get_connected_user_ids(room_code)

        room_profiles = await get_user_profiles_by_ids(db, connected_user_ids)

        for profile in room_profiles:
            manager.set_user_profile(
                room_code,
                profile['user_id'],
                profile['profilepic_image_url'],
            )

        await manager.send_to_user(
            room_code,
            user_id,
            {
                'event': 'room.players',
                'players': room_profiles,
            }
        )

        await manager.broadcast(
            room_code,
            {
                'event': 'player.join',
                'user_id': user_id,
                'profilepic_image_url': profile_image_url,
            }
        )

        while True:
            data = await websocket.receive_json()
            data_type = data.get("type")
            message_config = MESSAGE_REGISTRY.get(data_type)

            if not message_config:
                await manager.send_to_user(
                    room_code,
                    user_id,
                    {
                        'event': 'error',
                        'payload': {
                            'message': (
                                "Unknown message type"
                            )
                        }
                    }
                )
                continue

            handler: Callable = message_config.handler

            validated_data = validate(data)

            if not validated_data:
                await manager.send_to_user(
                    room_code,
                    user_id,
                    {
                        'event': 'error',
                        'payload': {
                            'message': "Invalid payload"
                        }
                    }
                )
                continue

            should_send_broadcast = await handler(
                db,
                validated_data,
                room_code,
                user_id,
            )

            if not should_send_broadcast:
                continue

            await manager.broadcast(
                room_code,
                {
                    'event': 'message',
                    'user_id': user_id,
                    'payload': validated_data.model_dump()
                }
            )

    except WebSocketDisconnect:

        logger.info(
            "WebSocket disconnected | id=%s | room=%s | user=%s",
            connection_id,
            room_code,
            user_id,
        )

    except asyncio.CancelledError:
        logger.warning(
            "WebSocket task cancelled | id=%s | room=%s | user=%s",
            connection_id,
            room_code,
            user_id,
        )
        raise

    except Exception:

        logger.exception(
            "WebSocket error | id=%s | room=%s | user=%s",
            connection_id,
            room_code,
            user_id,
        )

        try:
            await websocket.close(
                code=1011,
                reason="Internal server error"
            )
        except Exception:
            logger.exception(
                "Failed to close WebSocket | id=%s",
                connection_id,
            )

    finally:
        #  await somente para fifo manager
        was_active = await manager.disconnect(
            room_code=room_code,
            user_id=user_id,
            active_websocket=websocket
        )

        if connection_id is not None:
            manager.finish_connection(connection_id)

        if was_active:
            user = await get_user(db, user_id)
            if user:
                disconnect_datetime = datetime.now(timezone.utc)
                time_math = disconnect_datetime - user.last_room_enter_at
                time_connected: timedelta = (
                    time_math  # type: ignore
                )
                seconds_connected = int(time_connected.total_seconds())
                new_seconds_played = int(
                    user.seconds_played + seconds_connected
                )
                await update_user(
                    db,
                    user_id,
                    user_data=UserUpdate(
                        seconds_played=new_seconds_played
                    )
                )

            await manager.broadcast(
                room_code,
                {
                    'event': 'player.leave',
                    'user_id': user_id
                }
            )

            pass
