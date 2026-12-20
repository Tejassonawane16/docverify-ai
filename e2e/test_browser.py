"""Browser end-to-end tests (Phase 4): real clicks in Chromium against the running stack.

They cover the main user journeys from the scenarios: an applicant registers and uploads a
document, the AI checks it, a reviewer opens the report with its sources and saves the final
decision, and the applicant sees the result. Run against a started stack:

    pip install -r e2e/requirements.txt && playwright install chromium
    E2E_BASE_URL=http://localhost:8080 pytest e2e
"""

import os
import re
import time
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

BASE = os.environ.get("E2E_BASE_URL", "http://localhost:8080").rstrip("/")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@docverify.local")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ChangeMe-Admin-123")
SAMPLES = Path(__file__).resolve().parent.parent / "ai-service" / "samples"
AI_TIMEOUT = int(os.environ.get("E2E_AI_TIMEOUT_MS", "120000"))
PASSWORD = "E2e-Test-Password-1"


def register(page: Page, name: str) -> str:
    email = f"e2e{time.time_ns()}@example.com"
    page.goto(f"{BASE}/register")
    page.get_by_label("Full name").fill(name)
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password", exact=False).first.fill(PASSWORD)
    page.get_by_label("Confirm password").fill(PASSWORD)
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("heading", name="My documents")).to_be_visible()
    return email


def upload(page: Page, doc_type: str, filename: str) -> None:
    page.get_by_label("Document type").select_option(label=doc_type)
    page.get_by_label("File").set_input_files(str(SAMPLES / filename))
    page.get_by_role("button", name="Upload", exact=True).click()
    expect(page.locator(".doc-list")).to_contain_text(filename)


def login(page: Page, email: str, password: str) -> None:
    page.goto(f"{BASE}/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Log in").click()


def login_ok(page: Page, email: str, password: str) -> None:
    login(page, email, password)
    expect(page).not_to_have_url(re.compile(r"/login$"))


def logout(page: Page) -> None:
    page.context.clear_cookies()
    page.evaluate("() => { localStorage.clear(); sessionStorage.clear() }")


def open_review(page: Page, applicant_email: str) -> None:
    login_ok(page, ADMIN_EMAIL, ADMIN_PASSWORD)
    page.goto(f"{BASE}/review")
    row = page.locator("tr", has_text=applicant_email)
    expect(row).to_be_visible()
    row.get_by_role("link").click()
    expect(page.get_by_role("heading", name="AI verification report")).to_be_visible()


@pytest.fixture()
def page(browser):
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    p = context.new_page()
    yield p
    context.close()


def test_applicant_upload_ai_report_and_reviewer_decision(page: Page):
    # 1. The applicant registers and uploads a valid IELTS certificate
    email = register(page, "Arjun Sanjay Mehta")
    upload(page, "Language certificate", "ielts_valid.pdf")
    logout(page)

    # 2. The reviewer opens it: the AI report shows a decision, confidence and sources
    open_review(page, email)
    report = page.locator(".ai-report")
    expect(report).to_be_visible(timeout=AI_TIMEOUT)
    expect(report.locator(".badge").first).to_have_text("Verified")
    expect(report).to_contain_text("Confidence")
    chip = report.locator(".chip").first
    expect(chip).to_have_text(re.compile(r"S\d+"))
    chip.click()
    expect(report).to_contain_text("language")  # the cited knowledge-base passage opens

    # 3. The reviewer confirms the recommendation
    page.get_by_role("button", name="Verified", exact=True).click()
    page.get_by_role("button", name="Save final decision").click()
    expect(page.get_by_text("Decision saved")).to_be_visible()
    logout(page)

    # 4. The applicant sees the final status
    login_ok(page, email, PASSWORD)
    expect(page.locator(".doc-list")).to_contain_text("Verified")


def test_diploma_mill_is_rejected_with_a_reason(page: Page):
    email = register(page, "Daniel Brooks")
    upload(page, "Degree certificate", "degree_diploma_mill.pdf")
    logout(page)

    open_review(page, email)
    report = page.locator(".ai-report")
    expect(report).to_be_visible(timeout=AI_TIMEOUT)
    expect(report.locator(".badge").first).to_have_text("Rejected")
    expect(report).to_contain_text("NOT recognised")


def test_reviewer_queue_and_knowledge_base_page(page: Page):
    login_ok(page, ADMIN_EMAIL, ADMIN_PASSWORD)
    page.goto(f"{BASE}/review")
    expect(page.get_by_role("heading", name="Review queue")).to_be_visible()
    # Text check instead of the "columnheader" role: browsers report a table without rows
    # (empty filter) as a layout table, so its header cells have no column-header role.
    expect(page.locator("table thead")).to_contain_text("AI recommendation")
    page.goto(f"{BASE}/admin/knowledge")
    expect(page.locator("body")).to_contain_text("grade-conversion")


def test_wrong_password_is_refused(page: Page):
    login(page, ADMIN_EMAIL, "wrong-password-123")
    expect(page.locator(".alert, [role=alert]").first).to_be_visible()
    assert "/login" in page.url
