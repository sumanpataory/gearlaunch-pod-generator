import os
import io
import urllib.parse
import urllib.request
from datetime import datetime
from PIL import Image
import numpy as np
from google import genai

def remove_solid_bg_and_hard_edge(img: Image.Image, shirt_tone: str = "dark", tolerance: int = 35) -> Image.Image:
    """কোনো ভারী AI মডেল ছাড়াই মাত্র ১ সেকেন্ডে সলিড ব্যাকগ্রাউন্ড রিমুভ ও হার্ড-এজ ক্লিনআপ"""
    img = img.convert("RGBA")
    arr = np.array(img, dtype=np.int16)

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    if shirt_tone == "dark":
        # পিওর ব্ল্যাক (#000000) ব্যাকগ্রাউন্ড রিমুভ
        is_bg = (r <= tolerance) & (g <= tolerance) & (b <= tolerance)
    else:
        # পিওর হোয়াইট (#FFFFFF) ব্যাকগ্রাউন্ড রিমুভ
        is_bg = (r >= 255 - tolerance) & (g >= 255 - tolerance) & (b >= 255 - tolerance)

    # হার্ড-এজ আলফা চ্যানেল (0 বা 255 — কোনো সেমি-ট্রান্সপারেন্ট পিক্সেল থাকবে না)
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

def generate_image_free(prompt: str, width: int = 1024, height: int = 1365) -> bytes:
    """Pollinations.ai দিয়ে সম্পূর্ণ ফ্রি এবং কোনো API Key ছাড়াই হাই-রেজোলিউশন ইমেজ জেনারেট"""
    encoded_prompt = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&nologo=true&model=flux"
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
        "isolated on a completely flat solid pure black (#000000) background"
        if shirt_tone == "dark"
        else "isolated on a completely flat solid pure white (#FFFFFF) background"
    )

    print(f"[1/4] Gemini API দিয়ে প্রম্পট তৈরি হচ্ছে: '{user_idea}'...", flush=True)
    prompt_req = f"""
    Convert the following t-shirt design idea into a single detailed image generation prompt.
    Idea: "{user_idea}"
    Strict Rules:
    - Vector-style flat illustration or bold vintage screenprint aesthetic.
    - Clean, crisp, hard edges with bold outlines.
    - NO gradients, NO smoke, NO soft glow, NO drop shadows.
    - High contrast colors suitable for a {shirt_tone} t-shirt.
    - Centered composition, {bg_instruction}.
    - 100% original, copyright-free, no logos.
    Output ONLY the final prompt text, under 60 words.
    """
    prompt_resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt_req,
    )
    optimized_prompt = prompt_resp.text.strip()
    print(f"অপ্টিমাইজড প্রম্পট: {optimized_prompt}", flush=True)

    print("[2/4] ফ্রি Flux ইমেজ জেনারেটর দিয়ে ছবি তৈরি হচ্ছে...", flush=True)
    raw_bytes = generate_image_free(optimized_prompt, width=1024, height=1365)
    raw_img = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")

    print("[3/4] ব্যাকগ্রাউন্ড রিমুভ এবং হার্ড-এজ ক্লিনআপ চলছে...", flush=True)
    clean_img = remove_solid_bg_and_hard_edge(raw_img, shirt_tone=shirt_tone, tolerance=35)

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
