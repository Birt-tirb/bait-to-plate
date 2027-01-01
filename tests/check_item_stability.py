"""Check item controls, lure expiry and minimap behavior in Lua 5.1 client mocks."""

from check_cross_client import ADDON, FLAVORS, MOCKS, LuaRuntime, manifest_scripts


SETUP = r'''
-- Keep track of the item under the pointer during bag refreshes.
function GameTooltip:SetOwner(owner) self.owner = owner; TEST.tooltip = {} end
function GameTooltip:IsOwned(owner) return self.owner == owner end
function GameTooltip:Hide() self.owner = nil end
slot = TEST_FLAVOR == "retail" and 28 or 16
TEST.inventory[slot] = TEST_FLAVOR == "retail" and 900001 or 6256
TEST.bag[279981], TEST.bag[279967] = 1, 2
'''

CHECKS = r'''
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
local lure, camp = BankFishingLureButton, BankFishingCampfireButton
local function press(button)
    button.scripts.OnMouseDown(button, "LeftButton")
end
local function release(button, expected)
    button.scripts.PreClick(button, "LeftButton")
    if expected then
        assert(button.attributes.type1 == "macro")
        assert(button.attributes.macrotext1:find("/use item:" .. expected, 1, true))
    else
        assert(button.attributes.type1 == nil, "Unexpected use of an item")
    end
    button.scripts.PostClick(button, "LeftButton")
    assert(button.attributes.type1 == nil)
end
local function checkSelection(button, first, other, key)
    local function shown(id)
        assert(button:GetNormalTexture().file == GetItemIcon(id))
        assert(TEST.tooltip[1] == tostring(id))
    end
    button.scripts.OnEnter(button)
    shown(first)
    TEST.bag[first] = 0
    -- Mouseover and click happen before the delayed inventory event.
    button.scripts.OnEnter(button)
    shown(first)
    press(button)
    release(button, nil)
    shown(other)
    press(button)
    release(button, other)

    -- A newly acquired higher-priority item cannot replace a usable icon.
    TEST.bag[first] = 1
    press(button)
    release(button, other)
    press(button)
    Event("BAG_UPDATE_DELAYED")
    shown(first)
    release(button, nil)
    press(button)
    release(button, first)

    -- An explicitly selected empty item remains selected across redraws.
    button.scripts.OnMouseDown(button, "RightButton")
    button.scripts.PostClick(button, "RightButton")
    TEST.menu[other].choose(other)
    shown(other)
    TEST.bag[other] = 0
    Event("BAG_UPDATE_DELAYED")
    press(button)
    release(button, nil)
    shown(other)
    assert(BankFishingDB.ui[key] == other)
    TEST.bag[other] = 1
    Event("BAG_UPDATE_DELAYED")
    press(button)
    release(button, other)
    button.scripts.OnLeave(button)
end
checkSelection(lure, 6530, 6532, "lureID")
if TEST_FLAVOR == "forever" then
    checkSelection(camp, 279981, 279967, "campfireKitID")
else
    assert(camp:GetNormalTexture().desaturated)
    camp.scripts.OnEnter(camp)
    assert(TEST.tooltip[2]:find("Learn Cooking"))
    press(camp)
    release(camp, nil)
    assert(TEST.errors[#TEST.errors]:find("Learn Cooking"))
    TEST.known[818] = true
    Event("SPELLS_CHANGED")
    assert(not camp:GetNormalTexture().desaturated)
    camp.scripts.OnEnter(camp)
    assert(TEST.tooltip[2]:find("Left%-click"))
    press(camp)
    camp.scripts.PreClick(camp, "LeftButton")
    assert(camp.attributes.type1 == "spell" and camp.attributes.spell1 == GetSpellInfo(818))
    camp.scripts.PostClick(camp, "LeftButton")
    TEST.known[818] = nil
    press(camp)
    release(camp, nil)
    camp.scripts.OnLeave(camp)
end

local glow = BankFishingLureExpiryGlow
BankFishingDB.ui.lureExpirySound = true
TEST.enchantMs = 43000
Event("BAG_UPDATE_DELAYED")
local timer = FindText("0:43")
assert(timer and timer.parent == lure)
TEST.enchantMs = nil
Tick(1)
assert(timer.text == "0:42" and not lure:GetNormalTexture().desaturated)
press(lure)
release(lure, nil)
TEST.enchantMs = 41000
Tick(1)
assert(timer.text == "0:41" and #TEST.sounds == 0 and not glow:IsShown())

-- Clicking before the next periodic poll also honours the last observation.
TEST.enchantMs = nil
press(lure)
release(lure, nil)
Tick(1)
press(lure)
release(lure, nil)
Tick(1)
assert(timer.text == "--" and #TEST.sounds == 0 and not glow:IsShown())
press(lure)
release(lure, 6532)
Tick(45)
assert(#TEST.sounds == 0, "Early removal left a phantom expiration")

TEST.enchantMs = 2000
Event("BAG_UPDATE_DELAYED")
TEST.enchantMs = nil
Tick(1)
assert(timer.text == "0:01")
press(lure)
release(lure, nil)
Tick(1)
assert(timer.text == "--" and #TEST.sounds == 1 and glow:IsShown())
press(lure)
release(lure, 6532)
assert(#TEST.sounds == 1)

TEST.enchantMs = 20000
Event("BAG_UPDATE_DELAYED")
TEST.enchantMs = nil
Tick(1)
TEST.inventory[slot] = TEST_FLAVOR == "retail" and 900002 or 6365
Event("PLAYER_EQUIPMENT_CHANGED", slot)
assert(timer.text == "--" and not glow:IsShown())
press(lure)
release(lure, 6532)
Tick(30)
assert(#TEST.sounds == 1, "Swapped pole retained a previous deadline")

-- The display rounds up but the next click uses the millisecond deadline.
TEST.enchantMs = 50
Event("BAG_UPDATE_DELAYED")
assert(timer.text == "0:01")
TEST.enchantMs = nil
Tick(0.02)
press(lure)
release(lure, nil)
assert(timer.text == "0:01")
Tick(0.08)
press(lure)
release(lure, 6532)
assert(timer.text == "--" and #TEST.sounds == 2 and glow:IsShown())

BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(not lure:IsVisible() and not camp:IsVisible())
press(lure)
release(lure, nil)
press(camp)
release(camp, nil)
'''

MAP_CHECKS = r'''
local addon = ...
addon.PoolLocations = {[1447]={49995000,50015000,50025000}}
local convert = C_Map.GetWorldPosFromMapPos
local calls, ready = 0, false
function C_Map.GetWorldPosFromMapPos(mapID, pos)
    if mapID == 1447 then
        calls = calls + 1
        if pos:GetXY() < 0.5 and not ready then return end
    end
    return convert(mapID, pos)
end
function GetMinimapShape() return "SQUARE" end
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
local mini = BankFishingMinimapButton
local function at(x,y)
    assert(math.abs(mini.point[4]-x) < 0.001 and math.abs(mini.point[5]-y) < 0.001)
end
Minimap:SetSize(200,200)
at(-105,-105)
function GetCursorPosition() return 200,150 end
mini.scripts.OnDragStart(mini)
mini.scripts.OnDragStop(mini)
at(105,52.5)
local angle = BankFishingDB.ui.minimapAngle
Minimap:SetSize(300,200)
at(155,77.5)
assert(angle == BankFishingDB.ui.minimapAngle)
if not addon.Compat.supportsPoolData then return end

local function pins()
    local count = 0
    for _, f in ipairs(TEST.frames) do
        if f.kind=="Texture" and type(f.file)=="string" and f.file:match("FishingPoolFish%.tga$") and f:IsVisible() then
            count = count + 1
        end
    end
    return count
end
local ticker = TEST.tickers[#TEST.tickers]
assert(pins() == 2 and calls == 3, "The first point must not block later points")
TEST.now = TEST.now + 5
ticker.callback()
assert(pins() == 2 and calls == 4)
TEST.now, ready = TEST.now + 5, true
ticker.callback()
assert(pins() == 3 and calls == 5, "Retry only the missing point")
TEST.now = TEST.now + 5
ticker.callback()
assert(pins() == 3 and calls == 5)
'''


def main():
    scripts = manifest_scripts()
    for flavor, interface in FLAVORS.items():
        for checks in (CHECKS, MAP_CHECKS):
            lua = LuaRuntime()
            lua.globals().TEST_FLAVOR = flavor
            lua.globals().TEST_INTERFACE = interface
            lua.execute(MOCKS)
            lua.execute(SETUP)
            namespace = lua.table()
            for name in scripts:
                lua.execute((ADDON / name).read_bytes(), "BankFishing", namespace, name=name)
            lua.execute(checks, namespace)
        print(f"Item selection, lure timing and minimap checks passed for {flavor} ({interface})")


if __name__ == "__main__":
    main()
