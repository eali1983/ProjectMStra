from playwright.sync_api import Page, expect


class TransferPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def goto(self):
        self.page.goto(f"{self.base_url}/transfers")

    def submit_transfer(self, from_acct: str, to_acct: str, amount: str):
        self.page.get_by_label("From Account").select_option(from_acct)
        self.page.get_by_label("To Account").select_option(to_acct)
        self.page.get_by_label("Amount").fill(amount)
        self.page.get_by_role("button", name="Submit Transfer").click()

    def expect_transfer_completed(self, amount_text: str):
        status_banner = self.page.get_by_test_id("transfer-status")
        expect(status_banner).to_be_visible()
        expect(status_banner).to_contain_text("COMPLETED")
        expect(self.page.get_by_test_id("recent-activity")).to_contain_text(amount_text)