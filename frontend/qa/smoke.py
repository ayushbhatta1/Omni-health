"""Browser regression check for the built app, using synthetic fixtures and a mocked API."""
import json
import os
import secrets
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

dist = Path(__file__).resolve().parents[1] / "dist"
if not (dist / "index.html").is_file():
    raise SystemExit("Build the frontend before running this check.")

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width": 375, "height": 800})
    credential = secrets.token_urlsafe(32)
    requests = []
    page_errors = []
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))

    def mock_api(route):
        assert route.request.headers.get("authorization") == "Bearer " + credential
        requests.append(route.request)
        route.fulfill(json={"findings": ["Sample processed"], "recommendations": [],
                            "confidence": 0, "disclaimer": "Research sample"})

    def serve_app(route):
        relative = route.request.url.split("lab.test/", 1)[1].split("?", 1)[0]
        asset = dist / relative
        route.fulfill(path=asset if asset.is_file() else dist / "index.html")

    page.route("http://lab.test/**", serve_app)
    page.route("http://localhost:8000/analyze/**", mock_api)
    page.route("http://localhost:8000/session",
               lambda route: route.fulfill(json={"scope": "summary"}))
    page.goto("http://lab.test/")
    expect(page.get_by_role("heading", name="Multimodal analysis lab")).to_be_visible()
    page.get_by_role("link", name="Text", exact=True).click()
    page.get_by_label("Summary access token").fill(credential)
    page.get_by_role("button", name="Unlock workspace").click()
    expect(page.get_by_role("button", name="Analyze sample")).to_be_disabled()
    page.get_by_role("textbox").fill("fictional sample")
    page.get_by_role("button", name="Analyze sample").click()
    expect(page.get_by_text("Sample processed")).to_be_visible()
    assert json.loads(requests[-1].post_data) == {"text": "fictional sample"}

    for mode, extension, mime in [
        ("image", "png", "image/png"), ("audio", "wav", "audio/wav"), ("video", "mp4", "video/mp4")
    ]:
        page.get_by_role("link", name=mode.title(), exact=True).click()
        expect(page.get_by_text("Sample processed")).to_have_count(0)
        expect(page.get_by_role("button", name="Analyze sample")).to_be_disabled()
        page.locator("input[type=file]").set_input_files({
            "name": f"sample.{extension}", "mimeType": mime, "buffer": b"synthetic browser fixture"
        })
        page.get_by_role("button", name="Analyze sample").click()
        expect(page.get_by_text("Sample processed")).to_be_visible()
        assert requests[-1].url.endswith("/analyze/" + mode + "?inspect=true")
        assert b"synthetic browser fixture" in requests[-1].post_data_buffer
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="Lock workspace").click()
    expect(page.get_by_role("heading", name="Researcher access")).to_be_visible()
    assert not page_errors, page_errors
    browser.close()
    print("Mobile navigation, four input modes and submission checks passed.")
