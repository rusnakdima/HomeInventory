#!/usr/bin/env python3
"""inventory_web - the HomeInventory web proof.

Boots com.tcs.homeinventory in web mode against an isolated XDG sandbox and
the Forge hub, then drives the same /api/action door the browser client uses:
personal lots (create -> list -> adjust -> archive), the expiry buckets and an
invite-only household share/unshare with its notice rows. Every check prints
PASS or FAIL and the process exits non-zero when one fails.

Requirements
  * a web-only forge-runner build (the dioxus GUI build wins over web when
    both features are compiled in):
        scripts/build.sh cargo build -p forge-runner --no-default-features --features web
  * the Forge hub reachable (default mongodb://127.0.0.1:27018/)
  * the com.tcs.homeinventory content in the hub's release channel
  * python3 (stdlib only)

Usage
  python3 tests/inventory_web.py [all|lots|expiry|households] [--keep]

Environment
  FORGE_WORKSPACE      workspace root (default: nearest parent with scripts/build.sh)
  FORGE_RUNNER_BIN     web-only forge-runner binary (default: the shared target)
  FORGE_HUB_URI        hub address (default mongodb://127.0.0.1:27018/)
  FORGE_WEB_PORT       fixed loopback port (default: a free one)
  FORGE_KEEP_SANDBOX=1 keep the sandbox and the server log after the run
"""

import datetime
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

BUNDLE = "com.tcs.homeinventory"
DEFAULT_HUB = "mongodb://127.0.0.1:27018/"
BOOT_TIMEOUT = 180


# ---------------------------------------------------------------------------
# Locating the pieces
# ---------------------------------------------------------------------------
def workspace_root():
    env = os.environ.get("FORGE_WORKSPACE")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.abspath(__file__))
    cur = here
    while True:
        if os.path.isfile(os.path.join(cur, "scripts", "build.sh")) and os.path.isdir(
            os.path.join(cur, "runner")
        ):
            return cur
        nxt = os.path.dirname(cur)
        if nxt == cur:
            break
        cur = nxt
    return None


def target_dir():
    for key in ("FORGE_CARGO_TARGET_DIR", "CARGO_TARGET_DIR"):
        if os.environ.get(key):
            return os.environ[key]
    return "/var/tmp/forge-cargo-target"


def runner_binary():
    """The first web-only forge-runner build, or an error explaining how."""
    workspace = workspace_root()
    candidates = [
        os.environ.get("FORGE_RUNNER_BIN"),
        os.path.join(workspace, "target", "debug", "forge-runner") if workspace else None,
        os.path.join(target_dir(), "debug", "forge-runner"),
    ]
    for path in candidates:
        if not path or not os.path.isfile(path):
            continue
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=60)
        line = (out.stdout or "").strip()
        if "features=web" in line:
            return path
        if "features=" in line:
            continue  # a GUI build (or GUI+web): it serves the dioxus shell, not web
    return None


def free_port():
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
    finally:
        sock.close()


def sandbox_parent():
    preferred = "/tmp/opencode"
    if os.path.isdir(preferred) and os.access(preferred, os.W_OK):
        return preferred
    return None


# ---------------------------------------------------------------------------
# The booted app
# ---------------------------------------------------------------------------
class App:
    def __init__(self, runner):
        self.sandbox = tempfile.mkdtemp(prefix="homeinv-web-", dir=sandbox_parent())
        for sub in ("home", "data", "config", "cache", "tmp"):
            os.makedirs(os.path.join(self.sandbox, sub), exist_ok=True)
        self.port = int(os.environ.get("FORGE_WEB_PORT") or 0) or free_port()
        self.base = "http://127.0.0.1:%d" % self.port
        self.log_path = os.path.join(self.sandbox, "boot.log")
        self.log = open(self.log_path, "wb")
        self.proc = subprocess.Popen(
            [runner, "--backend", "web", BUNDLE],
            stdout=self.log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            env=self.env(),
            start_new_session=True,
        )
        self.wait_ready()

    def env(self):
        return {
            "HOME": os.path.join(self.sandbox, "home"),
            "XDG_DATA_HOME": os.path.join(self.sandbox, "data"),
            "XDG_CONFIG_HOME": os.path.join(self.sandbox, "config"),
            "XDG_CACHE_HOME": os.path.join(self.sandbox, "cache"),
            "TMPDIR": os.path.join(self.sandbox, "tmp"),
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "FORGE_HUB_URI": os.environ.get("FORGE_HUB_URI", DEFAULT_HUB),
            "FORGE_CHANNEL": "release",
            "FORGE_WEB_PORT": str(self.port),
        }

    def tail(self, n=30):
        self.log.flush()
        with open(self.log_path, "rb") as handle:
            lines = handle.read().decode(errors="replace").splitlines()
        return "\n".join(lines[-n:])

    def wait_ready(self):
        deadline = time.time() + BOOT_TIMEOUT
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("forge-runner exited during boot:\n" + self.tail())
            try:
                with urllib.request.urlopen(self.base + "/ui/", timeout=5) as response:
                    if response.status == 200:
                        return
            except Exception:
                time.sleep(0.5)
        raise RuntimeError("forge-runner did not answer in %ss:\n%s" % (BOOT_TIMEOUT, self.tail()))

    def post(self, path, body):
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode(),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, json.loads(response.read().decode())
        except urllib.error.HTTPError as error:
            raw = error.read().decode()
            try:
                return error.code, json.loads(raw)
            except ValueError:
                return error.code, raw

    def action(self, chain, payload=None, route="/"):
        return self.post("/api/action", {"route": route, "chain": chain, "payload": payload or {}})

    def stop(self, keep):
        try:
            os.killpg(os.getpgid(self.proc.pid), 15)
            self.proc.wait(timeout=30)
        except Exception:
            try:
                os.killpg(os.getpgid(self.proc.pid), 9)
            except Exception:
                pass
        self.log.close()
        if keep:
            print("sandbox kept: %s (server log: %s)" % (self.sandbox, self.log_path))
        else:
            shutil.rmtree(self.sandbox, ignore_errors=True)


# ---------------------------------------------------------------------------
# Reading a projection
# ---------------------------------------------------------------------------
def walk(node):
    if isinstance(node, dict):
        yield node
        for child in node.get("children") or []:
            yield from walk(child)
    elif isinstance(node, list):
        for child in node:
            yield from walk(child)


def nodes(projection, prefix=""):
    return [n for n in walk(projection.get("nodes") or []) if n.get("id", "").startswith(prefix)]


def texts(projection):
    return set(
        value
        for node in walk(projection.get("nodes") or [])
        for value in (node.get("props") or {}).values()
        if isinstance(value, str) and value
    )


def messages(projection, known):
    return [text for text in texts(projection) if text in known]


def rows_with(projection, prefix):
    """Repeated rows carrying filter_fields (the record the projection bound)."""
    rows = []
    for node in nodes(projection, prefix):
        row = (node.get("props") or {}).get("filter_fields")
        if row is not None:
            rows.append(row)
    return rows


def payloads(projection, action):
    out = []
    for node in walk(projection.get("nodes") or []):
        props = node.get("props") or {}
        if props.get("action") == action:
            out.append(props.get("payload"))
    return out


def lot_rows(projection):
    """inventory lot rows paired with the id their Open button carries."""
    cards = rows_with(projection, "lot-row-card-")
    opens = payloads(projection, "ui.navigate")
    ids = [
        p["route"].split("id=", 1)[1]
        for p in opens
        if isinstance(p, dict) and isinstance(p.get("route"), str) and "/lot?id=" in p["route"]
    ]
    return list(zip(cards, ids))


def shared_rows(projection):
    return rows_with(projection, "shared-row-card-")


def bucket(projection, name):
    return [
        (node.get("props") or {}).get("text")
        for node in nodes(projection, "%s-name-" % name)
        if (node.get("props") or {}).get("text")
    ]


def notice_titles(projection):
    return [
        (node.get("props") or {}).get("text")
        for node in nodes(projection, "notice-title-")
        if (node.get("props") or {}).get("text")
    ]


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
class Checks:
    def __init__(self):
        self.passed = 0
        self.failed = []

    def check(self, name, ok, detail=""):
        if ok:
            self.passed += 1
            print("PASS  %s" % name)
        else:
            self.failed.append(name)
            print("FAIL  %s%s" % (name, ("  [%s]" % detail) if detail else ""))
        return ok

    def summary(self):
        total = self.passed + len(self.failed)
        print("\n%d/%d checks passed" % (self.passed, total))
        if self.failed:
            print("failed: %s" % ", ".join(self.failed))
        return 0 if not self.failed else 1


# ---------------------------------------------------------------------------
# The scenarios
# ---------------------------------------------------------------------------
class Session:
    def __init__(self, app, checks):
        self.app = app
        self.checks = checks

    def register(self, email, username):
        status, _ = self.app.action(
            "auth.register",
            {
                "email": email,
                "password": "pass1234",
                "confirm_password": "pass1234",
                "username": username,
            },
        )
        return self.checks.check("register %s" % email, status == 200, "status %s" % status)

    def sign_in(self, email):
        status, _ = self.app.action("auth.login", {"email": email, "password": "pass1234"})
        return self.checks.check("sign in %s" % email, status == 200, "status %s" % status)


def scenario_lots(session):
    app, checks = session.app, session.checks
    known = {
        "Item added to your inventory.",
        "Adjustment recorded.",
        "Item archived. Its history is kept.",
        "Stock cannot go negative.",
        "This item changed since you opened it. Reload and try again.",
        "Item not found in your inventory.",
    }

    session.register("alice@test.local", "Alice")
    session.sign_in("alice@test.local")

    status, body = app.action("lot.create", {"name": "Milk", "quantity": "1", "unit": "L", "kind": "food"})
    checks.check("create Milk lot 1", status == 200 and "Item added to your inventory." in messages(body, known))

    status, body = app.action("lot.create", {"name": "Milk", "quantity": "2", "unit": "L", "kind": "food"})
    checks.check("create Milk lot 2", status == 200 and "Item added to your inventory." in messages(body, known))
    milk_ids = [lot_id for lot, lot_id in lot_rows(body) if lot.get("name") == "Milk"]
    checks.check("two Milk lots have distinct ids", len(milk_ids) == 2 and len(set(milk_ids)) == 2, str(milk_ids))

    status, body = app.action("lot.create", {"name": "Hammer", "quantity": "1", "unit": "pcs", "kind": "household"})
    hammer = next((lot for lot, _id in lot_rows(body) if lot.get("name") == "Hammer"), None)
    checks.check(
        "undated tool keeps a null expiry",
        status == 200 and hammer is not None and hammer.get("expires_on") in (None, ""),
        str(hammer and hammer.get("expires_on")),
    )

    status, body = app.action("lot.create", {"name": "Flour", "quantity": "0.5", "unit": "kg", "kind": "food"})
    flour = next((lot for lot, _id in lot_rows(body) if lot.get("name") == "Flour"), None)
    checks.check(
        "fractional 0.5 kg is stored as given",
        status == 200 and flour is not None and flour.get("quantity") == "0.5" and flour.get("unit") == "kg",
        str(flour),
    )

    status, body = app.action("lot.list")
    checks.check("lot.list shows the four active lots", status == 200 and len(rows_with(body, "lot-row-card-")) == 4)

    # adjust: revision 1 -> 2, quantity 1 -> 3 (the first Milk lot)
    milk_one_id = next(lot_id for lot, lot_id in lot_rows(body) if lot.get("name") == "Milk")
    status, body = app.action(
        "lot.adjust", {"lot_id": milk_one_id, "new_quantity": "3", "revision": "1", "reason": "use"}
    )
    adjusted = next((lot for lot, lot_id in lot_rows(body) if lot_id == milk_one_id), None)
    checks.check(
        "adjust records quantity 3 at revision 2",
        status == 200
        and "Adjustment recorded." in messages(body, known)
        and adjusted is not None
        and adjusted.get("quantity") == "3"
        and str(adjusted.get("revision")) == "2",
        str(adjusted),
    )

    status, body = app.action("lot.adjust", {"lot_id": milk_one_id, "new_quantity": "4", "revision": "1"})
    checks.check(
        "stale revision is refused",
        status == 200 and "This item changed since you opened it. Reload and try again." in messages(body, known),
    )

    status, body = app.action("lot.adjust", {"lot_id": milk_one_id, "new_quantity": "-1", "revision": "2"})
    checks.check(
        "negative adjustment is refused",
        status == 200 and "Stock cannot go negative." in messages(body, known),
    )

    status, body = app.action("lot.archive", {"lot_id": milk_one_id, "revision": "2"})
    checks.check(
        "archive keeps history and leaves the active list",
        status == 200
        and "Item archived. Its history is kept." in messages(body, known)
        and all(lot_id != milk_one_id for _lot, lot_id in lot_rows(body)),
    )

    status, body = app.action("lot.adjust", {"lot_id": milk_one_id, "new_quantity": "5", "revision": "3"})
    checks.check(
        "archived lot is no longer adjustable",
        status == 200 and "Item not found in your inventory." in messages(body, known),
    )
    return {"milk_one_id": milk_one_id, "milk_ids": milk_ids}


def scenario_expiry(session):
    app, checks = session.app, session.checks
    session.sign_in("alice@test.local")
    today = datetime.date.today()
    wanted = {}
    for label, delta in (("Yest", -1), ("Today", 0), ("Plus1", 1), ("Plus7", 7), ("Plus8", 8)):
        date = (today + datetime.timedelta(days=delta)).isoformat()
        wanted["Exp" + label] = date
        status, _ = app.action(
            "lot.create", {"name": "Exp" + label, "quantity": "1", "unit": "pcs", "expires_on": date}
        )
        checks.check("create dated lot Exp%s (%s)" % (label, date), status == 200)
    status, _ = app.action("lot.create", {"name": "NoDate", "quantity": "1", "unit": "pcs"})
    checks.check("create undated lot NoDate", status == 200)

    status, body = app.action("reminder.list", route="/expiring")
    expired, today_bucket, later, undated = (
        bucket(body, "expired"),
        bucket(body, "today"),
        bucket(body, "later"),
        bucket(body, "undated"),
    )
    checks.check(
        "expired bucket holds yesterday",
        status == 200 and expired == ["ExpYest"],
        str(expired),
    )
    checks.check("today bucket holds today", today_bucket == ["ExpToday"], str(today_bucket))
    checks.check(
        "later bucket holds +1, +7 and +8",
        later == ["ExpPlus1", "ExpPlus7", "ExpPlus8"],
        str(later),
    )
    checks.check(
        "undated bucket holds the undated lots only",
        "NoDate" in undated and not any(name.startswith("Exp") for name in undated),
        str(undated),
    )

    # Archiving a dated lot takes it out of its bucket. The expiring rows do
    # not carry ids, so ExpPlus8's id is read from lot.list.
    status, listing = app.action("lot.list")
    exp8 = next((lot for lot, _id in lot_rows(listing) if lot.get("name") == "ExpPlus8"), None)
    exp8_id = next((lot_id for lot, lot_id in lot_rows(listing) if lot.get("name") == "ExpPlus8"), None)
    checks.check("ExpPlus8 is listed with an id", exp8 is not None and exp8_id is not None)
    if exp8_id:
        status, _ = app.action(
            "lot.archive", {"lot_id": exp8_id, "revision": str(exp8.get("revision"))}
        )
        status, body = app.action("reminder.list", route="/expiring")
        checks.check(
            "archived dated lot leaves the later bucket",
            status == 200 and "ExpPlus8" not in bucket(body, "later"),
            str(bucket(body, "later")),
        )


def scenario_households(session):
    app, checks = session.app, session.checks
    known = {
        "Household created.",
        "Invitation recorded. If an account matches that email, it will see it under Households.",
        "You joined the household.",
        "Shared with the household's members.",
        "Sharing stopped; copies and pending notices were revoked.",
        "Only the household owner can unshare items.",
        "Item not found in your inventory.",
    }
    session.sign_in("alice@test.local")

    status, body = app.action("household.create", {"name": "Home"}, route="/households")
    household = next((p for p in payloads(body, "household.select") if p), None)
    checks.check("household created and listed", status == 200 and household is not None)
    household_id = household["id"]

    status, body = app.action(
        "household.invite",
        {"household_id": household_id, "invitee_email": "bob@test.local"},
        route="/households",
    )
    checks.check(
        "invitation recorded",
        status == 200 and "Only the household owner can invite." not in texts(body),
    )

    session.register("bob@test.local", "Bob")
    session.sign_in("bob@test.local")
    status, body = app.action("household.my_invites", route="/households")
    accept = next((p for p in payloads(body, "household.accept") if p), None)
    checks.check("Bob sees the invitation", status == 200 and accept is not None)

    status, body = app.action("household.accept", {"invitation_id": accept["invitation_id"]}, route="/households")
    checks.check("Bob accepts the invitation", status == 200 and "You joined the household." in messages(body, known))

    # Alice shares her second Milk lot with the household.
    session.sign_in("alice@test.local")
    status, listing = app.action("lot.list")
    milk = next((lot for lot, _id in lot_rows(listing) if lot.get("name") == "Milk"), None)
    milk_id = next((lot_id for lot, lot_id in lot_rows(listing) if lot.get("name") == "Milk"), None)
    checks.check("Alice still owns an active Milk lot to share", milk is not None and milk_id is not None)

    status, body = app.action(
        "household.share", {"household_id": household_id, "lot_id": milk_id}, route="/households"
    )
    checks.check(
        "Alice shares the lot",
        status == 200 and "Shared with the household's members." in messages(body, known),
    )

    status, inbox = app.action("notice.list", route="/inbox")
    checks.check(
        "the owner gets no share notice for their own lot",
        status == 200 and "Shared item" not in notice_titles(inbox),
        str(notice_titles(inbox)),
    )

    # Bob: the member's own pull materializes the read-only copy + notice.
    session.sign_in("bob@test.local")
    status, body = app.action("lot.list")
    checks.check(
        "Bob sees the shared copy after refresh",
        status == 200 and any(row.get("name") == "Milk" for row in shared_rows(body)),
        str([row.get("name") for row in shared_rows(body)]),
    )
    status, inbox = app.action("notice.list", route="/inbox")
    checks.check(
        "Bob receives the share notice",
        status == 200 and "Shared item" in notice_titles(inbox),
        str(notice_titles(inbox)),
    )

    status, body = app.action("lot.adjust", {"lot_id": milk_id, "new_quantity": "9", "revision": "1"})
    checks.check(
        "Bob cannot change Alice's lot",
        status == 200 and "Item not found in your inventory." in messages(body, known),
    )
    status, body = app.action(
        "household.unshare",
        {"household_id": household_id, "lot_id": milk_id, "confirm": "yes"},
        route="/households",
    )
    checks.check(
        "Bob cannot unshare as a member",
        status == 200 and "Only the household owner can unshare items." in messages(body, known),
    )

    # Alice revokes the share; Bob's next refresh retires the copy and notice.
    session.sign_in("alice@test.local")
    status, body = app.action(
        "household.unshare",
        {"household_id": household_id, "lot_id": milk_id, "confirm": "yes"},
        route="/households",
    )
    checks.check(
        "Alice unshares the lot",
        status == 200 and "Sharing stopped; copies and pending notices were revoked." in messages(body, known),
    )

    session.sign_in("bob@test.local")
    status, body = app.action("lot.list")
    checks.check(
        "Bob's shared copy is revoked",
        status == 200 and not any(row.get("name") == "Milk" for row in shared_rows(body)),
        str([row.get("name") for row in shared_rows(body)]),
    )
    status, inbox = app.action("notice.list", route="/inbox")
    titles = notice_titles(inbox)
    checks.check(
        "Bob's share notice is replaced by a sharing-stopped notice",
        status == 200 and "Shared item" not in titles and "Sharing stopped" in titles,
        str(titles),
    )


SCENARIOS = {"lots": scenario_lots, "expiry": scenario_expiry, "households": scenario_households}


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = {a for a in argv if a.startswith("--")}
    which = args[0] if args else "all"
    if which not in ("all", *SCENARIOS):
        print(__doc__)
        return 2
    keep = "--keep" in flags or os.environ.get("FORGE_KEEP_SANDBOX") == "1"

    runner = runner_binary()
    if runner is None:
        print(
            "FAIL  no web-only forge-runner build found.\n"
            "Build one with:\n"
            "  scripts/build.sh cargo build -p forge-runner --no-default-features --features web\n"
            "then re-run (or point FORGE_RUNNER_BIN at it)."
        )
        return 2
    print("runner: %s" % runner)
    print("hub:    %s" % os.environ.get("FORGE_HUB_URI", DEFAULT_HUB))

    checks = Checks()
    try:
        app = App(runner)
    except Exception as error:
        print("FAIL  boot: %s" % error)
        return 1
    print("booted: %s (sandbox %s)\n" % (app.base, app.sandbox))
    try:
        with urllib.request.urlopen(app.base + "/ui/", timeout=10) as response:
            checks.check("web server answers /ui/", response.status == 200)
        status, _ = app.action("lot.list")
        checks.check("lot.list is refused before sign-in", status == 401, "status %s" % status)

        session = Session(app, checks)
        selected = SCENARIOS if which == "all" else {which: SCENARIOS[which]}
        for name, scenario in selected.items():
            print("\n-- %s" % name)
            scenario(session)
    finally:
        code = checks.summary()
        app.stop(keep)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
