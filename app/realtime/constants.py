from app.schemas.tabletop_schema import (
    AssetMoveMessage,
    MeasureUpdateMessage,
    TextCreateMessage,
    TextUpdateMessage,
    TextMoveMessage,
    TextDeleteMessage,
    DrawingCreateMessage,
    DrawingMoveMessage,
    DrawingDeleteMessage,
    MaskCreateMessage,
    MaskDeleteMessage,
    MaskOpacityMessage,
    AssetChangeLayerMessage,
    AssetChangeOrderMessage,
    AssetRemoveFromTabletopMessage,
    AssetInsertMessage,
    AssetCreateFromImageMessage,
    AssetTokenSettingsMessage,
    AssetDuplicateMessage,
    DiceRollMessage,
    ChatMessage,
    AssetChangeVisibilityMessage,
    ChangeBackgroundSettingsMessage,
    AssetChangeSizeMessage,
    PageCreateMessage,
    FolderCreateMessage,
    PageRenameMessage,
    FolderRenameMessage,
    PageMoveMessage,
    PageSetActiveMessage,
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
from app.realtime.handlers.measure import (
    handle_measure_update
)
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
    handle_page_create,
    handle_folder_create,
    handle_page_rename,
    handle_folder_rename,
    handle_page_move,
    handle_page_set_active,
)
from app.schemas.realtime_schema import MessageConfig


MESSAGE_REGISTRY: dict[str, MessageConfig] = {
    # Assets
    "asset.move": MessageConfig(
        schema=AssetMoveMessage,
        handler=handle_asset_move,
    ),
    "asset.change_layer": MessageConfig(
        schema=AssetChangeLayerMessage,
        handler=handle_asset_change_layer,
    ),
    "asset.change_order": MessageConfig(
        schema=AssetChangeOrderMessage,
        handler=handle_asset_change_order,
    ),
    "asset.remove_from_tabletop": MessageConfig(
        schema=AssetRemoveFromTabletopMessage,
        handler=handle_asset_remove_from_tabletop,
    ),
    "asset.change_visibility": MessageConfig(
        schema=AssetChangeVisibilityMessage,
        handler=handle_asset_change_visibility,
    ),
    "asset.change_size": MessageConfig(
        schema=AssetChangeSizeMessage,
        handler=handle_asset_change_size,
    ),
    "asset.insert": MessageConfig(
        schema=AssetInsertMessage,
        handler=handle_asset_insert,
    ),
    "asset.create_from_image": MessageConfig(
        schema=AssetCreateFromImageMessage,
        handler=handle_asset_create_from_image,
    ),
    "asset.update_token_settings": MessageConfig(
        schema=AssetTokenSettingsMessage,
        handler=handle_asset_update_token_settings,
    ),
    "asset.duplicate": MessageConfig(
        schema=AssetDuplicateMessage,
        handler=handle_asset_duplicate,
    ),

    # Measure
    "measure.update": MessageConfig(
        schema=MeasureUpdateMessage,
        handler=handle_measure_update,
    ),

    # Text
    "text.create": MessageConfig(
        schema=TextCreateMessage,
        handler=handle_text_create,
    ),
    "text.update": MessageConfig(
        schema=TextUpdateMessage,
        handler=handle_text_update,
    ),
    "text.move": MessageConfig(
        schema=TextMoveMessage,
        handler=handle_text_move,
    ),
    "text.delete": MessageConfig(
        schema=TextDeleteMessage,
        handler=handle_text_delete,
    ),

    # Drawing
    "drawing.create": MessageConfig(
        schema=DrawingCreateMessage,
        handler=handle_drawing_create,
    ),
    "drawing.move": MessageConfig(
        schema=DrawingMoveMessage,
        handler=handle_drawing_move,
    ),
    "drawing.delete": MessageConfig(
        schema=DrawingDeleteMessage,
        handler=handle_drawing_delete,
    ),

    # Mask
    "mask.create": MessageConfig(
        schema=MaskCreateMessage,
        handler=handle_mask_create,
    ),
    "mask.delete": MessageConfig(
        schema=MaskDeleteMessage,
        handler=handle_mask_delete,
    ),
    "mask.opacity": MessageConfig(
        schema=MaskOpacityMessage,
        handler=handle_mask_opacity,
    ),

    # Dice
    "dice.roll": MessageConfig(
        schema=DiceRollMessage,
        handler=handle_dice_roll,
    ),

    # Chat
    "chat.message": MessageConfig(
        schema=ChatMessage,
        handler=handle_chat_message,
    ),

    # Background
    "background.change_settings": MessageConfig(
        schema=ChangeBackgroundSettingsMessage,
        handler=handle_change_background_settings,
    ),

    # Pages and folders
    "page.create": MessageConfig(
        schema=PageCreateMessage,
        handler=handle_page_create,
    ),
    "folder.create": MessageConfig(
        schema=FolderCreateMessage,
        handler=handle_folder_create,
    ),
    "page.rename": MessageConfig(
        schema=PageRenameMessage,
        handler=handle_page_rename,
    ),
    "folder.rename": MessageConfig(
        schema=FolderRenameMessage,
        handler=handle_folder_rename,
    ),
    "page.move": MessageConfig(
        schema=PageMoveMessage,
        handler=handle_page_move,
    ),
    "page.set_active": MessageConfig(
        schema=PageSetActiveMessage,
        handler=handle_page_set_active,
    ),
}
