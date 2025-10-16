from playwright.async_api import async_playwright
import time, os, asyncio
from urllib.parse import urlparse

REALISTIC_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/123.0.0.0 Safari/537.36"
)

HEADLESS = (os.environ.get("SPOTFAKE_HEADLESS", "0") not in {"0", "false", "False"})

async def render_page(url: str) -> dict:
    t0 = time.perf_counter()
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=HEADLESS,
                args=["--disable-blink-features=AutomationControlled"]
            )
            context = await browser.new_context(
                user_agent=REALISTIC_UA,
                viewport={ "width": 1366, "height": 768 },
                locale="en-US",
                timezone_id="Asia/Kolkata",
            )
            await context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
            )
            page = await context.new_page()

            net_rows = []
            def _on_request(req):
                net_rows.append({"url": req.url, "type": req.resource_type, "t": time.perf_counter()})
            async def _on_response(res):
                try:
                    status = res.status
                    url_r = res.url
                    for i in range(len(net_rows)-1, -1, -1):
                        if net_rows[i]["url"] == url_r and "status" not in net_rows[i]:
                            net_rows[i]["status"] = status
                            net_rows[i]["time_ms"] = int((time.perf_counter() - net_rows[i]["t"]) * 1000)
                            break
                except Exception:
                    pass
            page.on("request", _on_request)
            page.on("response", lambda res: asyncio.create_task(_on_response(res)))

            nav_resp = await page.goto(url, wait_until="networkidle", timeout=30000)
            final_url = page.url

            redirect_chain = []
            if nav_resp:
                req = nav_resp.request
                chain = []
                while req:
                    chain.append(req.url)
                    req = req.redirected_from
                redirect_chain = list(reversed(chain))

            try:
                visible_text = await page.inner_text("body", timeout=5000)
            except Exception:
                visible_text = ""

            try:
                html = await page.content()
            except Exception:
                html = ""

            screenshot_path = "/tmp/spotfake_page.png"
            try:
                await page.screenshot(path=screenshot_path, full_page=True)
            except Exception:
                screenshot_path = ""

            try:
                title = await page.title()
            except Exception:
                title = ""

            # Challenge detection
            is_challenge, kind, provider = False, None, None
            tl = (visible_text or "").lower()
            if "security challenge" in tl:
                is_challenge, kind, provider = True, "captcha_wall", "recaptcha"
            else:
                try:
                    iframes = await page.eval_on_selector_all("iframe", "els => els.map(e => e.src)")
                    if any("recaptcha" in (src or "").lower() for src in iframes):
                        is_challenge, kind, provider = True, "captcha_wall", "recaptcha"
                except Exception:
                    pass

            await context.close()
            await browser.close()

        total = len(net_rows)
        try:
            fp = urlparse(final_url).netloc
        except Exception:
            fp = ""
        hosts = {}
        for r in net_rows:
            try:
                h = urlparse(r["url"]).netloc
            except Exception:
                h = ""
            if h:
                hosts[h] = hosts.get(h, 0) + 1
        third_party_hosts = sorted([h for h in hosts if h and h != fp], key=lambda h: -hosts[h])[:15]

        meta = {
            "title": title,
            "user_agent": REALISTIC_UA,
            "html_len": len(html or ""),
            "text_len": len(visible_text or ""),
            "challenge": {"is_challenge": is_challenge, "kind": kind, "provider": provider},
            "redirect_chain": redirect_chain,
            "requests": {
                "total": total,
                "third_party_count": len(third_party_hosts),
                "third_party_hosts": third_party_hosts,
                "sample": [
                    {k: v for k, v in r.items() if k in ("url","status","type","time_ms")}
                    for r in net_rows[:50]
                ]
            },
            "duration_ms": int((time.perf_counter() - t0) * 1000)
        }

        return {
            "final_url": final_url,
            "visible_text": visible_text,
            "html": html,
            "screenshot_path": screenshot_path,
            "meta": meta
        }

    except Exception as e:
        return {
            "final_url": url,
            "visible_text": "",
            "html": f"ERROR: {e}",
            "screenshot_path": "",
            "meta": {"error": str(e), "challenge": {"is_challenge": False}}
        }
