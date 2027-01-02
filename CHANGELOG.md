# Changelog

All notable changes to HomeInventory are documented here.

## [Unreleased] – 0.1.6 candidate

- Aligned `.github/workflows/release.yml` and `ci/pinned-refs.env` to `forge@d3094dc2`, `nosql_orm@151eba67` and `forge-ci@28e9b4c` (preserving `v0.1.0`–`v0.1.5` pins).
- Fixed `packaging/launcher/homeinventory.cmd` so hub-mode executable failures propagate instead of returning `0`.
- Manage members, nicknames and permissions from Households. Pending invitations appear above the member list.
- Keep refresh and sync buttons compact on narrow toolbars. Highlight the active list or card view.
- Restore applied inventory filters and calculate low stock when creating or adjusting personal items.

## [0.1.0] - 2026-12-22

First Forge-era release. HomeInventory is a Forge thin shell
(`forge::start("com.tcs.homeinventory")`) whose content lives in the Forge hub;
this repository carries the crate, the packaging assets and the release wiring.

### Added
- Release caller `.github/workflows/release.yml` for the shared
  `TechCraft-Solutions/forge-ci` pipeline (`@v1.16`, `content_mode: hub`).
- `ci/pinned-refs.env` pinning the forge and nosql_orm engine commits CI builds
  against (both equal to their `origin/master`).
- Linux/macOS and Windows launchers (`packaging/launcher/`) and the desktop
  entry (`packaging/homeinventory.desktop`).

### Changed
- Hub `Schemas` release-channel content walked on 2026-12-22 and fixed:
  23 chains now declare the `$layout` fragment target so their results repaint
  the page; `lot.search` builds its `$or` filter from evaluated paths (text and
  location search worked only for an exact QR code before); `reminder.list`
  exposes `clock_loaded` so the "Press Refresh" hint clears after a refresh;
  the Item page gained a "Refresh item" button that loads the lot list.

## Release checklist

State verified on 2026-12-22:

- `ci/pinned-refs.env` pins pushed commits: forge
  `537308f1b7df0f23fa9b62b7f10fbf9c52adc80d` and nosql_orm
  `35e162fdafd817ddf47feba2ebbdd61f94ca7640`, both equal to their
  `origin/master`.
- `git -C HomeInventory status --short` is clean and
  `git -C HomeInventory log origin/master..HEAD --oneline` is empty.
- `Cargo.toml` is `0.1.0` and there is no release tag yet, so the first tag is
  `v0.1.0` (the tag must match the crate version).
- The hub `Schemas` release channel carries the walked content (HomeInventory
  release manifest, 5 screens, 10 models, 26 workflows). The walk fixed 24
  workflow documents and 3 screens in place; the packaged app pulls them from
  the hub at first run.

Exact commands:

```bash
# 1. Verify the tree is clean and everything is pushed
git -C HomeInventory status --short
git -C HomeInventory log origin/master..HEAD --oneline   # empty
git -C forge log origin/master..HEAD --oneline            # empty
git -C nosql_orm log origin/master..HEAD --oneline        # empty

# 2. Tag the release (Cargo.toml version is 0.1.0; the tag must match)
git -C HomeInventory tag v0.1.0
git -C HomeInventory push origin v0.1.0

# 3. Or rebuild an existing tag manually
gh workflow run release.yml -R rusnakdima/HomeInventory -f tag=v0.1.0
```

- Workflow inputs (`workflow_dispatch`): `tag` - the existing tag to rebuild
  (empty on a tag push).
- Repository secrets read by `.github/workflows/release.yml`:
  `FORGE_CHECKOUT_TOKEN`, `FORGE_HUB_URI`, `FORGE_HUB_DATABASE`,
  `ANDROID_KEY_BASE64`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`;
  optional `DISCORD_BOT_TOKEN`, `DISCORD_WEBHOOK_URL`.
- Hub channel: packages are built with `content_mode: hub`, so the app pulls
  its tree from `FORGE_HUB_URI`/`FORGE_HUB_DATABASE` at the default `release`
  channel on first run.

Missing preconditions (not satisfiable from this workspace):

- The `v0.1.0` tag does not exist yet - this is the first Forge-era tag.
- The repository secrets above must be configured on `rusnakdima/HomeInventory`
  (cannot be verified from here).
- `TechCraft-Solutions/forge-ci/apps.json` has no `homeinventory` entry, so the
  kernel fan-out does not rebuild this app automatically. That file lives in
  the workspace root repository and was not committed from here.
- The production hub must be reachable from the released app at first launch;
  `hub.env` is only staged into the package when the workflow has the
  `FORGE_HUB_URI`/`FORGE_HUB_DATABASE` secrets.
