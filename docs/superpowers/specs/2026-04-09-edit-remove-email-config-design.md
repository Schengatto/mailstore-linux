# Edit/Remove Email Configuration — Design Spec

**Date:** 2026-04-09
**Status:** Approved

## Goal

Allow users to edit and remove email account configurations after creation.

## Current State

- **Create**: Works via `BrandedAccountWizard`
- **Remove**: Exists but has a bug (`delete_password()` should be `remove_password()`)
- **Edit**: Completely missing — no UI, no database method

## Design

### 1. Database — `update_account()` method

Add `update_account()` to `mailstore/storage/database.py` that updates: `display_name`, `host`, `port`, `use_ssl`, `username`.

Immutable fields (set at creation only): `provider_id`, `kind`.

No schema migration needed — all columns already exist.

### 2. BrandedAccountWizard — Edit Mode

Extend the existing wizard to support edit mode:

- **Constructor**: accepts optional `account` parameter (existing account data) and `password` (from CredentialService)
- **When `account` is provided** (edit mode):
  - Dialog title: "Modifica account" instead of "Configura account"
  - All fields pre-populated with current values
  - Save button text: "Salva" instead of "Crea"
- **On save in edit mode**:
  - IMAP connection test is always re-run (validates new credentials)
  - Calls `update_account()` + `set_password()` instead of `insert_account()`
  - Dialog returns the updated account

### 3. ArchiveEmailPage — Edit Button & Double-Click

- **Edit button**: Added to the actions column in the profiles table, alongside "Sincronizza" and "Rimuovi", with an edit icon
- **Double-click**: Enabled on table rows to open the edit dialog
- **Edit flow** (both triggers):
  1. Retrieve account from DB via `get_account(account_id)`
  2. Retrieve password from `CredentialService` via `get_password(account_id)`
  3. Open `BrandedAccountWizard` in edit mode
  4. On dialog accept: refresh table, emit `accounts_changed`

### 4. Bugfix — Remove Account

Fix `archive_email_page.py`: change `credential_service.delete_password()` → `credential_service.remove_password()`.

## Files Affected

| File | Change |
|------|--------|
| `mailstore/storage/database.py` | Add `update_account()` method |
| `mailstore/ui/dialogs/branded_account_wizard.py` | Add edit mode support |
| `mailstore/ui/pages/archive_email_page.py` | Add edit button, double-click, fix remove bug |
| `tests/unit/test_database.py` | Tests for `update_account()` |
| `tests/unit/test_branded_account_wizard.py` | Tests for edit mode |
| `tests/unit/test_archive_email_page.py` | Tests for edit/remove flows |
