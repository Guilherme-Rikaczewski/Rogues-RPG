from app.schemas.tabletop_schema import (
    WebSocketMessage
)
from pydantic import ValidationError
from app.realtime.constants import MESSAGE_REGISTRY


def validate(
    data
) -> WebSocketMessage | None:
    data_type = data.get("type")
    message_config = MESSAGE_REGISTRY.get(data_type)

    if not message_config:
        return None

    schema: WebSocketMessage = message_config.schema

    try:
        validated_data = schema.model_validate(data)
        return validated_data
    except ValidationError:
        return None
