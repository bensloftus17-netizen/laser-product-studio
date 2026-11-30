"""One bounded, source-guided AI illustration for the price poster."""
import base64
import io
import hashlib
import json
import logging
import os
import re
import time
from collections import OrderedDict
from pathlib import Path
from threading import Lock

import requests
from PIL import Image, ImageOps

MARKER = b"STUDIO_AI_WORKBENCH\0"
SIZE = (1200, 603)
MAX_RESPONSE = 5 * 1024 * 1024
_SCENE_CACHE = OrderedDict()
_SCENE_CACHE_LOCK = Lock()
_MAX_CACHED_SCENES = 16
_MAX_CACHED_SCENE_BYTES = 512 * 1024


def is_workbench_hero(scene):
    return isinstance(scene, bytes) and scene.startswith(MARKER)


def _reference(blob):
    with Image.open(io.BytesIO(blob)) as image:
        image.draft("RGB", (800, 800))
        if image.width * image.height > 12_000_000:
            raise ValueError("Workbench reference exceeds the safe decode budget")
        image.thumbnail((1000, 1000))
        stream = io.BytesIO()
        ImageOps.exif_transpose(image).convert("RGB").save(stream, "JPEG", quality=88)
    return _image_part(stream.getvalue())


def _image_part(blob):
    return {"inlineData": {"mimeType": "image/jpeg",
                           "data": base64.b64encode(blob).decode("ascii")}}


def generate_workbench_hero(product, photo, workshop, *, alternate=None, on_failure=None):
    """Return a reviewed illustration, or None for the official-photo fallback."""
    def unavailable(reason):
        logging.getLogger(__name__).warning("AI workbench unavailable for part %s: %s",
                                            product.get("part"), reason)
        if on_failure:
            on_failure(reason)
        return None

    if os.environ.get("STUDIO_AI_WORKBENCH", "").lower() != "true":
        return None
    # Reuse a bundled illustration only for its exact part number.
    part = str(product.get("part", "")).upper()
    if re.fullmatch(r"[A-Z0-9-]{1,32}", part):
        approved = Path(__file__).with_name("assets") / f"workbench_{part}.jpg"
        if approved.is_file():
            return MARKER + approved.read_bytes()

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return unavailable("The image generator has no API key configured.")
    model = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
    reviewer = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if not all(re.fullmatch(r"[\w.-]{3,80}", value) for value in (model, reviewer)):
        return unavailable("The configured image or review model name is invalid.")
    title = str(product.get("title", ""))[:180]
    cache_key = (part, title, model, reviewer, tuple(
        hashlib.sha256(blob).digest() for blob in (photo, alternate or b"", workshop)))
    with _SCENE_CACHE_LOCK:
        cached = _SCENE_CACHE.get(cache_key)
        if cached is not None:
            _SCENE_CACHE.move_to_end(cache_key)
            return cached

    review_started = False
    try:
        source = [_reference(photo)]
        if alternate and alternate != photo:
            source.append(_reference(alternate))
        parts = [{"text": (
            "Create only the wide photographic hero image for a trade advert. "
            "The first image(s) are official views of the exact tool. The last image "
            "is the reference workshop. Use its blue cabinets and steel workbench. "
            "Show a photorealistic elevated three-quarter view of the exact tool "
            "resting on the steel, with visible side faces, realistic reflections and contact shadows. Render the product from this new viewpoint rather than pasting the reference silhouette. For a kit, remove the storage tray from the scene "
            "and lay the supplied pieces separately across the table with natural contact "
            "shadows. Leave assembled tools intact and space their verified loose accessories beside them. Preserve exact count, "
            "shapes, visible thickness, proportions, materials and handle design. "
            "Never add tools, accessories or parts. Keep the complete spread well inside "
            "the central 85% of the frame. No headings, borders, prices or added text. "
            f"Reference product: {title}."
        )}, *source, _reference(workshop)]
        payload = {"contents": [{"parts": parts}], "generationConfig": {
            "responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}}}
        endpoint = ("https://generativelanguage.googleapis.com/v1beta/models/"
                    + model + ":generateContent")
        deadline = time.monotonic() + 50
        data = bytearray()
        with requests.post(endpoint, headers={"x-goog-api-key": key},
                           json=payload, timeout=(5, 45), stream=True) as response:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=65536):
                if len(data) + len(chunk) > MAX_RESPONSE or time.monotonic() > deadline:
                    return unavailable("The image provider exceeded its response size or time limit.")
                data.extend(chunk)
        outputs = json.loads(data)["candidates"][0]["content"]["parts"]
        raw = next(p["inlineData"]["data"] for p in outputs if p.get("inlineData"))
        with Image.open(io.BytesIO(base64.b64decode(raw, validate=True))) as image:
            if image.width * image.height > 4_000_000 or image.width < 800:
                return unavailable("The image provider returned unsupported image dimensions.")
            if not 1.6 <= image.width / image.height <= 2.3:
                return unavailable("The image provider returned an unsuitable aspect ratio.")
            hero = ImageOps.fit(image.convert("RGB"),SIZE,Image.Resampling.LANCZOS)
        stream = io.BytesIO()
        hero.save(stream, "JPEG", quality=90)
        jpeg = stream.getvalue()
        from ai_concepts import _gemini_json
        review_started = True
        check = _gemini_json({"contents":[{"parts":[{"text":(
            "Compare the last image, a proposed marketing illustration, with the "
            "earlier official photos of the same tool. Return JSON with a boolean "
            "matches. Set it true only if every pictured tool is the same design "
            "and the kit has the same tool/component count, proportions, thickness, "
            "handles and heads. A removed storage tray is fine. Reject clipped items, "
            "tools floating above the bench, flat pasted product photos without convincing three-quarter perspective or contact shadows, invented details or any uncertainty."
        )},*source,_image_part(jpeg)]}],"generationConfig":{
            "responseMimeType":"application/json","maxOutputTokens":512}}, key, reviewer)
        if isinstance(check, dict) and check.get("matches") is True:
            scene = MARKER + jpeg
            if len(scene) <= _MAX_CACHED_SCENE_BYTES:
                with _SCENE_CACHE_LOCK:
                    _SCENE_CACHE[cache_key] = scene
                    _SCENE_CACHE.move_to_end(cache_key)
                    if len(_SCENE_CACHE) > _MAX_CACHED_SCENES:
                        _SCENE_CACHE.popitem(last=False)
            return scene
        return unavailable("The visual review could not confirm the illustrated tool matches the official photos.")
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        return unavailable(f"The image provider rejected generation (HTTP {status}).")
    except (requests.RequestException, RuntimeError, ValueError, TypeError,
            OSError, KeyError, StopIteration, IndexError):
        return unavailable("The illustration review could not complete." if review_started
                           else "The image generator could not return a usable illustration.")
