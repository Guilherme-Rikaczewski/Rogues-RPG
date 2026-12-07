from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
    Depends
)
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.room_schema import RoomCode
from app.realtime.connection.manager import manager
from app.services.auth_service import (
    get_current_user_ws_id
)
from app.services.user_service import (
    update_user, get_user, get_user_profiles_by_ids
)
from app.schemas.user_schema import (
    UserUpdate
)
from app.realtime.handlers.asset import (
    handle_asset_change_layer,
    handle_asset_change_order,
    handle_asset_remove_from_tabletop,
    handle_asset_move,
    handle_asset_insert,
    handle_asset_create_from_image,
    handle_asset_change_visibility,
    handle_asset_change_size,
    handle_asset_update_token_settings,
    handle_asset_duplicate
)
from app.realtime.handlers.chat import (
    handle_chat_message
)
from app.realtime.handlers.dice import (
    handle_dice_roll
)
from app.realtime.handlers.measure import handle_measure_update
from app.realtime.handlers.text import (
    handle_text_create,
    handle_text_update,
    handle_text_move,
    handle_text_delete
)
from app.realtime.handlers.drawing import (
    handle_drawing_create,
    handle_drawing_move,
    handle_drawing_delete
)
from app.realtime.handlers.mask import (
    handle_mask_create,
    handle_mask_delete,
    handle_mask_opacity
)
from app.realtime.handlers.background import (
    handle_change_background_settings
)
from app.realtime.handlers.pages import (
    handle_page_create, handle_folder_create, handle_page_rename,
    handle_folder_rename, handle_page_move, handle_page_set_active,
)
from app.realtime.handlers.validator import validate
from app.db.session import get_db
from datetime import datetime, timezone, timedelta
from typing import Callable
import asyncio
import logging


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/ws",
    tags=["websocket"]
)

MESSAGE_HANDLERS = {
    "asset.move": handle_asset_move,
    "asset.change_layer": handle_asset_change_layer,
    "asset.change_order": handle_asset_change_order,
    "asset.remove_from_tabletop": handle_asset_remove_from_tabletop,
    "asset.change_visibility": handle_asset_change_visibility,
    "asset.change_size": handle_asset_change_size,
    "asset.insert": handle_asset_insert,
    "asset.create_from_image": handle_asset_create_from_image,
    "asset.update_token_settings": handle_asset_update_token_settings,
    "asset.duplicate": handle_asset_duplicate,
    "chat.message": handle_chat_message,
    "dice.roll": handle_dice_roll,
    "measure.update": handle_measure_update,
    "text.create": handle_text_create,
    "text.update": handle_text_update,
    "text.move": handle_text_move,
    "text.delete": handle_text_delete,
    "drawing.create": handle_drawing_create,
    "drawing.move": handle_drawing_move,
    "drawing.delete": handle_drawing_delete,
    "mask.create": handle_mask_create,
    "mask.delete": handle_mask_delete,
    "mask.opacity": handle_mask_opacity,
    "background.change_settings": handle_change_background_settings,
    "page.create": handle_page_create,
    "folder.create": handle_folder_create,
    "page.rename": handle_page_rename,
    "folder.rename": handle_folder_rename,
    "page.move": handle_page_move,
    "page.set_active": handle_page_set_active,
}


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
            handler: Callable | None = MESSAGE_HANDLERS.get(
                data_type  # type: ignore
            )

            if not handler:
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
        was_active = manager.disconnect(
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
                time_connected: timedelta = (
                    disconnect_datetime - user.last_room_enter_at  # type: ignore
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
