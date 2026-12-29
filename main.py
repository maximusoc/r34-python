import asyncio
from os import name
import sys
from pydoll.playwright.async_api import async_playwright
from pathlib import Path

DEBUG_DIR = Path("debug")
    
async def snap(tab, name: str):
    DEBUG_DIR.mkdir(exist_ok=True)
    await tab.take_screenshot(path=str(DEBUG_DIR / f"{name}.png"))

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()
        async with page.tab.expect_cloudflare_turnstile():
            await page.goto('https://rule34.xxx/index.php?page=account&s=login&code=00')
        await snap(page.tab, "login_page")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(130)
