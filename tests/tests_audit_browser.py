"""Exercise the production audit export from the existing Playwright browser harness."""


def check_judgment_audit(page, base):
    from playwright.sync_api import expect

    page.goto(base + "/web/review.html")
    page.get_by_role("link", name="Audit an argument from a judgment").click()
    choice = page.locator("#audit-case")
    expect(choice).to_be_enabled()
    choice.select_option("peerless")
    expect(page.locator("#audit-case-title")).to_contain_text("Peerless")
    page.goto(base + "/web/judgments.html#harsora/harsora-male-joinder")
    result = page.locator("#audit-finding")
    expect(result).to_contain_text("Bombay High Court")
    expect(result).to_contain_text("Counterexample found")
    witness = result.locator(".audit-scenario").filter(has_text="Counterexample scenario")
    expect(witness).to_have_count(1)
    expect(witness).to_contain_text("The applicant has joined no adult male respondent.")
    expect(witness).to_contain_text("Denied in this scenario")
    expect(result.get_by_role("link", name="Read the cited passage in the judgment")).to_have_attribute(
        "href", "https://api.sci.gov.in/jonew/judis/44159.pdf#page=54"
    )
    page.locator('#audit-findings a[href$="/harsora-remedy"]').click()
    expect(result).to_contain_text("Outside the model’s scope")
    expect(result).to_contain_text("Disputed in this scenario")
    page.reload()
    expect(result).to_contain_text("later proceeding")
    page.go_back()
    expect(result).to_contain_text("Counterexample found")
    page.locator("#audit-book > summary").click()
    principles = page.locator("#audit-principles > details")
    expect(principles).to_have_count(7)
    principles.first.locator(":scope > summary").click()
    expect(principles.first.get_by_role("link").first).to_have_attribute(
        "href", "https://archive.org/download/cu31924021652189/cu31924021652189.pdf#page=179"
    )
    principles.first.locator(":scope > details > summary").click()
    expect(principles.first.locator("details .audit-scenario").first).to_be_visible()
