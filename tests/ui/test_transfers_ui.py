import pytest
from playwright.sync_api import Page
from pages.transfer_page import TransferPage


@pytest.mark.ui
@pytest.mark.smoke
def test_ui_internal_funds_transfer_flow(page: Page, ui_base_url: str):
    page.goto(f"{ui_base_url}/login")
    page.get_by_label("Username").fill("alice_doe")
    page.get_by_label("Password").fill("TestPassword123!")
    page.get_by_role("button", name="Sign In").click()

    transfer_page = TransferPage(page, ui_base_url)
    transfer_page.goto()
    transfer_page.submit_transfer("CHK-1001", "SAV-2001", "50.00")
    transfer_page.expect_transfer_completed("$50.00")