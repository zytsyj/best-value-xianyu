#!/usr/bin/env python3
"""Open Xianyu's official login page and persist only the resulting local session."""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import tempfile
import time
from pathlib import Path

from builtin_xianyu import save_browser_cookies


OFFICIAL_LOGIN_URL = "https://www.goofish.com/login"
REQUIRED_COOKIES = {"_m_h5_tk", "unb", "cookie2"}


def _cookie_names(cookies: list) -> set:
    return {
        str(item.get("name") or "")
        for item in cookies
        if isinstance(item, dict) and item.get("value")
    }


async def _open_context(playwright, profile: str):
    options = {
        "user_data_dir": profile,
        "headless": False,
        "viewport": {"width": 1440, "height": 900},
        "locale": "zh-CN",
        "args": ["--no-first-run", "--no-default-browser-check"],
    }
    errors = []
    for channel in ("chrome", "msedge", None):
        try:
            if channel:
                return await playwright.chromium.launch_persistent_context(channel=channel, **options)
            return await playwright.chromium.launch_persistent_context(**options)
        except Exception as exc:
            errors.append(str(exc))
    raise RuntimeError(
        "未找到可用的 Chrome 或 Edge。请先安装其中一个浏览器；插件不会自动下载浏览器。"
    )


async def login(session_path: Path, timeout: int) -> dict:
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {
            "status": "error",
            "code": "setup_required",
            "logged_in": False,
            "message": "浏览器登录组件尚未安装。",
        }

    profile = tempfile.mkdtemp(prefix="best-value-xianyu-login-")
    cookies = []
    try:
        async with async_playwright() as playwright:
            context = await _open_context(playwright, profile)
            page = context.pages[0] if context.pages else await context.new_page()
            await page.goto(OFFICIAL_LOGIN_URL, wait_until="domcontentloaded", timeout=30000)
            deadline = time.monotonic() + max(30, min(int(timeout), 300))
            while time.monotonic() < deadline:
                cookies = await context.cookies()
                if REQUIRED_COOKIES.issubset(_cookie_names(cookies)):
                    break
                await asyncio.sleep(1)
            cookies = await context.cookies()
            await context.close()
    except Exception as exc:
        return {
            "status": "error",
            "code": "login_required",
            "logged_in": False,
            "message": str(exc)[:300],
        }
    finally:
        shutil.rmtree(profile, ignore_errors=True)

    if not REQUIRED_COOKIES.issubset(_cookie_names(cookies)):
        return {
            "status": "error",
            "code": "login_timeout",
            "logged_in": False,
            "message": "等待扫码登录超时；请重新发起登录。",
        }
    save_browser_cookies(session_path, cookies)
    return {"status": "success", "logged_in": True}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session-path", required=True)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    result = asyncio.run(login(Path(args.session_path), args.timeout))
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("logged_in") else 1


if __name__ == "__main__":
    raise SystemExit(main())
