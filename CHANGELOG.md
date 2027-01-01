# Changelog

## v0.10.5 (1 January 2027)

- Fixed Reel In and boosted sound sticking after a cast ends or combat starts. The fishing key now respects your Interact Key setting.
- Louder fishing splash respects muted sound and zero volume. The addon also restores previous temporary targeting settings.
- Open the journal with `/baittoplate stats` even when the fishing bar is switched off. Catch names refresh and guild recipe lists no longer count as your own.
- Reapply a lure as soon as it expires. Improved pool pin loading, square minimap alignment and campfire guidance.

Checked across seven simulated client profiles. This update still needs in-game testing.

## v0.10.4 (21 December 2026)

- Hover over First, Latest or Top Catches on the Session or All-Time tab to see how many you've caught and how many are in your bags.
- For fish in the Cooking guide, the tooltip shows the dish, required skill, recipe status, how many you can cook now and what you still need for the whole stack.
- No pole equipped? Type `/baittoplate stats` to open the journal.

Tested in-game on WoW Forever. Other clients passed simulated checks.

## v0.10.3 (19 December 2026)

- Fixed a false out-of-range warning in WoW Forever when an NPC was selected. You can keep the NPC selected while reeling in. Your targeting settings return when fishing ends.
- Reel In now explains when WoW is targeting something else or the bobber is out of range. Type `/baittoplate check` to see what happened on your last Reel In click.
- Fixed a delay switching to Reel In when WoW reports a cast late or you enable Interact Key during a cast.

The targeting fix was tested in-game on Forever. Other clients passed simulated checks.

## v0.10.2 (13 December 2026)

- Fixed a case where a bag change could make the lure or camp button use a different item from the one shown. A brief gap in lure timing data now keeps the timer and application check in sync.
- Improved recovery of incomplete catch history and preferences. Catches with late item links can now be counted when looted.
- Fixed Reel In lingering when a movement key overlaps a modified shortcut. Fishing no longer switches on WoW's Interact Key. Enable it in settings to reel in through the addon, or right-click the bobber.
- Available fishing pools stay visible while missing map data loads. Only unresolved points are retried. The minimap icon follows the rim when the map is resized.
- Cooking now refreshes learned recipes and open tooltips correctly. A collapsed Classic skill list no longer automatically marks Cooking as untrained.
- The splash boost rolls back incomplete sound changes and retries failed restores without overwriting manual edits.

## v0.10.1 (12 December 2026)

- Clarified the existing pool-pin setting as "Show fishing pool pins on minimap". Untick it to hide the addon's pins immediately; the saved choice leaves fishing controls and catch tracking available.

## v0.10.0 (30 November 2026)

- Restyled the journal and fishing toolbar with native WoW frames, warm gold accents and familiar item slots to fit Forever's UI.
- Kept the toolbar frame snug around its buttons, with the lure timer just below it.
- Drag the toolbar frame with either mouse button, or right-drag any toolbar button or icon, to move the whole bar. Its position is saved.
- Safely finishes saving a drag after combat if combat begins before you release the window.
- The journal always starts closed after login, /reload or enabling the fishing controls. Open it with the toolbar logo when wanted. Removed the old startup option; catches continue tracking while hidden.
- Added a logo button beside the lure and campfire controls. Click it to show or hide the catch journal and Cooking guide.
- Improved spacing for catch totals, first/latest catches and the ranked catch list. Cooking now has a parchment page with clearer recipe rows and status colours.
- Existing catch history, settings and saved window positions are retained.

## v0.9.9 (25 November 2026)

- The lure icon briefly glows when an observed active lure expires. Login, hidden controls and rod swaps do not trigger expiry reminders.
- Added an optional saved Lure expiry sound setting, off by default, that plays once per expiry.
- The selected lure's bag count turns amber at 1-3 remaining and red at zero. Applying a lure still requires a click.

Settings

- Right-click the minimap icon and enable Lure expiry sound for one short reminder when your active lure expires. It is off by default. The icon still glows with this setting off.
- Louder fishing splash is a separate setting for the game's bite splash. Its saved Fishing volume slider runs from 0% to 100%, defaulting to 100%. While fishing, Master and Effects use that volume and music and ambience are muted. Previous sound settings return when fishing ends or is interrupted, combat begins, the addon switches off, or you log out or reload. Manual sound changes made during fishing are preserved, and other sound effects remain audible.

## v0.9.8 (21 November 2026)

- Added 337 known fishing-pool and fishable-wreckage locations across 17 Azeroth zones. Use Show fishing pools in settings. Pins appear while a rod is equipped. Locations may be empty, and Zephras Isle has no included pins.
- Added optional Louder fishing splash with a saved Fishing volume slider from 0% to 100%, defaulting to 100%. Master and Effects use the selected volume while music and ambience are muted. Previous sound settings return after fishing, interruption, combat, switching the addon off, logout or reload. Manual sound changes made during a cast are preserved. The bite splash comes from the game.
- Catch stats now start hidden after login or /reload. Enable Show catch stats at startup to open them automatically. Catch tracking continues while the window is hidden.

Client compatibility

- Added support for Retail, Forever, Classic Era, TBC Anniversary, Mists Classic and Wrath Titan Reforged.
- The settings UI was checked in-game on Forever. Other clients passed simulated API checks and still need in-game testing.
- On Retail and Classic, use the Cast / Reel In keybinding or right-click the bobber to catch. The on-screen button casts.
- Cooking uses 25 Forever recipes or a 22-recipe Classic seafood guide on other clients. Later-client recipe sources may be marked unverified.
- Pool pins cover Forever and pre-Cataclysm Azeroth. Other clients use their normal Cooking campfire.
