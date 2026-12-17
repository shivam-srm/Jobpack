"""Optional Chromium smoke test. Run while app.py is serving a fresh local session."""

import os
import tempfile
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright


def check(browser, width, folder):
    page = browser.new_page(viewport={"width": width, "height": 880})
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda d: d.accept())

    def click(action):
        page.locator(f'[data-action="{action}"]:visible').first.click()

    def shot(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        if os.getenv("SHOTS"):
            page.screenshot(
                path=f"{os.environ['SHOTS']}/{name}{width}.png", full_page=True
            )

    page.goto("http://127.0.0.1:3000")
    page.wait_for_selector("#url")
    shot("home")
    click("master")
    page.locator('[name="summary"]').fill("Software engineering student.")
    click("saveMaster")
    page.reload()
    page.fill("#url", "https://127.0.0.1/")
    click("analyze")
    page.get_by_text(
        "Private or reserved network addresses are blocked.", exact=False
    ).wait_for()
    click("example")
    shot("paste")
    click("analyze")
    page.get_by_text("Requirements to confirm").wait_for()
    shot("fit")
    page.select_option("#focus", "backend")
    opening = "I want to work on how a team controls access to shared files."
    page.fill("#motivation", opening)
    click("generate")
    page.wait_for_selector("#preview img")
    assert "8 of 8 supported terms" in page.inner_text("#pdfReview")
    assert "PostgreSQL" in page.inner_text("#pdfReview")
    click("extracted")
    assert "FieldNotes" in page.inner_text("dialog")
    click("close")
    shot("docs")
    cv = page.locator("#content")
    assert "Software engineering student." in cv.input_value()
    original = cv.input_value()
    assert original.index("FieldNotes") < original.index("IndexLab")
    cv.fill(original.replace("Docker, ", "") + "\nAdditional text # % $ &")
    assert page.locator('[data-download="bundle"]').is_disabled()
    assert not page.locator("#pdfReview").count()
    click("letter")
    assert opening in cv.input_value()
    cv.fill("changed")
    click("regenerate")
    page.wait_for_selector("#preview img")
    assert "Northstar Labs" in cv.input_value()
    assert opening in cv.input_value()
    assert "7 of 8 supported terms" in page.inner_text("#pdfReview")
    click("resume")
    assert cv.input_value().endswith("Additional text # % $ &")
    click("save")
    for key in ["resume.pdf", "letter.pdf", "resume.tex", "letter.tex", "bundle"]:
        with page.expect_download() as pending:
            page.locator(f'[data-download="{key}"]').click()
        file = pending.value
        assert file.suggested_filename.startswith(
            "Alex_Morgan_Northstar_Labs_Backend_Engineer_"
        )
        path = Path(folder) / file.suggested_filename
        file.save_as(path)
        if key == "bundle":
            with zipfile.ZipFile(path) as z:
                assert len(z.namelist()) == 4 and not z.testzip()
    page.reload()
    page.wait_for_selector("#url")
    click("packs")
    page.click("[data-open]")
    page.wait_for_selector("#preview img")
    assert cv.input_value().endswith("Additional text # % $ &")
    click("packs")
    page.click("[data-delete]")
    page.get_by_text("No saved packs yet").wait_for()
    assert not errors, errors
    page.close()
    print(width, "passed")


with sync_playwright() as driver, tempfile.TemporaryDirectory() as folder:
    browser = driver.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width in [1370, 390]:
        check(browser, width, folder)
    browser.close()
