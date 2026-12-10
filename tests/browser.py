"""Smoke-test a built NyayLean site with Chromium. Run after scripts/site.py."""
import os
import re
import shutil
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from tests_audit_browser import check_judgment_audit


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def save_screenshot(page, name):
    if target := os.environ.get("RUNNER_TEMP"):
        page.screenshot(path=str(Path(target) / ("nyaylean-" + name + ".png")))


def review_checks(page, base):
    page.get_by_role("button", name="Judgments", exact=True).click()
    page.locator("#search").fill("Bilkis Yakub Rasool")
    reviewed = page.locator("#record-detail h2 a")
    expect(reviewed).to_have_attribute("href", base + "/web/review.html#remission-transfer")
    reviewed.click()
    expect(page.locator("#review-title")).to_contain_text("Bilkis")
    expect(page.locator("#review-errors")).to_contain_text("2022")
    expect(page.locator("#review-outcome .scenario-result")).to_have_text("Maharashtra")
    expect(page.locator("#review-primary a")).to_have_attribute("href", re.compile(r"^https://.*sci\.gov\.in/"))
    page.locator("#review-scenario").select_option("trial-transfer-reading")
    expect(page.locator("#review-outcome .scenario-result")).to_have_text("Gujarat")
    expect(page).to_have_url(base + "/web/review.html#remission-transfer/trial-transfer-reading")
    page.reload()
    expect(page.locator("#review-scenario")).to_have_value("trial-transfer-reading")
    expect(page.locator("#review-canons a").first).to_have_attribute("href", re.compile(r"^https://archive\.org/"))
    expect(page.locator("#review-canons")).to_contain_text("PDF p")
    expect(page.locator("#review-theorem")).to_contain_text("NyayLean.Interpretation.")
    page.locator("#canon-register > summary").click()
    expect(page.locator("#all-canons .canon-card")).to_have_count(20)
    save_screenshot(page, "judgment-review")
    page.locator("#review-case").select_option("audit/harsora")
    expect(page.locator("#audit-title")).to_contain_text("Harsora")
    expect(page.locator("#audit-analysis")).to_contain_text("Counterexample found")
    expect(page.locator("#audit-analysis")).to_contain_text("Bombay High Court")
    page.locator("#audit-finding").select_option("harsora-remedy")
    expect(page.locator("#audit-analysis")).to_contain_text("Requires judicial assessment")
    expect(page.get_by_role("link", name="Test your own reasoning")).to_have_attribute("href", "./logic.html")
    page.goto(base + "/web/")


def desktop_checks(page, base):
    page.goto(base + "/web/")
    expect(page.locator("#record-detail h2")).to_contain_text("Rajnesh")
    expect(page.locator("#record-detail pre code")).to_contain_text("theorem")
    save_screenshot(page, "explorer")
    review_checks(page, base)

    page.get_by_role("button", name="Acts", exact=True).click()
    page.locator("#search").fill("transfer of requests")
    expect(page.locator("#record-detail h2")).to_contain_text("Right to Information")
    page.locator("#search").fill("absent_qwerty123")
    expect(page.locator("#record-count")).to_have_text("0 records")
    page.get_by_role("button", name="Archive", exact=True).click()
    page.locator("#search").fill("1950_1_88_334_EN.pdf")
    expect(page.locator("#record-list .record-findings")).to_have_count(0)
    expect(page.locator("#record-detail .record-status")).to_have_count(0)
    expect(page.get_by_role("link", name="Open individual PDF")).to_have_attribute(
        "href",
        "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=1950/english/1950_1_88_334_EN.pdf",
    )
    page.locator("#search").fill("")
    page.get_by_role("button", name="All sources", exact=True).click()
    page.locator("#search").fill("Conflicting source citations")
    coal = page.locator("#record-list button").filter(has_text="Coal Mines (Conservation and Development)")
    expect(coal.locator(".record-findings")).to_contain_text("2 findings")
    expect(coal.locator(".record-findings")).to_contain_text("Conflicting source citations")
    coal.click()
    finding_links = page.locator("#record-detail .record-status a")
    expect(finding_links).to_have_count(2)
    expect(finding_links.nth(0)).to_have_attribute("href", base + "/web/status.html#entry/repeal-672")
    expect(finding_links.nth(1)).to_have_attribute("href", base + "/web/status.html#entry/citation-672")
    expect(page.get_by_role("link", name="Open individual PDF")).to_have_count(0)
    finding_links.nth(1).click()
    expect(page.locator("#status-list details[open]")).to_contain_text("Conflicting source citations")
    expect(page.locator("#status-list details[open]")).to_contain_text("Act 37 of 2023")
    page.goto(base + "/web/")

    page.locator("#nav-arguments").click()
    page.locator("#topic-select").select_option("maintenance")
    status = page.locator("#rule-disclose summary .badge")
    missing = page.locator("#rule-disclose .missing-facts")
    expect(status).to_have_text("Unknown")
    expect(missing).to_contain_text("earlier maintenance proceeding")
    page.locator('input[name="fact-prior"][value="yes"]').check()
    expect(missing).to_contain_text("subsequent maintenance proceeding")
    expect(missing).not_to_contain_text("earlier maintenance proceeding")
    page.locator('input[name="fact-later"][value="yes"]').check()
    expect(status).to_have_text("Supported")
    expect(missing).to_contain_text("selected facts already support")
    page.locator('input[name="fact-later"][value="no"]').check()
    expect(status).to_have_text("Contradicted")
    page.locator('input[name="fact-later"][value="yes"]').check()
    for fact in ("award", "dispute", "material"):
        page.locator(f'input[name="fact-{fact}"][value="yes"]').check()
    expect(page.locator("#rule-twoDirections summary .badge")).to_have_text("Supported")
    page.locator("#rule-twoDirections summary").click()
    expect(page.locator("#rule-twoDirections .path")).to_contain_text("prior award")
    expect(page.locator("#rule-twoDirections")).to_contain_text("Possible counterargument")
    synth = page.locator("#combine-grounds")
    synth.locator("summary").first.click()
    expect(page.locator("#joint-result")).to_contain_text("3 grounds")
    synth.locator('input[value="adjust"]').uncheck()
    expect(page.locator("#joint-result")).to_contain_text("2 grounds")
    expect(page.locator("#joint-result")).to_contain_text("generated from the selected grounds")
    page.locator('input[name="fact-changed"][value="yes"]').check()
    synth.locator('input[value="supplement"]').check()
    expect(page.locator("#joint-result")).to_contain_text("1 of 2 joint paths supported")
    expect(synth.locator(".joint-route")).to_have_count(2)
    synth.locator(".joint-route summary").first.click()
    expect(synth.locator(".joint-route").first.locator("ol")).to_have_count(3)
    save_screenshot(page, "arguments")
    page.locator("#clear-facts").click()
    expect(page.locator("#rule-twoDirections summary .badge")).to_have_text("Unknown")
    page.locator("#topic-select").select_option("remission")
    expect(page.locator("#rule-sentenceState")).to_be_visible()
    expect(page.get_by_role("link", name="Research prior use", exact=True)).to_have_attribute(
        "href", "./prior-use.html"
    )
    prior = page.locator("#rule-sentenceState").get_by_role("link", name="Research this ground")
    expect(prior).to_have_attribute("href", base + "/web/prior-use.html?rule=sentenceState")
    prior.click()
    expect(page.locator("#prior-rule")).to_have_value("sentenceState")
    expect(page.locator("#prior-results")).to_contain_text("Shobha Gupta")
    page.goto(base + "/web/#arguments")

    page.locator("#nav-international").click()
    expect(page.get_by_role("heading", name="New Zealand")).to_be_visible()
    expect(page.get_by_role("link", name="Read the tax code example")).to_have_attribute(
        "href", "https://github.com/CatalaLang/catala-examples/tree/master/us_tax_code"
    )

    page.locator("#nav-maxims").click()
    page.locator("#search").fill("Audi alteram partem")
    expect(page.locator("#maxim-detail h2")).to_have_text("Audi alteram partem")
    expect(page.locator("#maxim-detail")).to_contain_text("M.J. James")
    expect(page.locator("#maxim-detail pre code")).to_contain_text("hearingGround")
    expect(page.get_by_role("link", name="Read Broom")).to_have_attribute(
        "href", "https://archive.org/details/cu31924022835551/page/n173/mode/2up"
    )
    page.locator("#search").fill("")
    page.locator("#maxim-register").select_option("alphabet")
    expect(page.locator("#maxim-count")).to_contain_text("618 OCR entries")
    save_screenshot(page, "maxims")
    page.locator("#nav-constitution").click()
    expect(page.locator("main")).to_be_visible()
    expect(page.locator("h1")).to_contain_text("Constitution")
    page.locator("#article-search").fill("124A")
    expect(page.locator("#article-detail")).to_contain_text("99th Amendment")
    expect(page.locator("#article-count")).to_have_text("1 matching heading")
    page.locator("#article-list").get_by_role("link").click()
    expect(page).to_have_url(base + "/web/constitution.html#articles/124A")
    page.get_by_role("link",name="Cross-references",exact=True).click()
    page.locator("#edge-filter").fill("express exception")
    page.locator("#edge-list").get_by_role("link", name="Art 368", exact=True).click()
    expect(page.locator("#article-detail > h3")).to_have_text("Article 368")
    page.reload()
    expect(page.locator("#article-detail > h3")).to_have_text("Article 368")
    page.locator("#article-detail").get_by_role("link", name="Art 13", exact=True).first.click()
    expect(page.locator("#article-detail > h3")).to_have_text("Article 13")
    page.go_back()
    expect(page.locator("#article-detail > h3")).to_have_text("Article 368")
    page.go_forward()
    expect(page.locator("#article-detail > h3")).to_have_text("Article 13")
    page.get_by_role("link",name="Cross-references",exact=True).click()
    page.locator("#edge-filter").fill("overruling")
    expect(page.locator("#edge-list")).to_contain_text("Puttaswamy")
    page.get_by_role("link",name="Conflict checks",exact=True).click()
    expect(page.locator("#conflict-list article").first).to_be_visible()
    pair = page.locator("#pair-result")
    expect(pair.locator("h4")).to_have_text("Precedent overruled on a specified proposition")
    page.locator("#pair-left").select_option("adr-purchases")
    page.locator("#pair-right").select_option("example-no-purchase-report")
    expect(pair.locator("h4")).to_have_text("Opposing propositions requiring review")
    expect(pair).to_contain_text("2019-04-12")
    page.locator("#pair-right").select_option("adr-purchases-before")
    expect(pair.locator("h4")).to_have_text("Disjoint periods")
    pair.locator("summary").click()
    expect(pair.get_by_text("ADR · purchases before the first covered day", exact=True)).to_be_visible()
    expect(pair.locator("a").first).to_have_attribute(
        "href", "https://www.api.sci.gov.in/supremecourt/2024/17622/"
        "17622_2024_1_30_54391_Order_02-Aug-2024.pdf#page=2"
    )
    save_screenshot(page, "conflicts")

    page.locator("#nav-status").click()
    expect(page.locator("h1")).to_contain_text("Legal status")
    page.locator('#status-categories [data-category="outdated"]').click()
    expect(page.locator("#status-list details").first).to_be_visible()
    page.get_by_role("link", name="Next →", exact=True).click()
    expect(page.locator("#status-pages")).to_contain_text("Page 2 of")
    page.locator("#status-search").fill("32A")
    ndps = page.locator("#status-list details").filter(has_text="32A").first
    expect(ndps).to_contain_text(re.compile("suspen", re.IGNORECASE))
    ndps.get_by_role("link", name="Link to finding").click()
    expect(page.locator("#status-count")).to_have_text("1 finding")
    page.reload()
    expect(page.locator("#status-list details[open]")).to_contain_text("32A")
    page.locator('#status-categories [data-category="grey"]').click()
    grey = page.locator('#status-list details[data-category="grey"]').first
    expect(grey).to_be_visible()
    expect(page.locator('#status-list details[data-category="outdated"]')).to_have_count(0)
    expect(grey.locator("li a").first).to_have_attribute("href", re.compile(r"^https?://"))
    kind = page.locator("#status-kind option").nth(1).get_attribute("value")
    page.locator("#status-kind").select_option(kind)
    expect(grey.locator("summary")).to_contain_text(kind)
    page.locator("#status-search").fill("absent_qwerty123")
    expect(page.locator("#status-count")).to_have_text("0 findings")
    page.get_by_role("link", name="Browse all findings").click()
    expect(page.locator("#status-list details").first).to_be_visible()
    save_screenshot(page, "legal-status")


def mobile_checks(page, base):
    page.goto(base + "/web/")
    expect(page.locator("#record-detail h2")).to_contain_text("Rajnesh")
    menu = page.locator(".mobile-nav")
    expect(menu).to_be_visible()
    menu.locator("summary").click()
    menu.get_by_role("link", name="Arguments", exact=True).click()
    expect(page.locator("#arguments-title")).to_be_visible()
    expect(menu.locator("nav")).to_be_hidden()
    save_screenshot(page, "mobile-arguments")
    menu.locator("summary").click()
    menu.get_by_role("link", name="Maxims", exact=True).click()
    expect(page.locator("#maxim-list .record-button").first).to_be_visible()
    page.goto(base + "/web/constitution.html#articles/999")
    expect(page.locator("#article-detail")).to_contain_text("not listed")
    page.locator("#article-search").fill("Article 21A")
    expect(page.locator("#article-detail > h3")).to_have_text("Article 21A")
    expect(page).to_have_url(base + "/web/constitution.html#articles")
    menu.locator("summary").click()
    menu.get_by_role("link", name="Legal status", exact=True).click()
    expect(page.locator("#status-list details").first).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile horizontal overflow"


def main():
    if not (DIST / "web" / "records.json").is_file():
        raise SystemExit("Build the site with python3 scripts/site.py first")
    handler = partial(QuietHandler, directory=str(DIST))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as playwright:
                executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or shutil.which("google-chrome")
                browser = playwright.chromium.launch(executable_path=executable, headless=True)
                errors = []
                for width, height, check in ((1440, 1024, desktop_checks), (390, 844, mobile_checks)):
                    page = browser.new_page(viewport={"width": width, "height": height})
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    base = "http://127.0.0.1:" + str(server.server_port)
                    check(page, base)
                    check_judgment_audit(page, base)
                    page.close()
                browser.close()
                assert not errors, errors
        finally:
            server.shutdown()
            worker.join()
    print("Desktop and mobile browser checks passed")


if __name__ == "__main__":
    main()
