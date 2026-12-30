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
            themes = page.locator("#theme option").evaluate_all("(list)=>list.map(n=>n.value)")
            assert len(set(themes)) == 7
            for theme in themes:
                page.select_option("#theme", theme)
                assert page.locator("html").get_attribute("data-theme") == theme
                assert page.evaluate("""() => {
                    const css = getComputedStyle(document.documentElement);
                    let hex = css.getPropertyValue('--lime').trim();
                    const color = [1,3,5].map(i => parseInt(hex.slice(i,i+2),16)).join(', ');
                    return getComputedStyle(document.querySelector('nav button')).color === 'rgb(' + color + ')'
                        && getComputedStyle(document.querySelector('#load')).color === 'rgb(' + color + ')';
                }"""), theme
                page.set_viewport_size({"width": 320, "height": 830})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), theme
                page.set_viewport_size({"width": 1280, "height": 900})
                if os.environ.get("THEME_PREVIEWS"):
                    page.screenshot(path=os.path.join(os.environ["THEME_PREVIEWS"], theme + ".png"), full_page=True)
            page.reload()
            page.wait_for_function("!document.querySelector('#save').disabled")
            assert page.input_value("#theme") == themes[-1]
            page.select_option("#theme", "original")
            page.click('[data-field="temp_c"]')
            assert "°C" in page.inner_text("#load")
            page.click('#period button[value="600"]')
            assert "/ 300" in page.inner_text("#range")
            page.click('#period button[value="120"]')
            page.click('[data-field="load"]')
            page.locator("#chart").press("ArrowLeft")
            assert page.is_visible("#point") and "°C" in page.inner_text("#point")
            page.locator("#chart").press("Escape")
            assert not page.is_visible("#point")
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
            page.set_viewport_size({"width": 320, "height": 830})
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
            assert page.inner_text("#labTitle") == "Boşluk deneyi"
            page.select_option("#labDuration", "10")
            page.select_option("#labDelay", "0")
            assert page.evaluate("""() => {
                const row = t => ({time:new Date(t*1000).toISOString(),load:15,free_mib:4096,temp_c:69});
                const limits = {max_load:15,min_free:4096,max_temp:70};
                const run = (rows, grace=0) => windowReplay(rows, limits, 10, grace);
                const two = [row(0),row(5),row(14),row(19)];
                const a = run(two);
                if (a.whole || a.split !== 1 || a.windows !== 2 || a.longest !== 5) return false;
                if (run(two,1).split !== 0 || run([row(0),row(5),row(10)]).whole !== 1) return false;
                return [{free_mib:4095},{temp_c:70},{load:16},{temp_c:null}].every(
                    bad => run([row(0),{...row(5),...bad},row(10)]).windows === 0
                );
            }""")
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
        with page.expect_download() as policy:
            page.click("#policyExport")
        profile = json.loads(policy.value.path().read_text())
        assert profile["max_load"] == 80
        page.click("#reset")
        assert "max-load 15" in page.inner_text("#cmd")
        page.set_input_files("#policyFile", policy.value.path())
        page.wait_for_function("document.querySelector('#max').value === '80'", timeout=3000)
        page.set_input_files("#policyFile", {
            "name": "settings.json", "mimeType": "application/json",
            "buffer": json.dumps(dict(profile, max_load=20, extra=True)).encode()
        })
        page.wait_for_function("document.querySelector('#policyNote').textContent.includes('settings.json')", timeout=3000)
        assert page.input_value("#max") == "80"
        assert page.evaluate("""() => {
            data.queue = {timestamp:Date.now()/1000, gpu:0, allowed:false, state:'ready', remaining_s:42};
            showQueue();
            const count = events.length;
            showQueue();
            return events.length === count && events[0].source === 'watch';
        }""")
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
