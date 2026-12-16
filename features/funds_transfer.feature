Feature: Internal Funds Transfer
  As an authenticated retail banking customer
  I want to transfer funds between eligible accounts
  So that my balances update accurately and securely without duplicate charges

  Background:
    Given customer "alice_doe" is authenticated with a valid MFA session
    And "alice_doe" owns Checking Account "CHK-1001" with an active status and balance of "$1,500.00"
    And "alice_doe" owns Savings Account "SAV-2001" with an active status and balance of "$500.00"
    And the daily outbound transfer limit for "CHK-1001" is "$1,000.00"

  @smoke @critical @happy-path
  Scenario: Successful internal transfer updates both balances atomically
    When "alice_doe" submits a transfer of "$250.50" from "CHK-1001" to "SAV-2001" with idempotency key "req-9001"
    Then the transfer status should be "COMPLETED"
    And the balance of "CHK-1001" should be "$1,249.50"
    And the balance of "SAV-2001" should be "$750.50"
    And an immutable audit record should exist for "req-9001" with amount "$250.50"

  @negative @boundary
  Scenario: Reject transfer exceeding available account balance
    When "alice_doe" submits a transfer of "$1,500.01" from "CHK-1001" to "SAV-2001" with idempotency key "req-9002"
    Then the transfer should be rejected with error code "INSUFFICIENT_FUNDS"
    And the balance of "CHK-1001" should remain "$1,500.00"
    And the balance of "SAV-2001" should remain "$500.00"

  @negative @compliance @limits
  Scenario: Reject transfer exceeding daily cumulative limit
    Given "alice_doe" has already transferred "$800.00" today from "CHK-1001"
    When "alice_doe" submits a transfer of "$200.01" from "CHK-1001" to "SAV-2001" with idempotency key "req-9003"
    Then the transfer should be rejected with error code "DAILY_LIMIT_EXCEEDED"
    And the balance of "CHK-1001" should remain "$1,500.00"

  @resilience @idempotency
  Scenario: Duplicate request with identical idempotency key does not double-debit
    Given "alice_doe" completed a transfer of "$100.00" from "CHK-1001" to "SAV-2001" with idempotency key "req-9004"
    When the client retries the exact same transfer request with idempotency key "req-9004"
    Then the API should return the original "COMPLETED" receipt
    And the balance of "CHK-1001" should be "$1,400.00"
    And only one debit entry should exist for "req-9004"

  @security @authorization
  Scenario: Block transfer initiated from another customer's account
    Given customer "bob_smith" owns Checking Account "CHK-9999" with balance of "$5,000.00"
    When "alice_doe" attempts to transfer "$100.00" from "CHK-9999" to "SAV-2001"
    Then the request should fail with HTTP status 403 and error code "UNAUTHORIZED_ACCOUNT_ACCESS"
    And the balance of "CHK-9999" should remain "$5,000.00"