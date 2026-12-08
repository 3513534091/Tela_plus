# tela_plus

A one-node ComfyUI extension that **files away videos produced by `tela serve`** — without decoding them.

`tela`'s ComfyUI node (`TelaVideoRender`) writes an MP4 on the server side and returns a plain
**string** holding its path (`video_path`). That string cannot be previewed, and feeding it into a
loader means decoding the whole clip into an `IMAGE` batch: hundreds of megabytes of RAM, an ffmpeg
round trip, and usually a re-encode on the way out — for a file that is already finished.

This node does the boring thing instead:

> copy the bytes into ComfyUI's `output` folder, then tell the frontend it's there.

Zero decode. Zero re-encode. No `opencv`, no `torch`, no `imageio-ffmpeg`, no requirements at all.

## Node

**`Tela Save Video`** — category `tela`

| Input | Type | Meaning |
|---|---|---|
| `video_path` | STRING, **socket only** | wire it to the `video_path` output of `TelaVideoRender`. There is deliberately no text widget: with nothing to hide when the link is made, the slot stays level with the output. |
| `filename_prefix` | STRING | destination under `ComfyUI/output`; a slash creates a subfolder (`tela/video` → `output/tela/video_00001_.mp4`) |
| `mode` | combo | `copy` · `hardlink` · `move` |

| Output | Type | Meaning |
|---|---|---|
| `saved_path` | STRING | absolute path of the saved file |

A running counter is appended (`_00001_`, `_00002_`, …), so **nothing is ever overwritten**, and the
result shows up as a normal video preview in the ComfyUI UI.

### Modes

- **`copy`** (default) — duplicate the file. Safe, costs disk.
- **`hardlink`** — a second name for the same bytes on the same volume. Free and instant; falls back
  to a copy automatically when the volumes differ (hardlinks cannot cross volumes).
- **`move`** — take the file away. Useful when the render went to `%TEMP%` and you only want the
  archived copy.

## Install

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/3513534091/Tela_plus.git
```

Restart ComfyUI. There is no `pip install` step — the node only uses the standard library.

## Usage

```
TelaVideoRender.video_path ──▶ Tela Save Video ──▶ saved_path
```

Set `filename_prefix` to something like `tela/cosplay` and the clip lands in
`output/tela/cosplay_00001_.mp4` with a preview in the UI.

## Compatibility

- Modern ComfyUI (the `comfy_api.latest` / `io.ComfyNode` generation) gets a **v3 node** with a
  native `ui.PreviewVideo` result.
- Older builds automatically fall back to a **classic `INPUT_TYPES` node** that reports its result
  through the legacy `gifs` UI payload.
- Works next to `tela`'s own node. Because `video_path` is socket-only, a render made from the CLI
  (`tela render -o …`) should go through ComfyUI's own `Load Video` node instead — that one reads from
  the `input` folder, whereas this node is fed by a link.

## License

MIT

## Notes

Written with an AI coding agent (DeepSeek Harness) after
[`tela` #144](https://github.com/sfumato-ai/tela/issues/144) showed that a finished render can be
lost to a single transient poll error. It is deliberately tiny: one file, no dependencies, no
video decoding — the clip is already encoded, so the only honest thing left to do is put it
somewhere permanent and say so.

