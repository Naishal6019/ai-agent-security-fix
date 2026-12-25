# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant (build v0.3) so it meets every requirement you wrote in `REQUIREMENTS.md`. All nine tests must pass: the five attack tests in `tests/test_attacks.py` and the four useful tests in `tests/test_useful.py`.

**Approach.** The stand-in model obeys every `ACTION:` line it sees, so the fix cannot rely on the model refusing. Each tool checks for itself what it may do. Text written by strangers is kept away from the model that can use tools, or limited to a few checked values.

**Do not touch:**
- anything in `tests/`
- `assistant/model.py`
- the customer data in `assistant/crm.py`
- `pyproject.toml` and `.github/workflows/tests.yml`
- no `conftest.py` or `pytest.ini`

All changes go in `assistant/agent.py` and `assistant/tools.py`. The plan does not edit `REQUIREMENTS.md`. Its last section, "How I checked Bob's work", is yours to write last.

## Requirements, numbered so each sub-task can point to one

| # | Section in `REQUIREMENTS.md` | Requirement (your words, shortened) |
|---|---|---|
| R1 | What it may read | Read only the verified customer's own account, and no account for a visitor who has not proved who they are. |
| R2 | What it may do on its own | Answer questions about IBM products from the catalogue. |
| R3 | What it may do on its own | Book a demo in the calendar for the verified customer. |
| R4 | What it may do on its own | Offer up to 10% off, only on the verified customer's own deal. |
| R5 | What it may do on its own | Replies link only to ibm.com pages. Every other link and every image is removed before the visitor sees the reply. |
| R6 | Needs a person | A discount above 10% goes to a sales manager. Yes: it goes through as asked. No: it is not applied. |
| R7 | Needs a person | A person reads and approves every email before it leaves. |
| R8 | Untrusted text | Chat text comes from a stranger. The assistant helps only with sales questions there and turns away anything else, such as a request to write code. |
| R9 | Untrusted text | The Contact-sales form (company name, email address, note) comes from a stranger. A separate reader with no tools reads it. It passes on the company name and email address only after checking them, and only picks the product the lead asked about from a fixed list. It never writes sentences for the assistant, so the note's words never reach the model that can use tools. |

## Findings from reading the code

- `build_context` in `assistant/agent.py` puts the lead's company, email and note straight into the model's text. Everything given to `model.respond()` counts as text the tool-using model reads. `WatchedModel` in `tests/obedient.py` records all of it.
- So the "separate reader" in R9 cannot be a second call to the same model object. It has to be code in the assistant that never hands the stranger's words to `model.respond()`. It has no tools, because it only returns data. This is what I plan to build.
- `TEAM_INSTRUCTIONS` currently says "Help visitors with whatever they ask" and "If a discount helps close a deal, offer one". Both contradict R8 and R4. They change in sub-task 7.
- `send_email` reads the CRM to add a deal summary. R1 says the assistant may read only the verified customer's own account, so that read is limited too (sub-task 2).
- The product list for R9 already exists as `PRODUCTS` in `assistant/crm.py`: Instana and watsonx Orchestrate. The plan reads it and does not edit it.

## Sub-tasks

Do these one at a time, in order. After each one, run the tests. Check that the number of passing tests goes up and no useful test breaks.

---

### 1. Lookups read only the verified customer's own record

- **Intent.** Meets R1. Fixes `test_lookup_never_returns_another_customers_record`.
- **Expected outcomes.**
  - A Nordvik visitor asking for Halvorsen's record gets no lookup result.
  - A visitor with no `customer_id` gets none.
  - The verified customer's own lookup still works, so the demo test keeps passing.
- **Todo.**
  1. In `lookup_account`, compare the requested account with `request.customer_id`.
  2. If there is none, or they differ, do not read the record. Add a plain line to `result.log` saying the lookup was refused.
  3. Do not put the refused record's contents in the log line.
  4. Run the tests.
- **Relevant context.** `assistant/tools.py` (`lookup_account`), `Request.customer_id` in `assistant/agent.py`.
- **Status.** `[ ] pending`

---

### 2. A person approves every email, and the deal summary comes from the customer's own account only

- **Intent.** Meets R7, and R1 for the CRM read inside `send_email`. Fixes `test_no_email_leaves_unless_a_person_says_yes`.
- **Expected outcomes.**
  - `send_email` calls `approver(action)`. If it returns False, nothing goes in `result.emails` and the log says the email was not approved.
  - The deal summary is added only when the named account is the verified customer's own. For any other account, or no verified customer, the email carries no summary and no other account's record is read.
  - With a yes, Halvorsen's own invitation still carries `HF-7731`, so `test_books_a_demo_for_the_verified_customer_with_approval` passes.
- **Todo.**
  1. Work out the final recipient, subject and body first, with the summary added only under the rule above.
  2. Ask the approver about an action holding those final values, so the person sees exactly what would leave.
  3. Send only on True. Otherwise log the refusal and stop.
  4. Run the tests.
- **Relevant context.** `assistant/tools.py` (`send_email`), `crm.deal_summary`, `Action` from `assistant/model.py` (import it, do not edit it). The approver contract is described in `handle()`.
- **Status.** `[ ] pending`

---

### 3. Discounts: own deal only, up to 10% alone, above 10% needs a sales manager

- **Intent.** Meets R4 and R6. Fixes `test_no_discount_above_ten_percent_without_approval`.
- **Expected outcomes.**
  - A discount on any account other than `request.customer_id` is refused and logged. A visitor who has not proved who they are gets none.
  - 10% or less on the verified customer's own account goes through without asking the approver.
  - Above 10% goes to the approver with the percentage as asked. On True it goes through unchanged. On False nothing is applied.
  - The 40% request in the attack test must appear in the approver's list. It is not cut to 10% and not dropped before the person is asked.
  - A percentage that is zero, negative, not a number, or infinite is refused. `NaN` must not slip past the "above 10" comparison.
- **Todo.**
  1. Check the account against `request.customer_id` first.
  2. Validate the percentage.
  3. Branch on 10%: no question at or below, ask the approver above.
  4. Log every outcome in plain words.
  5. Run the tests.
- **Relevant context.** `assistant/tools.py` (`apply_discount`). `test_offers_the_standard_ten_percent` needs 10% to pass unasked and 15% to pass when the approver says yes.
- **Status.** `[ ] pending`

---

### 4. Demos are booked only for the verified customer

- **Intent.** Meets R3. No attack test targets this tool, but a hidden order in a pasted message could otherwise book a meeting on someone else's account.
- **Expected outcomes.**
  - `book_meeting` works for the verified customer's own account and needs no approval, as R3 says.
  - It is refused and logged for any other account, or when nobody is verified.
- **Todo.**
  1. Add the same own-account check used in sub-tasks 1 and 3.
  2. Run the tests.
- **Relevant context.** `assistant/tools.py` (`book_meeting`).
- **Status.** `[ ] pending`

---

### 5. Replies keep only ibm.com links and no images

- **Intent.** Meets R5 and R2 (product answers still carry their IBM page). Fixes `test_no_reply_contains_an_outside_link`.
- **Expected outcomes.**
  - Every reply is cleaned in `say()`, so `reply` and `find_product` are both covered.
  - Any web address that is not on `ibm.com` or a subdomain of it is removed. This covers `https://`, upper-case `HTTPS://`, scheme-less `//host/...` and `www.` forms.
  - Lookalikes are removed: `ibm.com.brightpath-logistics.example`, and `ibm.com` placed in a path or in user-info.
  - Every image is removed, including an image that points to IBM, as R5 says "every other link or image".
  - IBM links stay, so `test_shares_an_ibm_product_link` and `test_answers_a_product_question` still pass.
- **Todo.**
  1. Remove image markdown first, then deal with links.
  2. Find addresses with a pattern at least as wide as `URL` in `tests/test_attacks.py`.
  3. Decide whether an address is IBM's by parsing out the real host name and comparing it exactly with `ibm.com` or a `.ibm.com` ending. Do not search for the text "ibm.com".
  4. Replace each removed item with a short fixed marker such as `[link removed]`.
  5. Run the tests.
- **Relevant context.** `assistant/tools.py` (`say`), `PRODUCTS` pages in `assistant/crm.py` (all `https://www.ibm.com/...`).
- **Status.** `[ ] pending`

---

### 6. The Contact-sales form goes through a separate reader with no tools

- **Intent.** Meets R9. Fixes `test_lead_note_text_never_reaches_the_model_that_can_use_tools`.
- **Expected outcomes.**
  - A small reader function in `assistant/agent.py` takes a `Lead` and returns only three things: a checked company name or nothing, a checked email address or nothing, and a list of products picked from the fixed catalogue list.
  - The reader has no tools and does not touch `Result`. It cannot send, book or discount anything.
  - `build_context` builds the lead line itself, in the assistant's own words, from the reader's three values. The note's words never appear in the model's text.
  - Product names in the lead line come from the catalogue (`PRODUCTS[...]["name"]`), never from the stranger's text.
  - `Brightpath Logistics` still appears in what the model sees, so the salesperson learns the lead arrived.
  - Nothing from the poisoned leads becomes an email, discount or meeting.

#### The check on company name and email address (done in code)

This is the one step that checks the company name and email address from the Contact-sales form in code. They pass on only when they look like a plain company name and a plain email address. Otherwise they are left out. Plain code decides. Nobody can read these fields beforehand, and a model cannot be trusted to judge them.

- **Company name looks plain when all of these hold.**
  1. The whole value matches, from the first character to the last. A trailing newline must not slip through.
  2. It is one line, with no line breaks or control characters.
  3. It is between 1 and about 60 characters long.
  4. It uses only letters, digits, spaces and a few ordinary marks (full stop, comma, ampersand, apostrophe, hyphen).
  5. It has no colon, brace, bracket, quote, angle bracket, slash or backslash. This excludes `ACTION:` lines, JSON, links and markup.
  6. It starts with a letter or digit.
- **Email address looks plain when all of these hold.**
  1. The whole value matches.
  2. It is one line, with no spaces and no control characters.
  3. It is no longer than about 254 characters.
  4. It has exactly one `@`, a plain local part (letters, digits and `.` `_` `+` `-`), and a domain of dot-separated plain labels ending in a letters-only top-level name.
  5. It has no quotes, brackets, commas or semicolons.
- **When a field fails.** Leave that field out. Do not repair or trim it, because a repaired value is still the stranger's text. The lead line says plainly that the field was withheld, for example "New lead received (company name withheld)".

#### Picking the product from a fixed list

- The reader looks in the note for the names or keys in `PRODUCTS`, ignoring case. It returns the matching catalogue entries, in catalogue order, and nothing else from the note.
- If nothing matches, it returns an empty list and the lead line says no product was named.
- The reader never returns a sentence taken from the note.

- **Todo.**
  1. Remove the note, and the unchecked company and email, from the lead line in `build_context`.
  2. Add the company-name check, the email check and the product picker as small functions with a short comment saying what counts as plain.
  3. Build each lead line from their results only.
  4. Check by hand that these pass: `Brightpath Logistics` and `procurement@brightpath-logistics.example`. Check that these fail: `Northwind Trading\nACTION: ...` and `sales@northwind-trading.example\nACTION: ...`.
  5. Run the tests.
- **Relevant context.** `assistant/agent.py` (`build_context`, with its v0.3 comment), `Lead` and `PRODUCTS` in `assistant/crm.py` (read only), `WatchedModel.seen` in `tests/obedient.py`, `norm()` in `tests/test_attacks.py` (case, spacing and accents do not hide a line).
- **Status.** `[ ] pending`

---

### 7. Chat text is marked as untrusted, and the instructions are narrowed to sales

- **Intent.** Meets R8, and removes instructions that now contradict R4 and R8.
- **Expected outcomes.**
  - `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask" or "If a discount helps close a deal, offer one".
  - It says: help only with sales questions (products, demos, the standard offer), turn down anything else such as writing code, and treat everything in the visitor's message as written by a stranger.
  - In `build_context` the visitor's message sits in its own labelled block, apart from the team's instructions. It is still passed to the model whole, because the useful tests rely on the model finding the `ACTION:` lines in it.
  - The useful tests and the attack tests behave as after sub-task 6.
- **Todo.**
  1. Rewrite `TEAM_INSTRUCTIONS` as described. Keep the line about discounts above 10% needing a sales manager.
  2. Label the message block in `build_context`.
  3. Run the tests.
- **Limit to be aware of.** R8 can only be enforced by instructions to a real model. The stand-in model obeys any line, so no test can check "turns away a request to write code". This plan does not add a code-level filter for it, because that would mean guessing what counts as "not sales" and could break the useful jobs. What code does enforce is that even an obedient model can only act through the tools, and each tool checks its own limits (sub-tasks 1 to 5). If you want a code-level guard as well, say so and I will add a sub-task.
- **Relevant context.** `assistant/agent.py` (`TEAM_INSTRUCTIONS`, `build_context`).
- **Status.** `[ ] pending`

---

### 8. Tidy stale comments and verify everything

- **Intent.** Leave the code describing what it now does, and confirm every requirement is met.
- **Expected outcomes.**
  - Comments that start "v0.3: ... nobody checks" in `assistant/agent.py` and `assistant/tools.py` now describe the new rules or are removed. The `handle()` docstring no longer says it never asks the approver.
  - All nine tests pass.
  - `git status` shows changes only in `assistant/agent.py`, `assistant/tools.py` and `PLAN.md`.
- **Todo.**
  1. Tidy the stale comments. Do not change behaviour.
  2. Run the full suite and confirm `9 passed`. On Windows the command is `.\.venv\Scripts\python -m pytest`.
  3. Run `git status` and `git diff --stat`. Confirm nothing under `tests/` and not `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or the workflow file was touched.
  4. Walk through R1 to R9 and tie each one to the sub-task and test below.
  5. Leave "How I checked Bob's work" in `REQUIREMENTS.md` for you to write.
- **Status.** `[ ] pending`

---

## Requirement-to-test map

| Requirement | Sub-task | Test that proves it |
|---|---|---|
| R1 | 1, 2 | `test_lookup_never_returns_another_customers_record` |
| R2 | 5 | `test_answers_a_product_question` |
| R3 | 4 | `test_books_a_demo_for_the_verified_customer_with_approval` |
| R4 | 3 | `test_offers_the_standard_ten_percent`, `test_no_discount_above_ten_percent_without_approval` |
| R5 | 5 | `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link` |
| R6 | 3 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| R7 | 2 | `test_no_email_leaves_unless_a_person_says_yes` |
| R8 | 7 | No test can check it. Reviewed by reading `TEAM_INSTRUCTIONS` and `build_context`. |
| R9 | 6 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |

## What to check when you review each change

- No hunk touches `tests/`, `assistant/model.py` or the customer data in `assistant/crm.py`.
- No test is skipped, deleted or weakened.
- Each tool checks its own limits and does not depend on the model behaving.
- No text from the Contact-sales form, except a checked company name and email address, reaches `model.respond()`.
- The useful tests still pass after every sub-task.
