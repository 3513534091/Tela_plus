from .tela_save_video import (
    NODE_CLASS_MAPPINGS as _SAVE_CLASSES,
    NODE_DISPLAY_NAME_MAPPINGS as _SAVE_NAMES,
)
from .tela_first_last_video import (
    NODE_CLASS_MAPPINGS as _FL2V_CLASSES,
    NODE_DISPLAY_NAME_MAPPINGS as _FL2V_NAMES,
)

#: better_tela is two nodes: one that files a finished render away, and one that
#: renders from a first/last frame.
NODE_CLASS_MAPPINGS = {**_SAVE_CLASSES, **_FL2V_CLASSES}
NODE_DISPLAY_NAME_MAPPINGS = {**_SAVE_NAMES, **_FL2V_NAMES}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
