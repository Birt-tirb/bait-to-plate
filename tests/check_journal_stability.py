"""Bait to Plate v0.10.2 journal regressions. Uses only in-memory saved data."""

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
        check_cooking(client)
        print(f"Journal recovery, late loot, recipe and skill checks passed for {client}")
