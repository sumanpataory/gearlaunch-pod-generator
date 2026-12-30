import os
import io
import urllib.parse
import urllib.request
from datetime import datetime
from PIL import Image
import numpy as np
from google import genai

def crop_watermark(img: Image.Image, bottom_px: int = 60) -> Image.Image:
    """নিচের ডান কোণায় থাকা pollinations.ai ওয়াটারমার্কটি কেটে ফেলে"""
    w, h = img.size
    if h > bottom_px * 2:
        return img.crop((0, 0, w, h - bottom_px))
    return img

def smart_bg_remove_and_hard_edge(img: Image.Image, tolerance: int = 45) -> Image.Image:
    """কোণার আসল ব্যাকগ্রাউন্ড রঙ নিজেই ডিটেক্ট করে শুধু বাইরের অংশ রিমুভ করে (ডিজাইনের ভেতরের রঙ অক্ষত রাখে)"""
    img = img.convert("RGBA")
    arr = np.array(img, dtype=np.int16)
    h, w = arr.shape[:2]

    # চার কোণার গড় রঙকে ব্যাকগ্রাউন্ড কালার হিসেবে ধরা
    corners = np.array([arr[5, 5, :3], arr[5, w-6, :3], arr[h-6, 5, :3], arr[h-6, w-6, :3]])
    bg_color = np.median(corners, axis=0)

    # ব্যাকগ্রাউন্ড রঙের সাথে প্রতিটি পিক্সেলের পার্থক্য বের করা
    diff = np.sqrt(np.sum((arr[:, :, :3] - bg_color) ** 2, axis=2))
    is_bg = diff <= tolerance

    out = arr.astype(np.uint8)
    out[:, :, 3] = np.where(is_bg, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")

def fit_to_gearlaunch_canvas(img: Image.Image, canvas_w=3600, canvas_h=4800) -> Image.Image:
    """ট্রান্সপারেন্ট ডিজাইনকে ক্রপ করে 3600x4800 px ক্যানভাসের মাঝখানে বসায়"""
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)

    max_w = int(canvas_w * 0.90)
    max_h = int(canvas_h * 0.90)
    ratio = min(max_w / img.width, max_h / img.height)
    new_w = int(img.width * ratio)
    new_h = int(img.height * ratio)

    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    paste_x = (canvas_w - new_w) // 2
    paste_y = (canvas_h - new_h) // 2
    canvas.paste(resized, (paste_x, paste_y), resized)
    return canvas

def generate_image_free(prompt: str, width: int = 1024, height: int = 1280) -> bytes:
    """Pollinations.ai দিয়ে ফ্রি হাই-রেজোলিউশন ইমেজ জেনারেট"""
    encoded_prompt = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&nologo=true&enhance=true&model=flux"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()

def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY পাওয়া যায়নি! GitHub Secrets চেক করুন।")

    user_idea = os.environ.get("DESIGN_IDEA", "vintage coffee lover cat").strip()
    shirt_tone = os.environ.get("SHIRT_TONE", "dark").strip().lower()

    client = genai.Client(api_key=api_key)

    bg_instruction = (
        "centered on a completely solid pure white (#FFFFFF) background with a thick outer border"
        if shirt_tone == "light"
        else "centered on a completely solid pure black (#000000) background with NO rectangular frame"
    )

    print(f"[1/4] Gemini API দিয়ে প্রো-লেভেল POD প্রম্পট তৈরি হচ্ছে: '{user_idea}'...", flush=True)
    prompt_req = f"""
    Convert the following t-shirt design idea into a single crisp image generation prompt.
    Idea: "{user_idea}"
    Strict Rules:
    - Flat 2D vector t-shirt graphic illustration, bold vintage screenprint emblem/die-cut sticker style.
    - Very thick clean dark outlines, flat solid vibrant colors.
    - NO 3D shading, NO blurry gradients, NO realistic photo textures, NO rectangular box/poster frame.
    - {bg_instruction}.
    - High contrast, 100% original, copyright-free.
    Output ONLY the final prompt text, under 55 words.
    """
    prompt_resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt_req,
    )
    optimized_prompt = prompt_resp.text.strip()
    print(f"অপ্টিমাইজড প্রম্পট: {optimized_prompt}", flush=True)

    print("[2/4] ইমেজ জেনারেট হচ্ছে...", flush=True)
    raw_bytes = generate_image_free(optimized_prompt, width=1024, height=1280)
    raw_img = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")

    print("[3/4] ওয়াটারমার্ক ক্রপ, স্মার্ট ব্যাকগ্রাউন্ড রিমুভ এবং হার্ড-এজ ক্লিনআপ চলছে...", flush=True)
    no_wm_img = crop_watermark(raw_img, bottom_px=65)
    clean_img = smart_bg_remove_and_hard_edge(no_wm_img, tolerance=45)

    print("[4/4] GearLaunch সাইজিং (3600x4800 px, 300 DPI) করা হচ্ছে...", flush=True)
    final_img = fit_to_gearlaunch_canvas(clean_img, 3600, 4800)

    os.makedirs("output", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"output/gearlaunch_design_{timestamp}.png"
    final_img.save(filename, format="PNG", dpi=(300, 300))
    final_img.save("output/latest.png", format="PNG", dpi=(300, 300))
    print(f"সফলভাবে সম্পন্ন হয়েছে! ফাইল সেভ হয়েছে: {filename}", flush=True)

if __name__ == "__main__":
    main()
