"""better_tela — a tiny ComfyUI node that files away `tela serve` videos.

The `TelaVideoRender` node returns a plain ``STRING`` holding the path of a
finished MP4.  Turning that into something usable normally means decoding the
video back into an ``IMAGE`` batch (hundreds of MB of RAM, a ffmpeg round trip,
and a re-encode on the way out).  This node does the opposite: it copies the
bytes into ComfyUI's output folder and tells the frontend where they landed, so
the clip is saved and previewable with zero decode and zero re-encode.
"""

from __future__ import annotations

import os
import shutil

try:  # Provided by ComfyUI at runtime.
    import folder_paths  # type: ignore
except Exception:  # pragma: no cover - lets the module be imported standalone
    folder_paths = None  # type: ignore

NODE_ID = "TelaSaveVideo"
DISPLAY_NAME = "Better Tela Save Video"
DEFAULT_PREFIX = "tela/video"
DEFAULT_MODE = "copy"
NODE_CATEGORY = "better_tela"

#: ``copy``    – duplicate the file (safe, costs disk)
#: ``hardlink``– same bytes under a second name on the same volume (free),
#:               falls back to a copy when the volumes differ
#: ``move``    – relocate the file (frees the original), handy for temp renders
MODES = ("copy", "hardlink", "move")

VIDEO_PREVIEW_FORMATS = {
    "mp4": "video/h264-mp4",
    "m4v": "video/h264-mp4",
    "webm": "video/webm",
    "mov": "video/mp4",
    "mkv": "video/mp4",
}


def _output_dir() -> str:
    if folder_paths is not None:
        return folder_paths.get_output_directory()
    return os.environ.get("COMFY_OUTPUT_DIR") or os.path.join(os.getcwd(), "output")


def _clean_path(raw: str) -> str:
    """Accept the string Tela hands back, including the occasional stray quotes.

    Returns ``""`` for an empty/blank input so callers can tell "nothing was
    connected" apart from "a path that does not exist".
    """
    path = (raw or "").strip()
    if len(path) >= 2 and path[0] == path[-1] and path[0] in ("'", '"'):
        path = path[1:-1].strip()
    if not path:
        return ""
    if path.lower().startswith("file://"):
        path = path[7:]
    return os.path.abspath(os.path.expandvars(os.path.expanduser(path)))


def _next_target(prefix: str, ext: str):
    """Resolve ``prefix`` to an unused ``<name>_00001_.<ext>`` under output/."""
    prefix = (prefix or DEFAULT_PREFIX).replace("\\", "/").strip("/") or DEFAULT_PREFIX
    out_dir = _output_dir()

    if folder_paths is not None:
        folder, name, counter, subfolder, _ = folder_paths.get_save_image_path(
            prefix, out_dir, 0, 0
        )
        return folder, f"{name}_{counter:05}_.{ext}", subfolder or ""

    # Standalone fallback (tests / previewing outside ComfyUI).
    subfolder = os.path.dirname(prefix)
    name = os.path.basename(prefix) or "video"
    folder = os.path.join(out_dir, subfolder)
    os.makedirs(folder, exist_ok=True)
    counter = 0
    while os.path.exists(os.path.join(folder, f"{name}_{counter:05}_.{ext}")):
        counter += 1
    return folder, f"{name}_{counter:05}_.{ext}", subfolder


def save_tela_video(video_path: str, filename_prefix: str = DEFAULT_PREFIX,
                    mode: str = DEFAULT_MODE):
    """Copy/link/move ``video_path`` into the output folder.

    Returns ``(absolute_destination, subfolder, filename)``.
    """
    src = _clean_path(video_path)
    if not src:
        raise ValueError(
            "Better Tela Save Video: 'video_path' is empty — connect the TelaVideoRender "
            "node's video_path output."
        )
    if not os.path.isfile(src):
        raise FileNotFoundError(
            f"Better Tela Save Video: no file at '{src}'. If the render used the default "
            f"output_path, check that the tela serve process is still running and "
            f"that the temporary file was not cleaned up."
        )

    mode = (mode or DEFAULT_MODE).lower()
    if mode not in MODES:
        raise ValueError(f"Better Tela Save Video: unknown mode '{mode}', expected one of {MODES}")

    ext = os.path.splitext(src)[1].lower().lstrip(".") or "mp4"
    folder, name, subfolder = _next_target(filename_prefix, ext)
    dest = os.path.join(folder, name)

    if os.path.abspath(dest) == src:  # already exactly where we want it
        return dest, subfolder, name

    os.makedirs(folder, exist_ok=True)

    if mode == "move":
        try:
            shutil.move(src, dest)
        except OSError:
            shutil.copy2(src, dest)
    elif mode == "hardlink":
        try:
            os.link(src, dest)
        except OSError:
            # Different volume, FAT, or a policy that forbids links.
            shutil.copy2(src, dest)
    else:
        shutil.copy2(src, dest)

    return dest, subfolder, name


def _preview_payload(filename: str, subfolder: str, dest: str) -> dict:
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    return {
        "filename": filename,
        "subfolder": subfolder,
        "type": "output",
        "format": VIDEO_PREVIEW_FORMATS.get(ext, "video/mp4"),
    }


# --------------------------------------------------------------------------- #
# New-style node (comfy_api v3) — matches current ComfyUI.
# --------------------------------------------------------------------------- #
def _build_v3_node():
    from comfy_api.latest import io, ui

    class TelaSaveVideo(io.ComfyNode):
        @classmethod
        def define_schema(cls):
            return io.Schema(
                node_id=NODE_ID,
                display_name=DISPLAY_NAME,
                category=NODE_CATEGORY,
                description=(
                    "Saves the MP4 produced by a tela serve render into ComfyUI's "
                    "output folder without decoding it into images or audio."
                ),
                is_output_node=True,
                # The info panel reads `/object_info` directly and ignores the i18n
                # store, so these have to stay in the schema.
                inputs=[
                    io.String.Input(
                        "video_path",
                        force_input=True,
                        tooltip="Connect the video_path STRING output of TelaVideoRender. "
                                "Socket-only on purpose: with no text widget to hide, the slot "
                                "lines up with the output instead of leaving a gap.",
                    ),
                    io.String.Input(
                        "filename_prefix",
                        default=DEFAULT_PREFIX,
                        tooltip="Destination under the output folder; a slash creates a subfolder. "
                                "A running counter is appended, so nothing is ever overwritten.",
                    ),
                    io.Combo.Input(
                        "mode",
                        options=list(MODES),
                        default=DEFAULT_MODE,
                        tooltip="copy = duplicate the file, hardlink = second name on the same "
                                "volume (free, falls back to copy), move = take the file away.",
                    ),
                ],
                outputs=[],
            )

        @classmethod
        def execute(cls, video_path, filename_prefix=DEFAULT_PREFIX, mode=DEFAULT_MODE):
            dest, subfolder, filename = save_tela_video(video_path, filename_prefix, mode)
            return io.NodeOutput(
                ui=ui.PreviewVideo([ui.SavedResult(filename, subfolder, io.FolderType.output)]),
            )

    return TelaSaveVideo


# --------------------------------------------------------------------------- #
# Legacy node (INPUT_TYPES) — fallback for older ComfyUI builds.
# --------------------------------------------------------------------------- #
class TelaSaveVideoLegacy:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video_path": ("STRING", {"forceInput": True}),
                "filename_prefix": ("STRING", {"default": DEFAULT_PREFIX}),
                "mode": (list(MODES), {"default": DEFAULT_MODE}),
            }
        }

    RETURN_TYPES = ()
    RETURN_NAMES = ()
    FUNCTION = "save"
    OUTPUT_NODE = True
    CATEGORY = NODE_CATEGORY

    def save(self, video_path, filename_prefix=DEFAULT_PREFIX, mode=DEFAULT_MODE):
        dest, subfolder, filename = save_tela_video(video_path, filename_prefix, mode)
        return {"ui": {"gifs": [_preview_payload(filename, subfolder, dest)]}}


def _load_node_class():
    try:
        return _build_v3_node()
    except Exception:  # pragma: no cover - older ComfyUI without comfy_api.latest
        return TelaSaveVideoLegacy


NODE_CLASS_MAPPINGS = {NODE_ID: _load_node_class()}
NODE_DISPLAY_NAME_MAPPINGS = {NODE_ID: DISPLAY_NAME}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "save_tela_video",
           "TelaSaveVideoLegacy"]
