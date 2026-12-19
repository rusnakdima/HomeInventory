# Home Inventory

Know what is in the house, where it is and what needs using next - with shared
households and expiry reminders.

Bundle id: `com.tcs.homeinventory` · Platforms: desktop (Linux, macOS, Windows)
and an optional server-rendered web mode.

HomeInventory is a Forge thin shell: the `homeinventory` crate only boots the
bundle (`forge::start("com.tcs.homeinventory")`), and every screen, model and
chain is JSON content in `schemas_db/homeinventory/`, read through `nosql_orm`.
Sign-in is required.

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
- Light "forest" palette in the one Forge design system, `app-shell` layout.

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
