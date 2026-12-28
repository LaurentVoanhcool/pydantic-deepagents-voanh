"""VoanhCode server : sert voanh-ui/index.html et expose l'API."""
import argparse, pathlib, sys
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import key_pool, agnes_client

ROOT = pathlib.Path(__file__).resolve().parent.parent
app = FastAPI(title="VoanhCode")

class ChatIn(BaseModel):
    messages: list[dict]
    model: str = agnes_client.CHAT_MODEL
    stream: bool = False

# ---------- UI ----------
@app.get("/")
def ui():
    return FileResponse(ROOT / "voanh-ui" / "index.html")

# ---------- Gestion des cles ----------
@app.post("/keys")
async def add_key(key: str = Form(...), account: str = Form(""), rpm: int = Form(30)):
    key_pool.pool.add_key(key.strip(), account.strip(), rpm)
    await key_pool.pool.save()
    return {"ok": True, "count": len(key_pool.pool.keys)}

@app.delete("/keys/{key}")
async def del_key(key: str):
    key_pool.pool.remove_key(key)
    await key_pool.pool.save()
    return {"ok": True}

@app.get("/keys/status")
def keys_status():
    return key_pool.pool.status()

# ---------- Chat multimodal ----------
@app.post("/chat")
async def chat(inp: ChatIn):
    try:
        out = await agnes_client.chat(inp.messages, inp.model)
        return {"content": out}
    except RuntimeError as e:
        raise HTTPException(429, str(e))

@app.post("/chat/image")
async def chat_image(prompt: str = Form(...)):
    """txt2img"""
    try:
        url = await agnes_client.txt2img(prompt)
        return {"image_url": url}
    except RuntimeError as e:
        raise HTTPException(429, str(e))

@app.post("/chat/vision")
async def chat_vision(file: UploadFile = File(...), question: str = Form("Decris cette image.")):
    """img2txt : upload une image, reponse texte"""
    import base64
    data = await file.read()
    b64 = "data:" + (file.content_type or "image/png") + ";base64," + base64.b64encode(data).decode()
    msgs = [{"role": "user", "content": [
        {"type": "text", "text": question},
        {"type": "image_url", "image_url": {"url": b64}},
    ]}]
    try:
        return {"content": await agnes_client.chat(msgs, agnes_client.VISION_MODEL)}
    except RuntimeError as e:
        raise HTTPException(429, str(e))

# ---------- Agents paralleles (etape 4) ----------
class TeamIn(BaseModel):
    task: str
    workers: int = 3

@app.post("/team/run")
async def team_run(inp: TeamIn):
    from agents import run_team
    try:
        return await run_team(inp.task, inp.workers)
    except RuntimeError as e:
        raise HTTPException(429, str(e))

if __name__ == "__main__":
    import uvicorn
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    uvicorn.run(app, host=a.host, port=a.port)
