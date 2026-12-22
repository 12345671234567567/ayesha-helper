import os
import threading
import uvicorn
from fastapi import FastAPI
from bot import run_bot

app = FastAPI(title="Ayesha Bot Service")


@app.get("/")
def health_check():
    return {"status": "ok", "service": "ayesha-bot-community"}


@app.on_event("startup")
def start_discord_bot():
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token:
        print("[WARN] DISCORD_TOKEN is not set. Bot thread not started.")
        return
    thread = threading.Thread(target=run_bot, args=(token,), daemon=True)
    thread.start()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
