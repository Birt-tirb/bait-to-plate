"""Bait to Plate journal regressions. Uses only in-memory saved data."""

import check_cross_client as smoke


def load(flavor, saved):
    lua = smoke.LuaRuntime()
    env = lua.globals()
    env.TEST_FLAVOR = flavor
    env.TEST_INTERFACE = smoke.FLAVORS[flavor]
    lua.execute(smoke.MOCKS)
    env.BankFishingDB = lua.table_from(saved, recursive=True)
    env.addon = lua.table()
    for filename in smoke.manifest_scripts():
        lua.execute((smoke.ADDON / filename).read_bytes(), "BankFishing", env.addon, name=filename)
    lua.execute('''
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
Event("PLAYER_ENTERING_WORLD")
db = BankFishingDB
function OpenJournal(tab)
    addon.ShowCatchStats(true)
    FindText(tab).scripts.OnClick()
end
''')
    return lua


def check_save(flavor):
    lua = load(flavor, {
        "ui": {"enabled": False, "showFishingPools": False, "lureID": 6530},
        "items": {"6291": {"name": "Smallfish", "total": 75}},
        "cookingKnown": {"Player-0-Smoke": {7751: True}},
    })
    lua.execute('''
assert(db.total == 75 and db.items["6291"].total == 75)
assert(db.ui.enabled == false and db.ui.showFishingPools == false and db.ui.lureID == 6530)
assert(db.cookingKnown["Player-0-Smoke"][7751] and not db.recovery)
local journal = FindText("Catch journal & cooking guide").parent
assert(not journal:IsVisible())
SlashCmdList.BANKFISHING("stats")
assert(journal:IsVisible() and not BankFishingScreenButton:IsVisible() and not db.ui.enabled)
TEST.fishingLoot = true
TEST.loot = {{"|Hitem:6291|h[Smallfish]|h", "Smallfish", 2}}
Event("LOOT_OPENED")
Event("LOOT_SLOT_CLEARED", 1)
Event("LOOT_CLOSED")
assert(db.total == 75 and not BankFishingCastButton.attributes.type, "Journal access leaves fishing off")
SlashCmdList.BANKFISHING("stats")
assert(not journal:IsVisible())
FindText("Toggle Catch Stats").scripts.OnClick()
assert(journal:IsVisible() and not db.ui.enabled)
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(not journal:IsVisible() and db.ui.enabled)
''')
    lua = load(flavor, {
        "total": 90,
        "items": {
            "6291": {"name": "Smallfish"},
            6303: {"name": "Mackerel", "total": "25", "icon": {}},
            "6289": {"total": 50},
            "foo": "bad row",
        },
        "cookingKnown": {"Player-0-Smoke": False, "Other": {7752: True}},
        "first": {"id": 6303, "quantity": "3"},
        "latest": {"quantity": False},
    })
    lua.execute('''
OpenJournal("All-Time")
assert(db.total == 90 and db.items["6303"].total == 25 and not db.items["6303"].icon)
assert(db.first.id == "6303" and db.first.name == "Mackerel" and db.first.quantity == 3)
assert(not db.latest and db.recovery.latest.quantity == false)
assert(db.recovery["item:6291"].name == "Smallfish" and db.recovery["item:foo"] == "bad row")
OpenJournal("Cooking")
assert(type(db.cookingKnown["Player-0-Smoke"]) == "table" and db.cookingKnown.Other[7752])
''')
    lua = load(flavor, smoke.to_python(lua.globals().BankFishingDB))
    lua.execute('''
OpenJournal("All-Time")
assert(db.total == 90 and db.recovery["item:6291"].name == "Smallfish")
TEST.fishingLoot = true
TEST.loot = {{nil, "Smallfish", 2}, {"|Hitem:6303|h[Mackerel]|h", "Mackerel", 1}}
Event("LOOT_READY")
Event("LOOT_OPENED")
TEST.loot[1][1] = "|Hitem:6291|h[Smallfish]|h"
Event("LOOT_SLOT_CHANGED", 1)
assert(db.total == 90, "A late link cannot count before collection")
Event("LOOT_SLOT_CLEARED", 1)
Event("LOOT_SLOT_CHANGED", 1)
Event("LOOT_SLOT_CLEARED", 1)
Event("LOOT_SLOT_CLEARED", 2)
Event("LOOT_CLOSED")
assert(db.total == 93 and db.items["6291"].total == 2 and db.items["6303"].total == 26)
assert(db.latest.id == "6303" and db.first.quantity == 3)
TEST.fishingLoot = false
Event("LOOT_SLOT_CHANGED", 1)
Event("LOOT_SLOT_CLEARED", 1)
assert(db.total == 93)
''')
    lua = load(flavor, {"ui": 42, "items": False, "total": "13", "cookingKnown": "invalid"})
    lua.execute('''
OpenJournal("Cooking")
assert(db.total == 13 and type(db.ui) == "table" and type(db.cookingKnown) == "table")
''')


def check_catch_metadata(flavor):
    lua = load(flavor, {
        "items": {"6291": {"name": "Item #6291", "total": 10}},
        "first": {"id": "6291", "name": "Item #6291", "quantity": 1},
    })
    lua.execute('''
assert(db.items["6291"].name == "Item 6291" and db.first.name == "Item 6291",
    "Reloading retries an old placeholder when the item is cached")
''')
    lua = load(flavor, {
        "items": {"6291": {"name": "Old fish name", "total": 10, "icon": 999}},
        "first": {"id": "6291", "name": "Item #6291", "quantity": 3, "icon": 999},
    })
    lua.execute('''
OpenJournal("All-Time")
TEST.fishingLoot = true
local function catch(name, icon)
    TEST.loot = {{"|Hitem:6291|h[Smallfish]|h", name, 1}}
    function GetLootSlotInfo() return icon, name, 1 end
    Event("LOOT_OPENED")
    Event("LOOT_SLOT_CLEARED", 1)
    Event("LOOT_CLOSED")
end
local fish = "Raw Brilliant Smallfish"
catch(fish, 1234)
catch("", nil)
local row = FindText(fish).parent
assert(row.catch.name == fish and row.catch.total == 12 and row.catch.icon == 1234)
assert(db.total == 12 and db.first.quantity == 3 and db.latest.quantity == 1)
for _, entry in ipairs({db.items["6291"], db.first, db.latest}) do
    assert(entry.name == fish and entry.icon == 1234, "Recover metadata without losing counts")
end
row.scripts.OnEnter(row)
assert(TEST.tooltip[1] == fish)
''')


def check_recipe_ownership(flavor):
    lua = load(flavor, {})
    lua.execute('''
TEST.cookingOpen = true
function IsTradeSkillGuild() return TEST.guild end
function IsTradeSkillGuildMember() return TEST.guildMember end
function GetTradeSkillRecipeLink() return "|Henchant:25704|h[Smoked Sagefish]|h" end
if C_TradeSkillUI then
    C_TradeSkillUI.IsTradeSkillGuild = IsTradeSkillGuild
    C_TradeSkillUI.IsTradeSkillGuildMember = IsTradeSkillGuildMember
    C_TradeSkillUI.GetRecipeInfo = function() return {learned = true} end
end
for _, flag in ipairs({"guild", "guildMember"}) do
    TEST[flag] = true
    Event("TRADE_SKILL_LIST_UPDATE")
    assert(not db.cookingKnown["Player-0-Smoke"][25704], "Ignore guild and guild member recipes")
    TEST[flag] = false
end
Event("TRADE_SKILL_LIST_UPDATE")
assert(db.cookingKnown["Player-0-Smoke"][25704] == true, "The same recipe in a personal list counts")
''')
    if flavor in ("forever", "retail"):
        return
    lua = load(flavor, {"cookingKnown": {
        "Player-0-Smoke": {"checked": True, 25704: True, 7751: True, 7752: True},
        "Other": {"checked": True, 25704: True},
    }})
    lua.execute('''
function IsTradeSkillGuild() return false end
function GetTradeSkillRecipeLink() return "|Henchant:7752|h[Slitherskin Mackerel]|h" end
TEST.bag[21071], TEST.bag[2678], TEST.cookingOpen = 4, 4, true
Event("TRADE_SKILL_SHOW")
OpenJournal("Cooking")
local known = db.cookingKnown["Player-0-Smoke"]
assert(known[7751] == true and known[7752] == true and known[25704] ~= true)
assert(db.cookingKnown.Other[25704] == true, "Only refresh the current character")
local row = FindText("Smoked Sagefish").parent
assert(row.status.text == "Check recipe", "A past guild entry cannot enable cooking")
row.scripts.OnEnter(row)
assert(table.concat(TEST.tooltip, " "):find("Check your Cooking list and filters.", 1, true))
''')
    lua = load(flavor, smoke.to_python(lua.globals().BankFishingDB))
    lua.execute('''
function IsTradeSkillGuild() return false end
TEST.cookingOpen = true
Event("TRADE_SKILL_SHOW")
local known = db.cookingKnown["Player-0-Smoke"]
assert(known[7752] == true and known[25704] ~= true, "Preserve verified recipes across filtered scans")
function GetTradeSkillRecipeLink() return "|Henchant:25704|h[Smoked Sagefish]|h" end
Event("TRADE_SKILL_LIST_UPDATE")
assert(known[25704] == true, "Personal confirmation restores a previously uncertain recipe")
''')


def check_cooking(flavor):
    lua = load(flavor, {"cookingKnown": {"Player-0-Smoke": {7751: False}}})
    lua.execute('''
function GameTooltip:SetOwner(row) self.owner = row end
function GameTooltip:IsOwned(row) return self.owner == row end
function GameTooltip:Hide() self.owner = nil end
OpenJournal("Cooking")
local row = FindText("Brilliant Smallfish").parent
assert(row.status.text == "Can make 4" and db.cookingKnown["Player-0-Smoke"][7751])
row.scripts.OnEnter(row)
TEST.bag[6291], TEST.bag[6303], TEST.bag[6326] = 0, 1, 1
Event("BAG_UPDATE_DELAYED")
assert(row.name.text == "Slitherskin Mackerel" and TEST.tooltip[1] == row.name.text)
assert(row.status.text == "Recipe in bags")
assert(table.concat(TEST.tooltip, " "):find("Recipe in bags", 1, true))
GameTooltip:SetOwner(Minimap)
GameTooltip:SetText("Other tooltip")
TEST.bag[6291] = 1
Event("BAG_UPDATE_DELAYED")
row.scripts.OnLeave(row)
assert(GameTooltip:IsOwned(Minimap) and TEST.tooltip[1] == "Other tooltip")
''')
    if flavor in ("forever", "retail"):
        return
    lua.execute('''
SECONDARY_SKILLS = "Secondary Skills"
function GetSkillLineInfo() return SECONDARY_SKILLS, true, false end
Event("SKILL_LINES_CHANGED")
assert(FindText("Classic Cooking skill unknown") and FindText("Open Cooking").enabled)
TEST.cookingOpen = true
Event("TRADE_SKILL_LIST_UPDATE")
assert(addon.Compat.GetCookingSkill() == 300 and FindText("Open Cooking").enabled)
function IsTradeSkillLinked() return true end
assert(addon.Compat.GetCookingSkill() == nil, "Do not borrow a linked player's rank")
function GetSkillLineInfo() return SECONDARY_SKILLS, true, true end
Event("SKILL_LINES_CHANGED")
assert(addon.Compat.GetCookingSkill() == 0 and not FindText("Open Cooking").enabled)
''')


if __name__ == "__main__":
    for client in smoke.FLAVORS:
        check_save(client)
        check_catch_metadata(client)
        check_recipe_ownership(client)
        check_cooking(client)
        print(f"Journal recovery, late loot, recipe and skill checks passed for {client}")
