from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Cookie,
)
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.schemas.user_schema import (
    UserCreate,
    UserUpdate,
    UserResponse,
    PasswordResetConfirm,
)
import app.services.user_service as us
from app.services.auth_service import get_current_user_id


router = APIRouter(
    prefix="/users",
    tags=["Users"]
)
logger = logging.getLogger(__name__)


@router.post('/password-reset/confirm')
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    access_token: str | None = Cookie(default=None, alias="accessToken"),
    db: AsyncSession = Depends(get_db),
):
    if access_token:
        raise HTTPException(403, detail="Log out before changing your password")

    try:
        success = await us.reset_password(db, payload.token, payload.password)
        if not success:
            raise HTTPException(400, detail="Invalid or expired password reset link")
        return {"message": "Password updated successfully"}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(500, detail="Unable to update password")


@router.post('/password-reset/request', status_code=202)
async def request_password_reset(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        success = await us.request_password_reset(db, user_id)
        if not success:
            raise HTTPException(404, detail="User not found")
        return {"message": "Password reset email sent"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Password reset email request failed")
        raise HTTPException(500, detail="Unable to send password reset email")


@router.post("/", response_model=UserResponse)
async def create(
    user: UserCreate,
    db: AsyncSession = Depends(get_db)
):

    try:
        return await us.create_user(db, user)

    except Exception as error:
        raise HTTPException(
            500,
            detail=f'Internal server error {error}'
        )


@router.patch('/', response_model=UserResponse)
async def update(
    user: UserUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):

    try:
        updated_user = await us.update_user(
            db,
            user_id,
            user
        )

        if not updated_user:
            raise HTTPException(
                404,
                detail='User not found'
            )

        return updated_user

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            500,
            detail='Internal server error'
        )


@router.get('/', response_model=UserResponse)
async def read(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):

    try:
        user = await us.get_user(db, user_id)

        if not user:
            raise HTTPException(
                404,
                detail='User not found'
            )

        return user

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            500,
            detail='Internal server error'
        )


@router.delete('/', status_code=204)
async def delete(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):

    try:
        success = await us.delete_user(
            db,
            user_id
        )

        if not success:
            raise HTTPException(
                404,
                detail='User not found'
            )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            500,
            detail='Internal server error'
        )


@router.patch(
    '/upload/profilepic',
    response_model=UserResponse
)
async def update_profile_image(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):

    try:
        MAX_SIZE = 10 * 1024 * 1024

        file.file.seek(0, 2)
        size = file.file.tell()
        file.file.seek(0)

        if size > MAX_SIZE:
            raise HTTPException(
                400,
                "File exceeds maximum size: 10MB"
            )

        if file.content_type not in [
            "image/png",
            "image/jpeg",
            "image/webp"
        ]:
            raise HTTPException(
                400,
                detail="Invalid file type"
            )

        updated_user = await us.upload_profile_pic_image(
            db,
            user_id,
            file,
        )

        if not updated_user:
            raise HTTPException(
                404,
                detail="User not found"
            )

        return updated_user

    except ValueError as error:

        raise HTTPException(
            400,
            detail=str(error)
        )

    except HTTPException:
        raise

    except Exception as error:

        raise HTTPException(
            500,
            detail=f'Internal server error {error}'
        )
