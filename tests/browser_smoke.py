"""Optional UI check. Install Playwright and Chromium separately."""

import json
import os
import subprocess
import sys

from playwright.sync_api import sync_playwright


def inspect(page, demo):
    args = [sys.executable, "-m", "gpu_sentinel", "dashboard", "--no-browser"]
    if demo:
        args.extend(["--demo","--lang","en"])
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, text=True)
    try:
        page.goto(proc.stdout.readline().strip())
        page.wait_for_function("!document.querySelector('#save').disabled")
        if demo:
            assert "DEMO" in page.inner_text("#mode")
            assert "60 / 60" in page.inner_text("#range")
        page.click("#health")
        page.locator("#result").wait_for(state="visible")
        assert page.locator("#details > div").count() == 6
        if demo:
            assert "DEMO" in page.inner_text("#verdict")
            if os.environ.get("PREVIEW"):
                page.screenshot(path=os.environ["PREVIEW"], full_page=True)
            assert page.locator("html").get_attribute("lang")=="en"
            assert "5/6" in page.inner_text("#verdict")
            page.evaluate("report.timestamp -= 9;refreshAge()")
            assert page.locator("#result").get_attribute("data-stale") == "true"
            assert "normal" not in page.inner_text("#verdict")
            page.set_viewport_size({"width": 360, "height": 830})
            languages = page.locator("#language option").evaluate_all(
                "(list)=>list.map(n=>n.value)"
            )
            assert len(set(languages)) == 50
            for lang in languages:
                page.select_option("#language", lang)
                assert page.locator("html").get_attribute("lang") == lang
                assert page.inner_text(
                    "#health"
                ) and "undefined" not in page.inner_text("body")
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), lang
            page.select_option("#language", "tr")
            page.click("#close")
            page.get_by_role("button", name="Eşikler", exact=True).click()
            page.locator("#hot").fill("40")
            page.get_by_role("button", name="Genel bakış", exact=True).click()
            page.click("#health")
            page.locator("#result.warning").wait_for(state="visible")
            page.click("#close")
        with page.expect_download() as export:
            page.click("#save")
        assert "free_mib" in export.value.path().read_text()
        page.get_by_role("button", name="Donanım").click()
        with page.expect_download() as export:
            page.click("#export")
        assert (
            json.loads(export.value.path().read_text(encoding="utf-8"))["demo"] == demo
        )
        page.get_by_role("button", name="Eşikler", exact=True).click()
        page.locator("#max").fill("80")
        assert "max-load 80" in page.inner_text("#cmd")
        page.click("#reset")
        assert "max-load 15" in page.inner_text("#cmd")
        page.set_viewport_size({"width": 375, "height": 850})
        for tab in ["Genel bakış", "Donanım", "Eşikler", "Olaylar"]:
            page.get_by_role("button", name=tab, exact=True).click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if demo:
            with page.expect_download() as daily:
                page.click("#statsSave")
            assert "idle" in json.loads(daily.value.path().read_text())["stats"]["0"]
        print("PASS", "demo" if demo else "local")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        for simulate in [True, False]:
            inspect(browser.new_page(), simulate)
        browser.close()
