"""Hover real journal rows using the same saved-data fixture as the journal tests."""
from check_cross_client import FLAVORS
from check_journal_stability import load


CHECKS = r'''
function GameTooltip:SetOwner(row) self.owner = row end
function GameTooltip:IsOwned(row) return self.owner == row end
function GameTooltip:Hide() self.owner = nil end
-- Exercise the guide's English names when item information is uncached.
function addon.Compat.Item.GetItemNameByID() return nil end
local function has(text)
    return table.concat(TEST.tooltip, "\n"):find(text, 1, true) ~= nil
end
local function hover(row)
    assert(row:IsVisible())
    row.scripts.OnEnter(row)
    assert(GameTooltip:IsOwned(row))
end
local function catch(id, name, count)
    TEST.fishingLoot = true
    TEST.loot = {{"|Hitem:"..id.."|h["..name.."]|h", name, count}}
    Event("LOOT_OPENED")
    Event("LOOT_SLOT_CLEARED", 1)
    Event("LOOT_CLOSED")
end

OpenJournal("Session")
local first, latest = FindText("First").parent, FindText("Latest").parent
latest.scripts.OnEnter(latest)
assert(not GameTooltip.owner, "No tooltip for empty lines")
TEST.bag[21071], TEST.bag[2678] = 8, 5
TEST.known[25704] = true
catch(21071, "Raw Sagefish", 11)
catch(21071, "Raw Sagefish", 1)
local top = FindText("Raw Sagefish").parent
local spices = TEST_INTERFACE < 40000
for _, row in ipairs({first, latest, top}) do
    hover(row)
    assert(TEST.tooltip[1] == "Raw Sagefish" and has("Caught this session | 12") and has("In bags | 8"))
    assert(has("Smoked Sagefish") and has("Cooking 80 | Learned") and not has("Where to get"))
    assert(has("Can cook now | "..(spices and 5 or 8)))
    assert(has("For all 8 | 3 more Mild Spices") == spices)
    row.scripts.OnLeave(row)
    assert(not GameTooltip.owner)
end

hover(top)
TEST.bag[2678] = 8
Event("BAG_UPDATE_DELAYED")
assert(has("Can cook now | 8") and not has("Mild Spices"))
TEST.bag[21071] = 0
Event("BAG_UPDATE_DELAYED")
assert(has("In bags | 0") and has("Can cook now | 0") and not has("For all"))
OpenJournal("All-Time")
assert(has("Caught all-time | 32") and not has("Caught this session"))
OpenJournal("Session")
assert(has("Caught this session | 12"))
catch(12345, "Old Boot", 13)
assert(TEST.tooltip[1] == "Old Boot" and has("Caught this session | 13") and #TEST.tooltip == 3)
assert(not has("Cooking"), "Unlisted catches should only show their counts")
local stats = FindText("Catch journal & cooking guide").parent
top.scripts.OnDragStart(top)
assert(stats.moving and not GameTooltip.owner)
top.scripts.OnDragStop(top)
assert(not stats.moving and db.ui.statsWindow)

TEST.bag[13756], TEST.bag[2692] = 4, 5
catch(13756, "Raw Summer Bass", 1)
hover(latest)
assert(has("Open Cooking to check") and not has("Recipe missing") and not has("Can cook now"))
local known = db.cookingKnown["Player-0-Smoke"]
known.checked = true
Event("BAG_UPDATE_DELAYED")
assert(has("Check recipe list") and not has("Open Cooking to check"))
known[18242] = false
Event("BAG_UPDATE_DELAYED")
assert(has("Recipe missing") and not has("Can cook now"))
TEST.bag[13943] = 1
Event("BAG_UPDATE_DELAYED")
assert(has("Recipe in bags"))
Event("NEW_RECIPE_LEARNED", 18242)
assert(has("Cooking 240 | Learned") and has("Can cook now | "..(spices and 2 or 4)))
assert(has("3 more Hot Spices") == spices)
local skill = addon.Compat.GetCookingSkill
addon.Compat.GetCookingSkill = function() return 79, 300 end
Event("SKILL_LINES_CHANGED")
assert(has("Needs Cooking 240") and not has("Can cook now"))
addon.Compat.GetCookingSkill = function() return nil, nil end
Event("SKILL_LINES_CHANGED")
assert(not has("Can cook now") and not has("untrained"))
addon.Compat.GetCookingSkill = skill

TEST.bag[13893], TEST.bag[2692], TEST.bag[3713] = 4, 3, 2
TEST.known[18246] = true
catch(13893, "Large Raw Mightfish", 1)
assert(has("Mightfish Steak") and has("Iron Oven") == addon.Compat.isForever)
assert(has("1 more Hot Spices") == spices and has("2 more Soothing Spices") == spices)
assert(has("Can cook now | "..(spices and 2 or 4)))
catch(251524, "Whimsyfin", 1)
assert(has("Savory Whimsyfin Delight") == addon.Compat.isForever)
GameTooltip:SetOwner(Minimap)
GameTooltip:SetText("Another tooltip")
Event("BAG_UPDATE_DELAYED")
latest.scripts.OnLeave(latest)
assert(GameTooltip:IsOwned(Minimap) and TEST.tooltip[1] == "Another tooltip")
hover(first)
OpenJournal("Cooking")
assert(not GameTooltip.owner)
OpenJournal("Session")
hover(first)
addon.ShowCatchStats(false)
assert(not GameTooltip.owner)
'''


if __name__ == "__main__":
    for flavor in FLAVORS:
        lua = load(flavor, {"items": {"21071": {"name": "Raw Sagefish", "total": 20}}})
        lua.execute(CHECKS)
        print("Catch tooltip checks passed for", flavor)
