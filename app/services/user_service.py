from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.users import User
from app.schemas.user_schema import UserCreate, UserUpdate
from app.utils.crypt import get_password_hash
from app.utils.user_file_manager import upload_image, delete_image
from app.services.email_service import send_password_reset_email
from app.utils.refresh import create_opaque_token, token_hash
from app.cache.client import connection
from fastapi import UploadFile


async def create_user(
    db: AsyncSession,
    user_data: UserCreate
) -> User:

    user = User(**user_data.model_dump())

    user.password = get_password_hash(user.password)

    db.add(user)

    await db.commit()
    await db.refresh(user)

    return user


async def update_user(
    db: AsyncSession,
    user_id: int,
    user_data: UserUpdate
) -> User | None:

    try:
        result = await db.execute(
            select(User).where(User.id == user_id)
        )

        user = result.scalar_one_or_none()

        if not user:
            return None

        update_data = user_data.model_dump(
            exclude_unset=True,
            exclude_none=True
        )

        if 'password' in update_data:
            await send_password_reset_link(user.id, user.email)
            update_data.pop('password')

        for k, v in update_data.items():

            if isinstance(v, str):
                v = v.strip()

            setattr(user, k, v)

        await db.commit()
        await db.refresh(user)

        return user

    except Exception:
        await db.rollback()
        raise


async def send_password_reset_link(user_id: int, email: str) -> None:
    token = create_opaque_token()
    await connection.setex(
        f"password_reset:{token_hash(token)}",
        60 * 60,
        str(user_id),
    )
    send_password_reset_email(email, token)


async def request_password_reset(db: AsyncSession, user_id: int) -> bool:
    user = await db.get(User, user_id)
    if not user:
        return False
    await send_password_reset_link(user.id, user.email)
    return True


async def reset_password(db: AsyncSession, token: str, password: str) -> bool:
    token_key = f"password_reset:{token_hash(token)}"
    user_id = await connection.getdel(token_key)
    if not user_id:
        return False

    try:
        user = await db.get(User, int(user_id))
        if not user:
            return False

        user.password = get_password_hash(password)
        await db.commit()
        return True
    except Exception:
        await db.rollback()
        raise


async def upload_profile_pic_image(
    db: AsyncSession,
    user_id: int,
    file: UploadFile,
) -> User | None:

    try:
        result = await db.execute(
            select(User).where(User.id == user_id)
        )

        user = result.scalar_one_or_none()

        if not user:
            return None

        image = upload_image(
            file.file,
            user_id,
            img_id=f'profilepic_user_{user_id}',
            max_width=512,
            max_height=512
        )

        MAX_ALLOWED_FOR_USER = 50 * 1024 * 1024

        storage_without_profile_pic = max(
            0,
            user.storage_usage - user.profilepic_image_size
        )

        future_storage_with_new_profile_pic = (
            storage_without_profile_pic + image['size']
        )

        if future_storage_with_new_profile_pic > MAX_ALLOWED_FOR_USER:

            delete_image(image['public_id'])

            raise ValueError(
                'The image exceeds its storage limit.'
            )

        user.profilepic_image_url = image['url']
        user.profilepic_image_size = image['size']
        user.profilepic_image_public_id = image['public_id']

        user.storage_usage = future_storage_with_new_profile_pic

        await db.commit()
        await db.refresh(user)

        return user

    except Exception:
        await db.rollback()
        raise


async def get_user(
    db: AsyncSession,
    user_id: int
) -> User | None:

    try:
        user = await db.get(User, user_id)

        if not user:
            return None

        return user

    except Exception as error:
        raise error


async def get_user_profiles_by_ids(
    db: AsyncSession,
    user_ids: list[int],
) -> list[dict]:
    if not user_ids:
        return []

    result = await db.execute(
        select(User.id, User.profilepic_image_url).where(
            User.id.in_(user_ids)
        )
    )

    return [
        {'user_id': user_id, 'profilepic_image_url': image_url}
        for user_id, image_url in result.all()
    ]


async def delete_user(
    db: AsyncSession,
    user_id: int
) -> bool:

    try:
        result = await db.execute(
            select(User).where(User.id == user_id)
        )

        user = result.scalar_one_or_none()

        if not user:
            return False

        await db.delete(user)
        await db.commit()

        return True

    except Exception:
        await db.rollback()
        raise
