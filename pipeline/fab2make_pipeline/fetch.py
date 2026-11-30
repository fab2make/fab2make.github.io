"""
HTTP fetching with an optional real-browser fallback.

ACM's Digital Library sits behind Cloudflare, which often rejects plain
`requests`. The original notebooks solved this with Playwright and a
persistent browser profile; we do the same, but only as a fallback and only
if Playwright is installed (`pip install playwright && playwright install chromium`).
"""

import asyncio

import requests

from .config import CACHE_DIR, USER_AGENT

BROWSER_PROFILE = CACHE_DIR / "browser-profile"


class FetchError(RuntimeError):
    pass


def http_get(url: str, referer: str | None = None, timeout: int = 60) -> requests.Response:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}
    if referer:
        headers["Referer"] = referer
    return requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)


def playwright_available() -> bool:
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False
    return True


async def _browser_session(page_url: str, resource_urls: list[str], headless: bool):
    from playwright.async_api import async_playwright

    BROWSER_PROFILE.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            str(BROWSER_PROFILE), headless=headless, user_agent=USER_AGENT, accept_downloads=False
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(page_url, wait_until="domcontentloaded", timeout=120_000)
        if not headless and any(s in page.url for s in ("challenge", "captcha", "checkpoint")):
            print("  ⚠ Human verification shown in the browser window — complete it there; waiting…")
        try:
            await page.wait_for_load_state("networkidle", timeout=60_000)
        except Exception:
            pass
        html = await page.content()
        blobs = {}
        for url in resource_urls:
            data = await page.evaluate(
                """async (u) => {
                    try {
                        const r = await fetch(u, {credentials: 'include'});
                        if (!r.ok) return {error: 'HTTP ' + r.status};
                        return Array.from(new Uint8Array(await r.arrayBuffer()));
                    } catch (e) { return {error: String(e)}; }
                }""",
                url,
            )
            if isinstance(data, list):
                blobs[url] = bytes(data)
        await context.close()
        return html, blobs


def browser_fetch(page_url: str, resource_urls: list[str] = (), headless: bool = False) -> tuple[str, dict]:
    """Open page_url in a real browser; return (page HTML, {url: bytes}) for resource_urls."""
    if not playwright_available():
        raise FetchError(
            "The site blocked a plain HTTP request and Playwright is not installed.\n"
            "  Either: pip install playwright && playwright install chromium\n"
            "  Or:     download the file yourself and pass it with --pdf / --html-file / --figures-dir."
        )
    return asyncio.run(_browser_session(page_url, list(resource_urls), headless))


def looks_like_pdf(data: bytes) -> bool:
    return data[:5] == b"%PDF-"


def download_pdf(doi: str, dest, headless: bool = False):
    """Download the paper PDF (ACM open access) to `dest`."""
    url = f"https://dl.acm.org/doi/pdf/{doi}"
    try:
        r = http_get(url)
        if r.ok and looks_like_pdf(r.content):
            dest.write_bytes(r.content)
            return dest
    except requests.RequestException:
        pass
    print("  · plain download blocked; trying browser…")
    _, blobs = browser_fetch(f"https://dl.acm.org/doi/{doi}", [url], headless=headless)
    data = blobs.get(url, b"")
    if not looks_like_pdf(data):
        raise FetchError(f"Could not download the PDF for {doi}. Pass it with --pdf.")
    dest.write_bytes(data)
    return dest
