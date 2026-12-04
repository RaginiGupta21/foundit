"""Browser end-to-end tests (Playwright + Chromium). Skipped automatically if Playwright is not installed.

    pip install playwright && playwright install chromium
    pytest tests/e2e -q                       # run
    SCREENSHOT_DIR=docs/screenshots pytest tests/e2e -q   # also (re)generate README screenshots
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

pytest.importorskip("playwright")
import urllib.request                                   # noqa: E402
from playwright.sync_api import sync_playwright         # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SHOTS = os.environ.get("SCREENSHOT_DIR")


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def server():
    tmp = tempfile.mkdtemp(prefix="foundit_e2e_")
    env = {**os.environ, "FOUNDIT_DATA_DIR": tmp, "FOUNDIT_RATE_LIMIT": "0", "FOUNDIT_ADMIN_PASSWORD": "e2e-pass"}
    subprocess.run([sys.executable, "scripts/seed_demo_db.py", "--reset"], cwd=ROOT, env=env, check=True, capture_output=True)
    port = _free_port()
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
                            cwd=ROOT, env=env)
    base = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/health", timeout=1)
            break
        except Exception:
            time.sleep(0.25)
    tokens = json.loads((Path(tmp) / "artifacts" / "demo_tokens.json").read_text())
    yield {"base": base, "tokens": tokens, "tmp": tmp}
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as exc:                      # browsers are a separate download
            pytest.skip(f"Chromium not available ({str(exc).splitlines()[0][:80]}). Run: playwright install chromium")
        yield b
        b.close()


def _page(browser, errors, storage=None, viewport=(1280, 900), bypass_csp=False, scheme=None):
    ctx = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]}, bypass_csp=bypass_csp,
                              color_scheme=scheme or "light")
    if storage:
        ctx.add_init_script("for (const [k,v] of Object.entries(%s)) localStorage.setItem(k, JSON.stringify(v));" % json.dumps(storage))
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    return ctx, page


def wait_until(fn, timeout=8.0):
    """Poll a Python predicate (Playwright's wait_for_function needs eval, which our strict CSP forbids)."""
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return
        time.sleep(0.1)
    raise AssertionError("condition not met in time")


def shot(page, name):
    if SHOTS:
        Path(SHOTS).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(SHOTS) / f"{name}.png"), full_page=True)


def test_all_pages_load_without_js_errors(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    b, t = server["base"], server["tokens"]
    pages = {"home": "/", "browse": "/browse.html?kind=found", "report": "/report.html?kind=found", "about": "/about.html",
             "dashboard": "/dashboard.html", "my": "/my.html", "item_found": f"/item.html?id={t['found']['id']}",
             "item_lost": f"/item.html?id={t['lost']['id']}"}
    for name, path in pages.items():
        page.goto(b + path)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)
        shot(page, name)
    assert errors == []
    ctx.close()


def test_home_shows_live_stats_and_cards(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + "/")
    page.wait_for_selector(".icard")
    assert page.locator(".stat-card").count() == 4 and page.locator(".icard").count() >= 4
    ctx.close()
    assert errors == []


def test_browse_filters_and_search(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + "/browse.html")
    page.wait_for_selector(".icard")
    total = page.inner_text("#count")
    page.click('#kindseg [data-kind="lost"]')
    wait_until(lambda: page.locator(".icard .b-found").count() == 0)
    page.fill("input[name=q]", "zzzzqqq")
    page.wait_for_selector("text=Nothing matches")
    page.click("#resetbtn")
    page.wait_for_selector(".icard")
    assert page.inner_text("#count") == total
    ctx.close()
    assert errors == []


def test_dashboard_renders_charts_and_demo_toggle(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + "/dashboard.html")
    page.wait_for_selector(".kpi")
    page.wait_for_timeout(800)
    assert page.locator("canvas").count() == 6 and page.locator(".kpi").count() == 8
    assert page.evaluate("Object.keys(Chart.instances).length") == 6
    assert not page.locator("#demobanner").is_hidden()
    page.uncheck("#demo")
    page.wait_for_selector("#demobanner.hidden", state="attached")
    ctx.close()
    assert errors == []


def test_owner_view_shows_private_fields_only_with_token(server, browser):
    errors = []
    t = server["tokens"]["found"]
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + f"/item.html?id={t['id']}")
    page.wait_for_selector("h1")
    assert page.locator("text=This is your report").count() == 0 and page.locator("text=Is this yours?").count() == 1
    ctx.close()
    ctx, page = _page(browser, errors, storage={"foundit.items": [{"id": t["id"], "token": t["token"], "kind": "found", "title": "x"}]})
    page.goto(server["base"] + f"/item.html?id={t['id']}")
    page.wait_for_selector("text=This is your report")
    assert page.locator("text=Secret answer").count() == 1 and page.locator("text=Is this yours?").count() == 0
    shot(page, "item_owner")
    ctx.close()
    assert errors == []


def test_admin_login_and_actions(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + "/admin.html")
    page.fill("#pw", "wrong")
    page.click("#go")
    page.wait_for_selector(".toast.err")
    page.fill("#pw", "e2e-pass")
    page.click("#go")
    page.wait_for_selector("#tbl tr:nth-child(2)")
    assert page.locator("#defpw").is_hidden()
    assert "@" not in page.inner_text("#tbl")                     # no contact details in admin table
    shot(page, "admin")
    ctx.close()
    assert [e for e in errors if "401" not in e] == []


def test_full_journey_report_match_claim_verify_return(server, browser):
    base, errors = server["base"], []
    import numpy as np
    from data.synthetic_seed import render_photo
    photo = str(Path(server["tmp"]) / "umbrella.jpg")
    render_photo("Other", "umbrella", "purple", 2, 1, np.random.default_rng(5)).save(photo, quality=88)
    # 1) a finder reports a found item through the UI
    fctx, finder = _page(browser, errors)
    finder.goto(base + "/report.html?kind=found")
    finder.fill("input[name=title]", "Purple Zorblax umbrella")
    finder.click('[data-cat="Other"]')
    finder.click('[data-color="purple"]')
    finder.fill("input[name=brand]", "Zorblax")
    finder.fill("textarea[name=description]", "Foldable umbrella with a wooden handle")
    finder.click("#next")
    finder.set_input_files("#file", photo)
    finder.wait_for_selector("#prev", state="visible")
    finder.click("#next")
    finder.select_option("select[name=zone_id]", label="Central Library")
    finder.click("#next")
    finder.fill("input[name=verification_question]", "What is written on the handle?")
    finder.fill("input[name=verification_answer]", "Rain Check")
    finder.fill("#foundfields input[name=reporter_contact]", "Library desk, ask for Sam")
    finder.click("#next")                                           # no consent yet -> blocked
    finder.wait_for_selector(".toast.err")
    finder.check("#consent")
    finder.click("#next")
    finder.wait_for_selector("text=Report submitted")
    shot(finder, "report_done")
    found_id = finder.evaluate("JSON.parse(localStorage.getItem('foundit.items'))[0].id")
    assert found_id

    # 2) the owner reports the lost umbrella and sees the smart match
    octx, owner = _page(browser, errors)
    owner.goto(base + "/report.html?kind=lost")
    owner.fill("input[name=title]", "Lost purple umbrella Zorblax")
    owner.click('[data-cat="Other"]')
    owner.click('[data-color="purple"]')
    owner.fill("textarea[name=description]", "my foldable umbrella, wooden handle with writing")
    owner.click("#next"); owner.click("#next")
    owner.select_option("select[name=zone_id]", label="Central Library")
    owner.click("#next")
    owner.check("#consent")
    owner.click("#next")
    owner.wait_for_selector("text=Report submitted")
    owner.click("text=See smart matches")
    owner.wait_for_selector(".match")
    card = owner.locator(".match").first
    assert "Zorblax" in card.inner_text() and card.locator(".bar").count() == 5
    score = int(card.locator("big").inner_text().rstrip("%"))
    assert score >= 50
    shot(owner, "item_matches")
    owner.click('[data-fb="good"]')
    owner.wait_for_selector("text=You rated")

    # 3) owner claims the found item, linking their lost report
    owner.click(".match a.btn:has-text('This is mine')")
    owner.wait_for_selector("#claimcard")
    assert "What is written on the handle?" in owner.inner_text("#claimcard")
    owner.fill("#c_ans", "rain check")
    owner.fill("#c_contact", "owner@campus.edu")
    owner.click("#c_go")
    owner.wait_for_selector("text=Waiting for the finder")
    assert owner.locator("text=Library desk").count() == 0          # contact NOT revealed yet
    shot(owner, "claim_pending")

    # 4) the finder reviews and approves
    finder.goto(f"{base}/item.html?id={found_id}")
    finder.wait_for_selector("text=Claims to review")
    assert "rain check" in finder.inner_text(".claimrow") and "Rain Check" in finder.inner_text(".claimrow")
    shot(finder, "finder_claims")
    finder.once("dialog", lambda d: d.accept())
    finder.click("button:has-text('Approve')")
    finder.wait_for_selector("text=Mark as returned")

    # 5) owner sees the contact, confirms receipt
    owner.reload()
    owner.wait_for_selector("text=Claim approved")
    assert "Library desk, ask for Sam" in owner.inner_text("body")
    shot(owner, "claim_approved")
    owner.click("#got")
    owner.wait_for_selector("text=Item returned")
    finder.reload()
    finder.wait_for_selector(".badge.s-returned")
    for c in (fctx, octx):
        c.close()
    assert errors == [], errors


def test_sensitive_category_hides_photo_and_details(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + "/report.html?kind=lost")
    page.fill("input[name=title]", "Priya Nair student ID roll 21CS044")
    page.click('[data-cat="ID/Documents"]')
    page.click("#next")
    assert page.locator("#sensnote").is_visible() and page.locator("#file").is_disabled()
    page.click("#next")
    page.select_option("select[name=zone_id]", index=3)
    page.click("#next")
    page.check("#consent")
    page.click("#next")
    page.wait_for_selector("text=Report submitted")
    iid = page.evaluate("JSON.parse(localStorage.getItem('foundit.items'))[0].id")
    page2 = ctx.new_page()
    page2.goto(server["base"] + f"/browse.html?kind=lost")
    page2.wait_for_selector(".icard")
    assert "Priya" not in page2.inner_text("body") and "21CS044" not in page2.inner_text("body")
    ctx.close()
    assert errors == []


def test_mobile_layout_has_no_horizontal_overflow(server, browser):
    errors = []
    ctx, page = _page(browser, errors, viewport=(390, 844))
    for path in ("/", "/browse.html", "/report.html?kind=lost", f"/item.html?id={server['tokens']['found']['id']}", f"/item.html?id={server['tokens']['lost']['id']}", "/dashboard.html", "/about.html", "/my.html"):
        page.goto(server["base"] + path)
        page.wait_for_load_state("networkidle")
        sw, cw = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        assert sw <= cw + 2, f"{path} overflows: {sw} > {cw}"
        # stricter: nothing inside <main> may poke out of the viewport (overflow:hidden containers would hide it from scrollWidth)
        bad = page.evaluate("""() => [...document.querySelectorAll('main *')].filter(e => {
            if (e.closest('.table-wrap, .honey, dialog, #toasts') || getComputedStyle(e).position === 'fixed') return false;
            const r = e.getBoundingClientRect(); return r.width > 0 && r.right > window.innerWidth + 1; })
            .slice(0, 5).map(e => e.tagName + '.' + e.className)""")
        assert bad == [], f"{path}: elements extend past the viewport: {bad}"
    page.goto(server["base"] + "/")
    page.wait_for_selector(".icard")
    shot(page, "mobile_home")
    ctx.close()
    assert errors == []


def test_theme_toggle_persists_and_charts_redraw(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + "/dashboard.html")
    page.wait_for_selector(".kpi")
    assert page.get_attribute("html", "data-theme") == "light"
    page.click("#theme-btn")
    assert page.get_attribute("html", "data-theme") == "dark"
    page.wait_for_timeout(300)
    shot(page, "dashboard_dark")
    page.reload()
    page.wait_for_selector(".kpi")
    assert page.get_attribute("html", "data-theme") == "dark"            # remembered
    assert page.evaluate("Object.keys(Chart.instances).length") == 6
    ctx.close()
    assert errors == []


def test_mobile_menu_opens_and_closes(server, browser):
    errors = []
    ctx, page = _page(browser, errors, viewport=(390, 844))
    page.goto(server["base"] + "/")
    assert not page.locator(".nav-links").is_visible()
    page.click("#nav-toggle")
    assert page.locator(".nav-links").is_visible() and page.get_attribute("#nav-toggle", "aria-expanded") == "true"
    page.click('.nav-links a:has-text("Browse")')
    page.wait_for_url("**/browse.html")
    page.wait_for_selector(".icard")
    shot(page, "mobile_browse")
    ctx.close()
    assert errors == []


def test_report_wizard_pickers_and_live_preview(server, browser):
    errors = []
    ctx, page = _page(browser, errors)
    page.goto(server["base"] + "/report.html?kind=lost")
    page.fill("input[name=title]", "Green Nike backpack")
    page.click('[data-cat="Bag"]')
    assert page.get_attribute('[data-cat="Bag"]', "aria-checked") == "true"
    assert "Green Nike backpack" in page.inner_text("#preview-card")
    page.click("#next")
    page.click("#next")                                                   # photo is optional
    page.select_option("select[name=zone_id]", index=3)
    page.click('[data-d="1"]')                                            # "Yesterday" quick-date chip
    assert page.input_value("input[name=event_date]") != ""
    page.click("#next")
    shot(page, "report_step4")
    ctx.close()
    assert errors == []


AXE_PAGES = {"home": "/", "browse": "/browse.html", "report": "/report.html?kind=found", "about": "/about.html", "dashboard": "/dashboard.html", "my": "/my.html"}


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_accessibility_audit_axe(server, browser, scheme):
    """Automated WCAG 2 A/AA audit (axe-core): no serious or critical violations, incl. colour contrast."""
    errors = []
    ctx, page = _page(browser, errors, bypass_csp=True, scheme=scheme)
    t = server["tokens"]
    pages = dict(AXE_PAGES, item=f"/item.html?id={t['lost']['id']}")
    failures = []
    for name, path in pages.items():
        page.goto(server["base"] + path)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(500)
        assert page.get_attribute("html", "data-theme") == scheme
        page.add_script_tag(path=str(ROOT / "tests/e2e/vendor/axe.min.js"))
        res = page.evaluate("axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']}})")
        for v in res["violations"]:
            if v["impact"] in ("serious", "critical"):
                failures.append(f"{scheme}/{name}: {v['id']} ({v['impact']}) x{len(v['nodes'])} e.g. {v['nodes'][0]['target']} - {v['nodes'][0].get('failureSummary','')[:160]}")
    ctx.close()
    assert failures == [], "\n".join(failures)
