"""Client Agnes AI multimodal via l'API OpenAI-compatible.
Base URL officielle : https://apihub.agnes-ai.com/v1"""
import base64, httpx
from key_pool import pool

BASE_URL = "https://apihub.agnes-ai.com/v1"
CHAT_MODEL = "agnes-2.5-flash"       # 512K ctx, tool calling
VISION_MODEL = "agnes-2.5-flash"     # vision incluse
IMAGE_MODEL = "agnes-image-2.1-flash"

async def chat(messages: list[dict], model: str = CHAT_MODEL,
               stream: bool = False):
    """txt2txt et img2txt : messages au format OpenAI.
    Image en entree : {"type":"image_url","image_url":{"url":"data:image/png;base64,..."}}"""
    s = await pool.acquire(model)
    payload = {"model": model, "messages": messages, "stream": stream}
    async with httpx.AsyncClient(timeout=180) as c:
        r = await c.post(f"{BASE_URL}/chat/completions",
                         headers={"Authorization": f"Bearer {s.key}"},
                         json=payload)
        if r.status_code == 429:
            await pool.report_429(s)
            raise RuntimeError("429 sur cette cle, reessaie (rotation auto au prochain appel).")
        r.raise_for_status()
        await pool.report_success(s)
        return r.json()["choices"][0]["message"]["content"]

async def txt2img(prompt: str) -> str:
    """txt2img via le modele image Agnes. Retourne l'URL de l'image."""
    s = await pool.acquire(IMAGE_MODEL)
    async with httpx.AsyncClient(timeout=180) as c:
        r = await c.post(f"{BASE_URL}/images/generations",
                         headers={"Authorization": f"Bearer {s.key}"},
                         json={"model": IMAGE_MODEL, "prompt": prompt, "n": 1})
        if r.status_code == 429:
            await pool.report_429(s)
            raise RuntimeError("429 image, reessaie.")
        r.raise_for_status()
        await pool.report_success(s)
        data = r.json()["data"][0]
        return data.get("url") or ("data:image/png;base64," + data.get("b64_json", ""))

def file_to_data_url(path: str, mime: str = "image/png") -> str:
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()
