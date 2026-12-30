"""GearLaunch Print-on-Demand (POD) t-shirt design generator.

Runs on GitHub Actions cloud runners using the official google-genai SDK:
1. Optimizes DESIGN_IDEA into a strict POD-friendly illustration prompt via Gemini.
2. Generates a 3:4 PNG design image via Nano Banana 3 (gemini-nano-banana-3).
3. Removes the background with rembg and applies hard-edge alpha thresholding
   (alpha < 135 -> 0, else 255) for clean DTG printing without semi-transparent halos.
4. Tightly crops, scales proportionally to fit within 90% of a 3600x4800 px RGBA
   canvas, centers the artwork, and saves both a timestamped PNG and output/latest.png
   at 300 DPI in sRGB PNG format.
"""

from __future__ import annotations

import base64
import io
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from google import genai
from PIL import Image
from rembg import remove

# Canvas specification for GearLaunch DTG print-ready PNG
CANVAS_WIDTH = 3600
CANVAS_HEIGHT = 4800
MAX_FILL_RATIO = 0.90
ALPHA_THRESHOLD = 135
DPI = (300, 300)

OUTPUT_DIR = Path("output")
LATEST_PATH = OUTPUT_DIR / "latest.png"

# Current Gemini API models (substituting deprecated gemini-2.5-flash / imagen-3.0-generate-002)
PROMPT_MODEL = "gemini-helium"
IMAGE_MODEL = "gemini-nano-banana-3"


def get_required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def build_pod_prompt(client: genai.Client, design_idea: str, shirt_tone: str) -> str:
    """Use Gemini to turn a rough design idea into a strict POD-friendly image prompt."""
    if shirt_tone == "dark":
        bg_instruction = "completely flat solid pure black (#000000) background"
        contrast_instruction = (
            "bright, vibrant, high-contrast foreground colors that pop sharply on a dark/black t-shirt"
        )
    else:
        bg_instruction = "completely flat solid pure white (#FFFFFF) background"
        contrast_instruction = (
            "rich, bold, high-contrast foreground colors and dark outlines that pop sharply on a light/white t-shirt"
        )

    system_instruction = (
        "You are an expert Print-on-Demand (POD) t-shirt graphic designer and prompt engineer. "
        "Convert the user's t-shirt design idea into ONE concise, vivid image-generation prompt "
        "tailored for DTG screenprint production.\n\n"
        "Strict rules the prompt MUST enforce:\n"
        "- Vector-style flat illustration OR bold vintage screenprint aesthetic.\n"
        "- Crisp, hard, clean edges and bold, well-defined outlines.\n"
        "- Solid flat color fills or limited halftone texture only — NO smooth gradients fading to transparent.\n"
        "- NO smoke, NO fog, NO soft glow, NO lens flare, NO outer blur, NO drop shadows, NO photorealistic noise.\n"
        f"- High contrast optimized for a {shirt_tone} t-shirt: {contrast_instruction}.\n"
        f"- Single cohesive subject, centered and completely isolated on a {bg_instruction} with generous empty margin around all sides.\n"
        "- 100% original artwork, completely copyright-free and trademark-free (no branded logos, copyrighted characters, or celebrity likenesses).\n"
        "- Output ONLY the final image generation prompt text with no preamble, quotes, or markdown formatting."
    )

    user_message = (
        f"Design idea: {design_idea}\n"
        f"Target shirt tone: {shirt_tone}\n"
        f"Required background: {bg_instruction}"
    )

    interaction = client.interactions.create(
        model=PROMPT_MODEL,
        system_instruction=system_instruction,
        input=user_message,
    )

    prompt = (interaction.output_text or "").strip()
    if not prompt:
        raise RuntimeError(f"{PROMPT_MODEL} returned an empty prompt.")

    return prompt


def generate_design_image(client: genai.Client, prompt: str) -> Image.Image:
    """Generate a 3:4 PNG design image using gemini-nano-banana-3."""
    interaction = client.interactions.create(
        model=IMAGE_MODEL,
        input=prompt,
        response_modalities=["image"],
        generation_config={"thinking_level": "medium"},
        response_format={
            "type": "image",
            "aspect_ratio": "3:4",
            "mime_type": "image/png",
            "image_size": "2K",
        },
    )

    output_image = interaction.output_image
    if not output_image or not output_image.data:
        raise RuntimeError(f"{IMAGE_MODEL} did not return image data.")

    raw_data = output_image.data
    image_bytes = base64.b64decode(raw_data) if isinstance(raw_data, str) else bytes(raw_data)
    return Image.open(io.BytesIO(image_bytes)).convert("RGBA")


def remove_background_and_harden_edges(image: Image.Image) -> Image.Image:
    """Remove background with rembg and apply hard-edge alpha thresholding."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    cutout_bytes = remove(buffer.getvalue())
    cutout = Image.open(io.BytesIO(cutout_bytes)).convert("RGBA")

    arr = np.array(cutout, dtype=np.uint8)
    # Remove semi-transparent edge halos for clean DTG printing
    arr[:, :, 3] = np.where(arr[:, :, 3] < ALPHA_THRESHOLD, 0, 255).astype(np.uint8)

    # Zero out RGB channels on fully transparent pixels to keep PNG clean and compact
    transparent_mask = arr[:, :, 3] == 0
    arr[transparent_mask, 0:3] = 0

    return Image.fromarray(arr, mode="RGBA")


def compose_print_ready_canvas(cutout: Image.Image) -> Image.Image:
    """Tightly crop to artwork bbox, scale to fit 90% of 3600x4800, and center."""
    alpha_bbox = cutout.getchannel("A").getbbox()
    if alpha_bbox is None:
        raise RuntimeError(
            "Background removal produced a completely transparent image. "
            "Try a higher-contrast design idea or a different shirt tone."
        )

    cropped = cutout.crop(alpha_bbox)
    src_w, src_h = cropped.size

    max_w = int(CANVAS_WIDTH * MAX_FILL_RATIO)
    max_h = int(CANVAS_HEIGHT * MAX_FILL_RATIO)
    scale = min(max_w / src_w, max_h / src_h)

    new_w = max(1, round(src_w * scale))
    new_h = max(1, round(src_h * scale))
    resized = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Re-apply hard alpha threshold after Lanczos resizing to avoid soft edge halos
    resized_arr = np.array(resized, dtype=np.uint8)
    resized_arr[:, :, 3] = np.where(
        resized_arr[:, :, 3] < ALPHA_THRESHOLD, 0, 255
    ).astype(np.uint8)
    resized_arr[resized_arr[:, :, 3] == 0, 0:3] = 0
    resized = Image.fromarray(resized_arr, mode="RGBA")

    canvas = Image.new("RGBA", (CANVAS_WIDTH, CANVAS_HEIGHT), (0, 0, 0, 0))
    offset_x = (CANVAS_WIDTH - new_w) // 2
    offset_y = (CANVAS_HEIGHT - new_h) // 2
    canvas.paste(resized, (offset_x, offset_y), resized)

    return canvas


def main() -> int:
    api_key = get_required_env("GEMINI_API_KEY")
    design_idea = get_required_env("DESIGN_IDEA")
    shirt_tone = os.environ.get("SHIRT_TONE", "dark").strip().lower()
    if shirt_tone not in {"dark", "light"}:
        raise ValueError(f"SHIRT_TONE must be 'dark' or 'light', got: {shirt_tone!r}")

    print(f"[1/4] Initializing Gemini client ({PROMPT_MODEL} + {IMAGE_MODEL})...")
    client = genai.Client(
        api_key=api_key,
        http_options={"api_version": "v1beta", "timeout": 300_000},
    )

    print(f"[2/4] Optimizing POD prompt for '{shirt_tone}' shirt...")
    pod_prompt = build_pod_prompt(client, design_idea, shirt_tone)
    print(f"Optimized prompt:\n{pod_prompt}\n")

    print("[3/4] Generating 3:4 PNG design image...")
    raw_image = generate_design_image(client, pod_prompt)
    print(f"Generated raw image size: {raw_image.size[0]}x{raw_image.size[1]} px")

    print("[4/4] Removing background, hardening edges, and composing 3600x4800 @ 300 DPI PNG...")
    cutout = remove_background_and_harden_edges(raw_image)
    final_canvas = compose_print_ready_canvas(cutout)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    timestamped_path = OUTPUT_DIR / f"pod_{shirt_tone}_{timestamp}.png"

    save_kwargs = {"format": "PNG", "dpi": DPI, "optimize": True}
    final_canvas.save(timestamped_path, **save_kwargs)
    final_canvas.save(LATEST_PATH, **save_kwargs)

    print(f"Saved print-ready design to: {timestamped_path}")
    print(f"Updated latest preview at:   {LATEST_PATH}")
    print(
        f"Specs: {final_canvas.size[0]}x{final_canvas.size[1]} px, "
        f"mode={final_canvas.mode}, dpi={DPI[0]}x{DPI[1]} (sRGB PNG)"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
