from app.realtime.connection.manager import manager


async def handle_chat_message(
    _db,
    data,
    room_code,
    user_id,
) -> bool:

    if data.only_for_user_id is not None:
        await manager.send_to_user(
            room_code,
            data.only_for_user_id,
            message={
                'event': 'message',
                'user_id': user_id,
                'profilepic_image_url': manager.get_user_profile(
                    room_code,
                    user_id,
                ),
                'payload': data.model_dump()
            }
        )
        return False

    await manager.broadcast(
        room_code,
        {
            'event': 'message',
            'user_id': user_id,
            'profilepic_image_url': manager.get_user_profile(
                room_code,
                user_id,
            ),
            'payload': data.model_dump(),
        }
    )
    return False
