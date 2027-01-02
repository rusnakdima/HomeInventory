# Home Inventory

Know what is in the house, where it is and what needs using next - with shared
households and expiry reminders.

Bundle id: `com.tcs.homeinventory` · Default platforms: Linux, Windows, Android (macOS opt-in) · Optional web mode · **0.1.6 candidate** (`forge@d3094dc2`, `forge-ci@28e9b4c`)

HomeInventory requires sign-in. Forge reads versioned screens, models and
workflows from the Schemas database through `nosql_orm`.

## Localizing the candidate

[English](locales/en.json) and [Russian](locales/ru.json) share source labels
as keys. Run `python3 locales/check.py` from this repository. Keep placeholders
in their original order. Use the two checked maps as the HomeInventory manifest’s
`settings.program_data.translations.en` and `.ru` in an isolated rehearsal.
Forge resolves its shared labels first. Editing a file alone leaves installed
clients unchanged.

Check both directions in Settings → Appearance → Language, restart and verify
Inventory, filters, item details, expiry, family and inbox. Keep entered names,
units, locations and QR values unchanged.

## Households in the test build

Pending invitations appear first. The first household you own opens automatically.
Choose another household to see its members. **Add member** sends an invitation.
**Edit** sets a nickname for that household only. Clear it to show just the account
name. **Permissions** changes access and **Remove** asks for confirmation.
Households you joined appear below your own.

An invited member starts with read access to shared products. The owner can
independently allow adding products, editing details, changing quantities and
archiving. Archiving preserves history. A zero quantity requires archive rights
and confirmation as well as quantity access. The owner can remove an active
member. A member can leave their own household. Both actions end access to
shared stock without changing ownership of the products.

The candidate uses a trusted service for shared records in `home-inventory`.
Accounts stay in `Schemas`. Multi-document updates require a transactional
backend. Local replica tests covered stock changes between Linux and Android.
Independent packaged clients still need a production HTTPS session test.

### Live inventory in the development candidate

When Inventory is open, a connected native client checks the current lists
about every three seconds. Only changed results are applied. A filter stays
active, and editing pauses updates until the dialog closes. If another member
saves first, review their version before retrying your edit.

Both devices need access to the same trusted backend. Granting permission
does not upload a device-local inventory. The packaged schema reader only
fetches definitions. On a read failure, the app keeps the last visible list
and retries with increasing delays up to 30 seconds. Check the result of a
failed save before retrying. This feature does not queue offline writes or
run while the operating system suspends the app.

### Expiry reminders

Use Inbox → Sync reminders to check the signed-in user's accessible products
against their selected lead times (7 days, 1 day or today). Manual sync uses
the device's calendar date. Background delivery has not been verified.

## Features

- **Inventory** (`/`) - add lots (name, kind, quantity, unit, location,
  optional QR/product code, expiry date, notes); search by name, location or
  exact QR code; see the lots shared with you; open an item.
- **Item** (`/lot`) - record use, disposal or a correction with a reason, edit
  the lot, archive it and read its stock history. Updates carry the lot
  revision, so a stale form cannot overwrite a newer change.
- **Expiring** (`/expiring`) - expired, due today, later and undated buckets,
  plus reminder settings: thresholds at 7 days / 1 day / on the expiry date, a
  reminder time, an IANA timezone and a mute switch.
- **Households** (`/households`) - create a household, record an invitation for
  an existing account, accept or decline, list members, revoke, share or
  unshare a lot, leave.
- **Inbox** (`/inbox`) - expiry notices with an unread count, mark read, mute
  and a reminder sync.
- Orchard palette in the one Forge design system, `app-shell` layout.

Notifications are an in-app inbox: there is no email or outbound delivery, and
invitations are recorded in the app.

## Install

- [KomiStore](https://komistore.app/) - browse and install the published build.
- GitHub Releases - download the asset for your platform from this repository's
  Releases page.

## Build from source

Home Inventory is a Forge thin shell: it depends on the private `forge` engine
and the `nosql_orm` data layer through relative paths, so both have to be
checked out beside this repository (CI authenticates with the organization's
`FORGE_CHECKOUT_TOKEN`):

```
<workspace>/
├── HomeInventory/   this repository
├── forge/
└── nosql_orm/
```

```bash
cargo run -p homeinventory                                              # desktop window
cargo run -p homeinventory --no-default-features --features web-server   # web mode
```

Or through the universal runner:

```bash
cargo run -p forge-runner -- com.tcs.homeinventory
```

## License

MIT - see [LICENSE](LICENSE).
