"""Bridge ClipFoundry transcripts to the bundled Subtle caption engine."""
import json
import os
import shutil
import subprocess
import tempfile
import uuid
from copy import deepcopy

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "subtle")
CLI = os.path.join(ROOT, "scripts", "subtle.py")


def _style_file(style, work, accent=None, y=None):
    """Create the same deep-merged style JSON that Subtle's CLI accepts."""
    name = style if style.endswith('.json') else f"{style}.json"
    path = name if os.path.isabs(name) else os.path.join(ROOT, "styles", name)
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    if accent:
        cfg = _apply_accent(cfg, accent)
    override = {}
    if y is not None:
        override.setdefault("position", {})["y"] = float(y)
    cfg = _deep_merge(cfg, override)
    out = os.path.join(work, "style.custom.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    return out


_ACCENT_PATHS = {
    "glide": ("activeColor",), "keyword": ("emphasis.color", "behind.bigColor"),
    "shine": ("emphasis.color",), "accent": ("color",), "hype": ("activeColor",),
    "highlighter": ("color", "emphasis.color"), "haiku": ("emphasis.color",),
    "karaoke": ("emphasis.color",), "stack": ("activeColor",),
    "bottom": ("activeColor",), "impact": ("activeColor",),
    "editorial": ("emphasis.color",), "cards": ("recipe.emphasis.color",),
    "glass": ("emphasis.color",), "title": ("emphasis.color",),
    "whisper": ("emphasis.color",), "ticket": ("emphasis.color",),
    "quiet": ("recipe.emphasis.color",), "punch": ("recipe.active.color", "recipe.emphasis.color"),
    "newsroom": ("color",), "duo": ("color",), "terminal": ("color", "activeColor", "emphasis.fill"),
    "sticker": ("container.fill", "emphasis.fill"), "block": ("container.fill",),
    "chip": ("emphasis.fill",), "serif": ("emphasis.gradTop", "emphasis.gradBottom"),
    "singalong": ("activeColor",),
}


def _apply_accent(cfg, accent):
    """Apply the editor accent to Subtle's own colour slots, preserving each preset's shape."""
    name = cfg.get("name", "")

    def replace_tokens(value):
        if isinstance(value, dict):
            if value.get("auto") == "accent":
                return accent
            return {k: replace_tokens(v) for k, v in value.items()}
        if isinstance(value, list):
            return [replace_tokens(v) for v in value]
        return value

    cfg = replace_tokens(cfg)
    for path in _ACCENT_PATHS.get(name, ()):
        node = cfg
        parts = path.split(".")
        for part in parts[:-1]:
            node = node.get(part)
            if not isinstance(node, dict):
                break
        if isinstance(node, dict) and parts[-1] in node:
            node[parts[-1]] = accent
    return cfg


def _deep_merge(base, over):
    out = deepcopy(base)
    for key, value in over.items():
        out[key] = _deep_merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def _source_info(video_path):
    """Return the source metadata shape expected by Subtle's word pipeline."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate,duration", "-of", "json", video_path],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
    stream = json.loads(probe.stdout)["streams"][0]
    rate = stream.get("r_frame_rate", "30/1").split("/")
    fps = float(rate[0]) / float(rate[1] or 1)
    return {
        "path": os.path.abspath(video_path),
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": fps,
        "durationMs": int(float(stream.get("duration") or 0) * 1000),
    }


def _words(transcript, clip_start=0.0, clip_end=None):
    words = []
    for segment in (transcript or {}).get("segments", []):
        for item in segment.get("words", []) or []:
            start = float(item.get("start", 0)) - float(clip_start or 0)
            end = float(item.get("end", 0)) - float(clip_start or 0)
            if end <= 0 or (clip_end is not None and start >= float(clip_end) - float(clip_start or 0)):
                continue
            text = str(item.get("word", "")).strip()
            if text and end > start:
                words.append({
                    "text": text,
                    "start": max(0.0, start),
                    "end": max(0.01, end),
                    "startMs": int(round(max(0.0, start) * 1000)),
                    "endMs": int(round(max(0.01, end) * 1000)),
                })
    return words


def render(video_path, transcript, output_path, style="glide", clip_start=0.0,
           clip_end=None, edited_words=None, accent=None, y=None,
           placement="off", behind="auto", scale=None, case=None,
           shadow=None, highlights=None):
    words = edited_words or _words(transcript, clip_start, clip_end)
    if not words:
        return False
    work = tempfile.mkdtemp(prefix="clipfoundry-subtle-")
    try:
        # Subtle copies --words into its work directory.  Keeping the source
        # beside (rather than inside) that directory avoids shutil.SameFileError
        # when the adapter supplies an already-built transcript.
        words_path = os.path.join(tempfile.gettempdir(), f"clipfoundry-subtle-words-{uuid.uuid4().hex}.json")
        with open(words_path, "w", encoding="utf-8") as fh:
            json.dump({"source": _source_info(video_path),
                       "language": (transcript or {}).get("language", "en"),
                       "words": words}, fh, ensure_ascii=False, indent=1)
        style_path = _style_file(style, work, accent=accent, y=y)
        if any(v is not None for v in (scale, case, shadow, highlights)):
            with open(style_path, encoding="utf-8") as fh:
                cfg = json.load(fh)
            if scale is not None:
                cfg["size"] = float(cfg.get("size", 1)) * max(0.5, min(2.0, float(scale) / 100.0))
            if case in ("upper", "lower", "title"):
                cfg["case"] = case
            if shadow is False:
                cfg["shadow"] = None
            if highlights is False:
                cfg["emphasis"] = {"mode": "off"}
            with open(style_path, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh, ensure_ascii=False, indent=1)
        result = subprocess.run(
            ["python", CLI, video_path, "--style", style_path, "--words", words_path,
             "--out", output_path, "--work", work, "--placement", placement,
             "--behind", behind, "--cuts", "auto", "--legibility", "auto", "--palette", "auto",
             "--emphasis", "auto" if highlights is not False else "off"],
            cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=int(os.environ.get("SUBTLE_TIMEOUT", "1800")))
        if result.returncode or not os.path.exists(output_path):
            raise RuntimeError(result.stdout[-5000:])
        return True
    finally:
        try:
            os.remove(words_path)
        except (FileNotFoundError, UnboundLocalError):
            pass
        shutil.rmtree(work, ignore_errors=True)
