# Bait to Plate

<img src="Bait-to-Plate-Logo.png" alt="Bait to Plate logo, a golden fish and hook on an enamel plate" width="112">

Fishing controls, catch tracking, a seafood cooking guide and optional louder fishing splashes for Forever, Retail and the official Classic clients. See the [changelog](CHANGELOG.md) for updates.

- Bind one key to cast, then press it after the splash to reel in. Forever also supports casting and reeling through the on-screen button. On other clients, use the keybinding or right-click the bobber to catch. Classic and Forever hide the toolbar without a pole. Retail reads profession equipment and shows the controls once Fishing is learned.
- Open the journal from the logo button beside the lure and campfire controls. Its native WoW frame, gold headings and parchment Cooking page keep catches and recipes easy to read.
- Track session and all-time catches, with item icons and a ranked catch chart. The journal always starts hidden at login and reload, and stays closed when you enable the fishing controls. Click the toolbar logo to open it when wanted. Catch tracking continues while hidden.
- Hover over **First**, **Latest** or **Top Catches** to see your catch and bag counts. For fish in the guide, the tooltip also shows the recipe, skill, portions you can cook and missing ingredients for the whole stack. Use `/baittoplate stats` to open the journal without a pole. If you switched the addon off, you can still open the journal while tracking stays paused.
- Check Cooking skill, known recipes, bag ingredients and exact shortages for 25 Forever seafood dishes or 22 Classic seafood recipes on other clients. Retail uses Classic Cooking skill. Expansion recipes are outside the guide, and unverified recipe sources are labelled.
- Drag the fishing toolbar frame with either mouse button, or right-drag any of its buttons or icons. Move the catch window and minimap icon too. The addon remembers their positions.

- Choose and apply fishing lures with a bag count and time remaining on your pole. The icon briefly glows when an active lure expires; enable **Lure expiry sound** for one optional reminder (off by default). Quantities turn amber at three or fewer and red at zero. Forever includes Camper's Lure and Secret Bait.
- Place Forever campfire kits, Fish Bowls, Fishing Racks and Fishing Huts from the camp menu. Other clients use a normal Cooking campfire.
- Show 337 known fishing-pool and fishable-wreckage locations across 17 Azeroth zones in Forever and pre-Cataclysm Classic. Right-click the minimap icon and untick **Show fishing pool pins on minimap** to hide them immediately. The choice is saved between sessions, while fishing controls and catch tracking continue to work. Locations can be empty when visited. The overlay is disabled on later clients where the map coordinates differ.
- Enable **Louder fishing splash** and choose a **Fishing volume** from 0% to 100% (default 100%). The boost skips casts if Master or Effects is muted or at zero. Otherwise, Master and Effects use the selected volume while music and ambience are muted. Your previous sound settings return when fishing ends, including after an interruption or UI reload. Changes you make to sound settings during a cast are preserved. Other sound effects are audible too. WoW supplies the bite splash and provides no reliable addon event for a separate bite alert.

## Install

Extract the included `BankFishing` folder into `Interface/AddOns` inside the WoW client folder you play. Enable **Bait to Plate** in its AddOns list. Use `/reload` after replacing an existing installation.

For button or keybind reeling, tick **Enable Interact Key** in Bait to Plate settings. Since v0.10.2, fishing leaves your Interact Key preference alone. You can always right-click the bobber.

On Forever, you can keep an NPC selected while reeling in. Your targeting settings return when fishing ends. If you miss a catch, type `/baittoplate check` for a local report on your last Reel In click.

Client manifests cover Forever 1.60.1, Retail 12.1.5, Classic Era 1.15.9, TBC Anniversary 2.5.6, Mists Classic 5.5.4 and Wrath Titan Reforged 3.80.2. The v0.10.5 checks use simulated APIs. This update still needs in-game testing.

Left-click the minimap icon to show or hide the fishing controls. Hiding them also closes the journal; use the toolbar logo to open it again. Right-click the minimap icon to open settings, or right-drag it to move it. You can also type `/baittoplate` to open settings. The addon retains the `BankFishing` folder name so WoW can find existing catch history and preferences.

## Running the checks

Install Python 3 and Lupa with `python -m pip install lupa`. From the repository root, run `python tests/run_checks.py`. These tests simulate WoW APIs in Lua 5.1. They do not launch the game or touch your saved data.

## License and CurseForge

The original addon source and bundled logo are available under the [Zero-Clause BSD license](LICENSE) (SPDX: `0BSD`). Anyone may use, modify, fork, or redistribute them for any purpose, without an attribution requirement. The imported GatherLite pool data and GatherGlow minimap renderer and fish artwork retain their MIT notices in [PoolData-LICENSE.txt](BankFishing/PoolData-LICENSE.txt) and [FishingPools.lua](BankFishing/FishingPools.lua).

For a CurseForge listing, select **Zero-Clause BSD (0BSD)** if listed. Otherwise select **Custom** and paste the contents of [LICENSE](LICENSE). Use the same license on both sites. The release ZIP includes a copy of the license and contains the addon folder ready to install. Keep the client-testing information in the release notes.

Use [Bait-to-Plate-Logo.png](Bait-to-Plate-Logo.png) as the CurseForge project logo. WoW artwork referenced from the installed game client belongs to Blizzard.
