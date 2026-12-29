import asyncio
import json
import logging
import os
import sys
import random

from pathlib import Path

from dotenv import load_dotenv
from pydoll.browser.chromium.chrome import Chrome

from drive import GoogleDriveClient

BASE = "https://rule34.xxx"
LOGIN_URL = f"{BASE}/index.php?page=account&s=login&code=00"
UPLOAD_URL = f"{BASE}/index.php?page=post&s=add"
SOURCE = "https://patreon.com/MaximusOC"

POSTS_FILE = Path("posts.json")
STATE_FILE = Path("storageState.json")
TMP_DIR = Path("tmp_downloads")
DEBUG_DIR = Path("debug")

RATING_MAP = {"safe": "s", "questionable": "q", "explicit": "e"}

# Selectors, adjust here if the site markup changes
SEL = {
    "login_user": 'input[name="user"]',
    "login_pass": 'input[name="pass"]',
    "login_submit": 'input[type="submit"]',
    "file": 'input[type="file"][name="upload"]',
    "source": 'input[name="source"]',
    "title": 'input[name="title"]',
    "rating": lambda r: f'input[name="rating"][value="{r}"]',
    "tags": 'textarea[name="tags"]',
    "submit": 'input[type="submit"][name="submit"]',
}

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("uploader")


# ---------- helpers ----------
async def human_pause(lo=0.6, hi=1.8):
    await asyncio.sleep(random.uniform(lo, hi))

async def snap(tab, name: str):
    try:
        DEBUG_DIR.mkdir(exist_ok=True)
        await tab.take_screenshot(path=str(DEBUG_DIR / f"{name}.png"))
    except Exception as e:  # noqa
        log.warning("Screenshot failed: %s", e)


def load_posts() -> list[dict]:
    return json.loads(POSTS_FILE.read_text(encoding="utf-8"))

def pending(posts: list[dict]) -> list[dict]:
    """Only items that were never posted AND never failed. Failed items are never retried."""
    return [p for p in posts if not p.get("posted") and not p.get("failed")]


async def is_logged_in(tab) -> bool:
    try:
        # Attempt pydoll's built-in Cloudflare Turnstile clicker if available
        async with tab.expect_cloudflare_turnstile(time_to_wait_captcha=15):
            await tab.go_to(UPLOAD_URL)
            
        async with tab.expect_cloudflare_turnstile(time_to_wait_captcha=15):
            await tab.go_to(UPLOAD_URL)
        await snap(tab, "checking login")
    except AttributeError:
        print("Error: is_logged_in function")
        await tab.go_to(UPLOAD_URL)
        
    await human_pause(1.5, 3)
    el = await tab.query(SEL["file"], timeout=5, raise_exc=False)
    
    return el is not None

async def load_state(browser, tab) -> bool:
    if not STATE_FILE.exists():
        return False
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if state.get("cookies"):
            await browser.set_cookies(state["cookies"])
        if state.get("localStorage"):
            async with tab.expect_cloudflare_turnstile(time_to_wait_captcha=15):
                await tab.go_to(BASE)
                
            await snap(tab, "loading r34")
            payload = json.dumps(state["localStorage"])
            await tab.execute_script(
                f"Object.entries({payload}).forEach(([k,v]) => localStorage.setItem(k,v));"
            )
        log.info("Session state loaded")
        return True
    except Exception as e:
        log.warning("Could not load state: %s", e)
        return False

async def main():
    posts = load_posts()
    queue = pending(posts)
    
    if not queue:
        log.info("Nothing to post.")
        return

    batch = queue[:1]
    log.info("%d pending, processing %d this run", len(queue), len(batch))

    drive = GoogleDriveClient(os.environ["GDRIVE_FOLDER_ID"])
    TMP_DIR.mkdir(exist_ok=True)
    downloaded_files = []
    attempted = 0

    async with Chrome() as browser:
        tab = await browser.start()
        await load_state(browser, tab)
        print(await is_logged_in(tab))

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(130)
