// forge-thin-shell: the app is JSON; the library boots it.
// Dioxus is the only GUI backend, so this crate only names the bundle.
fn main() {
  forge::start("com.tcs.homeinventory").expect("forge app failed");
}
