from playwright.sync_api import Page, expect


class TransferPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url.rstrip("/")

    def goto(self):
        self.page.goto(f"{self.base_url}/")

    def submit_transfer(self, from_acct: str, to_acct: str, amount: str):
        self.page.get_by_label("From Account").select_option(from_acct)
        self.page.get_by_label("To Account").select_option(to_acct)
        self.page.get_by_label("Amount").fill(amount)
        self.page.get_by_role("button", name="Submit Transfer").click()

    def expect_transfer_completed(self, amount_text: str):
        status_banner = self.page.locator("#transfer-msg")
        expect(status_banner).to_be_visible()
        expect(status_banner).to_contain_text("Transfer completed")
        expect(status_banner).to_contain_text(amount_text)