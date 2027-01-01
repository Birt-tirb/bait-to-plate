"""Fishing channel timing, temporary targeting preferences and safe reel clicks."""
from check_cross_client import ADDON, FLAVORS, MOCKS, LuaRuntime, manifest_scripts


SETUP = r'''
TEST.inventory[16], TEST.inventory[28] = 6256, 900001
local getGUID = UnitGUID
function UnitGUID(unit)
    if unit == "target" and not TEST.deselected then return "Creature-0-1-2-3-257008-ABC" end
    return getGUID(unit)
end
function UnitExists(unit) return unit == "target" and not TEST.deselected end
TEST.cvars.SoftTargetMatchLocked, TEST.cvars.SoftTargetWithLocked = "1", "1"
TEST.temp, TEST.removed = {}, {}
if C_CVar then
    -- Keep temporary overrides separate from the player's saved preferences.
    function C_CVar.GetCVar(name) return TEST.temp[name] or TEST.cvars[name] end
    GetCVar = C_CVar.GetCVar
    function C_CVar.SetTempCVar(name, value)
        if name == "SoftTargetInteractRange" and TEST.ignoreRange then return end
        TEST.temp[name] = tostring(value)
    end
    function C_CVar.RemoveTempCVar(name)
        TEST.removed[name] = (TEST.removed[name] or 0) + 1
        if TEST.skipRemove == name then TEST.skipRemove = nil; return end
        TEST.temp[name] = nil
    end
end
'''


CHECKS = r'''
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
local hud = BankFishingScreenButton
local range, match, locked = "SoftTargetInteractRange", "SoftTargetMatchLocked", "SoftTargetWithLocked"
local function start(channel)
    TEST.channel = channel
    Event("UNIT_SPELLCAST_CHANNEL_START", "player")
end
local function stop()
    TEST.channel = nil
    Event("UNIT_SPELLCAST_CHANNEL_STOP", "player")
    Tick(0.02)
end
local function active()
    assert(TEST.overrides.J == "INTERACTTARGET" and hud.text ~= "Cast Fishing")
    assert(GetCVar(range) == (C_CVar and "60" or "10"))
    assert(GetCVar(match) == (addon.Compat.isForever and "0" or "1"))
    assert(GetCVar(locked) == (addon.Compat.isForever and "2" or "1"))
end
local function restored()
    assert(GetCVar(range) == "10" and GetCVar(match) == "1" and GetCVar(locked) == "1")
end

-- The channel may not yet be visible inside the start event.
start(nil)
TEST.channel = "Fishing"
Tick(0.02)
active()
local box = FindText("Enable Interact Key (required)").point[2]
box:SetChecked(false)
box.scripts.OnClick(box)
assert(hud.text == "Click bobber")
restored()
box:SetChecked(true)
box.scripts.OnClick(box)
active()
local opt = Settings.GetSetting("PROXY_ENABLE_INTERACT")
opt:SetValue(false)
Event("CVAR_UPDATE", "SoftTargetInteract", "1")
restored()
opt:SetValue(true)
Event("CVAR_UPDATE", "SoftTargetInteract", "3")
active()
stop()
restored()

if C_CVar then
    TEST.ignoreRange = true
    start("Fishing")
    assert(GetCVar(range) == "10")
    TEST.ignoreRange = false
    Tick(0.02)
    active()
    local removed = TEST.removed[range]
    TEST.temp[range] = "25"
    stop()
    assert(GetCVar(range) == "25" and TEST.removed[range] == removed, "Respect another override")
    TEST.temp[range], TEST.ignoreRange = nil, true
    start("Fishing")
    Tick(0.02)
    stop()
    assert(TEST.removed[range] == removed, "Never remove a setting after a silent no-op")
    TEST.ignoreRange = false
    -- An earlier addon can also have a temporary value above the saved one.
    TEST.temp[range] = "25"
    start("Fishing")
    assert(GetCVar(range) == "60")
    stop()
    assert(GetCVar(range) == "25" and TEST.cvars[range] == "10")
    TEST.temp[range] = nil
    -- Don't discard ownership if a client silently ignores the first cleanup.
    addon.Compat.UpdateInteractTargeting(true)
    TEST.skipRemove = range
    addon.Compat.UpdateInteractTargeting(false)
    assert(GetCVar(range) == "60")
    addon.Compat.UpdateInteractTargeting(false)
    restored()
end

if addon.Compat.isForever then
    TEST.deselected = true
    start("Fishing")
    assert(GetCVar(range) == "60" and not TEST.temp[locked] and not TEST.temp[match])
    TEST.deselected = false
    Event("PLAYER_TARGET_CHANGED")
    active()
    TEST.deselected = true
    Event("PLAYER_TARGET_CHANGED")
    assert(GetCVar(range) == "60" and GetCVar(locked) == "1" and GetCVar(match) == "1")
    TEST.deselected = false
    Event("PLAYER_TARGET_CHANGED")
    active()
    local original, bobber = UnitGUID, UnitGUID("softinteract")
    local guid, inRange, pet, secret = bobber, true, false, false
    function UnitGUID(unit)
        if unit == "softinteract" then return guid end
        return original(unit)
    end
    function issecretvalue(value) return secret and value == bobber end
    function UnitIsInInteractRange() return inRange end
    function C_PetInfo.IsPetOrderMoveToPending() return pet end
    local function reject(target, reachable, pending, hidden)
        guid, inRange, pet, secret = target, reachable, pending, hidden
        local before = #TEST.errors
        hud.scripts.PreClick(hud)
        assert(hud.attributes.type == nil and #TEST.errors == before + 1)
        return TEST.errors[#TEST.errors]
    end
    hud.scripts.PreClick(hud)
    assert(hud.attributes.type == "macro")
    local npc = reject(UnitGUID("target"), true)
    assert(npc:find("target"), "Explain how to clear a conflicting NPC")
    TEST.deselected = true
    reject("GameObject-0-1-2-3-12345-ABC", true)
    reject(nil, true)
    TEST.deselected = false
    reject(bobber, true, false, true)
    reject(bobber, true, true)
    reject(bobber, nil)
    local tooFar = reject(bobber, false)
    assert(tooFar ~= npc and tooFar:find("out of range"), "Only a real range failure should say so")
    stop()
    restored()
    local lines = {}
    local originalPrint = print
    print = function(line) lines[#lines+1] = line end
    SlashCmdList.BANKFISHING("check")
    print = originalPrint
    assert(lines[1]:find("range 10") and lines[2]:find("range 60") and lines[2]:find("out of range"))
    assert(not lines[2]:find("GameObject") and not lines[2]:find("Creature"))
    -- Already configured by the player or another addon.
    TEST.cvars[range], TEST.cvars[match], TEST.cvars[locked] = "60", "0", "2"
    start("Fishing")
    active()
    assert(not next(TEST.temp))
    stop()
    assert(GetCVar(range) == "60" and GetCVar(match) == "0" and GetCVar(locked) == "2")
    TEST.cvars[range], TEST.cvars[match], TEST.cvars[locked] = "10", "1", "1"
end

for _, event in ipairs({"UNIT_SPELLCAST_CHANNEL_STOP", "PLAYER_REGEN_DISABLED",
        "PLAYER_LEAVING_WORLD", "PLAYER_LOGOUT"}) do
    start("Fishing")
    active()
    TEST.combat = event == "PLAYER_REGEN_DISABLED"
    if event == "UNIT_SPELLCAST_CHANNEL_STOP" then TEST.channel = nil end
    Event(event, "player")
    restored()
    Tick(0.02)
    restored()
    TEST.channel, TEST.combat = nil, false
    if event == "PLAYER_REGEN_DISABLED" then Event("PLAYER_REGEN_ENABLED") end
    if event == "PLAYER_LEAVING_WORLD" then Event("PLAYER_ENTERING_WORLD") end
end
for _, write in ipairs(TEST.cvarWrites) do
    assert(write.name ~= range and write.name ~= match and write.name ~= locked,
           "Never permanently change targeting preferences")
end
Settings.GetSetting = nil
TEST.cvars.SoftTargetInteract = "1"
assert(not addon.Compat.IsInteractKeyEnabled())
TEST.cvars.SoftTargetInteract = "2"
assert(addon.Compat.IsInteractKeyEnabled())
'''


if __name__ == "__main__":
    for flavor, interface in FLAVORS.items():
        lua = LuaRuntime()
        g = lua.globals()
        g.TEST_FLAVOR, g.TEST_INTERFACE = flavor, interface
        lua.execute(MOCKS)
        lua.execute(SETUP)
        g.addon = lua.table()
        for script in manifest_scripts():
            lua.execute((ADDON / script).read_bytes(), "BankFishing", g.addon, name=script)
        lua.execute(CHECKS)
        print("Reel and targeting checks passed for", flavor)
