"""Exercise late channel updates, manual casts, and the combat binding driver."""

from check_cross_client import ADDON, FLAVORS, MOCKS, LuaRuntime, manifest_scripts


SETUP = r'''
BankFishingDB = {ui = {boostFishingSound = true, fishingSoundVolume = 0.7}}
TEST.inventory[16], TEST.inventory[28] = 6256, 900001
function IsKeyDown(key) return key == "J" and TEST.held end

-- Model only the secure frame's own binding cleanup. Ordinary protected
-- calls in combat still fail the assertions in the standard mocks.
local bind = SetOverrideBinding
function SetOverrideBinding(owner, ...)
    assert(owner == TEST.owner)
    bind(owner, ...)
end
function RegisterStateDriver(frame, id, conditions)
    assert(frame.template == "SecureHandlerStateTemplate")
    assert(id == "combat" and conditions == "[combat] locked; unlocked")
    TEST.owner = frame
    local snippet = frame:GetAttribute("_onstate-" .. id)
    local driver = assert(loadstring("return function(self, stateid, newstate) " .. snippet .. " end"))()
    setfenv(driver, {})
    local handle = {ClearBindings = function() TEST.overrides = {} end}
    function CombatState(state)
        driver(handle, id, state)
    end
end
'''


CHECKS = r'''
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
local key, hud = BankFishingCastButton, BankFishingScreenButton
local opt = Settings.GetSetting("PROXY_ENABLE_INTERACT")
local function start()
    TEST.channel = "Fishing"
    Event("UNIT_SPELLCAST_CHANNEL_START", "player")
    Tick(0.02)
end
local function restored()
    assert(not next(TEST.overrides) and hud.text == "Cast Fishing")
    assert(GetCVar("SoftTargetInteractRange") == "10")
    assert(GetCVar("Sound_MasterVolume") == "0.3" and GetCVar("Sound_SFXVolume") == "0.2")
    assert(GetCVar("Sound_EnableMusic") == "1" and GetCVar("Sound_EnableAmbience") == "1")
end
local function release(expected)
    key.scripts.PreClick(key, "LeftButton", false)
    assert(key.attributes.type == expected)
    key.scripts.PostClick(key, "LeftButton", false)
    assert(not key.attributes.type)
end

-- Stale channel data, including another update while the old name is readable.
for _, event in ipairs({"UNIT_SPELLCAST_CHANNEL_STOP", "UNIT_SPELLCAST_INTERRUPTED"}) do
    start()
    assert(TEST.overrides.J == "INTERACTTARGET" and GetCVar("Sound_EnableMusic") == "0")
    Event(event, "player")
    Tick(0.02)
    Event("UPDATE_BINDINGS")
    Event("PLAYER_TARGET_CHANGED")
    restored()
    TEST.channel = nil
    Tick(1)
    restored()
end

-- Disabling Interact during a cast should neither interact nor recast.
start()
opt:SetValue(false)
Event("CVAR_UPDATE", "SoftTargetInteract", "0")
assert(hud.text == "Click bobber" and not next(TEST.overrides))
release(nil)
assert(TEST.errors[#TEST.errors]:find("Interact Key"))
TEST.held = true
TEST.channel = nil
Event("UNIT_SPELLCAST_CHANNEL_STOP", "player")
Tick(0.02)
assert(not next(TEST.overrides))
TEST.held = nil
release(nil)
Tick(0.02)
restored()
release("spell")
start()
assert(not next(TEST.overrides) and hud.text == "Click bobber")
opt:SetValue(true)
Event("CVAR_UPDATE", "SoftTargetInteract", "3")
assert(TEST.overrides.J == "INTERACTTARGET")

-- A combat interrupt must disarm both controls and restore audio and range.
hud.scripts.PreClick(hud)
hud.scripts.PostClick(hud)
assert(not hud.attributes.type)
TEST.combat = true
Event("PLAYER_REGEN_DISABLED")
CombatState("locked")
Event("UNIT_SPELLCAST_CHANNEL_STOP", "player")
Tick(0.02)
assert(hud.text == "In combat" and not next(TEST.overrides))
assert(GetCVar("Sound_EnableMusic") == "1" and GetCVar("SoftTargetInteractRange") == "10")
release(nil)
TEST.combat = false
CombatState("unlocked")
Event("PLAYER_REGEN_ENABLED")
restored()
TEST.channel = nil
release("spell")
start()
assert(TEST.overrides.J == "INTERACTTARGET", "Reeling still works after combat")
'''


def check_disabled_reload(flavor, interface):
    lua = LuaRuntime()
    g = lua.globals()
    g.TEST_FLAVOR, g.TEST_INTERFACE = flavor, interface
    lua.execute(MOCKS)
    g.addon = lua.table()
    lua.execute("BankFishingDB = {ui = {enabled = false}}")
    for script in manifest_scripts():
        lua.execute((ADDON / script).read_bytes(), "BankFishing", g.addon, name=script)
    lua.execute(r'''
-- Combat starts between frame creation and the deferred login restore.
TEST.combat = true
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
Event("PLAYER_ENTERING_WORLD")
TEST.fishingLoot = true
TEST.loot = {{"|Hitem:6291|h[Smallfish]|h", "Smallfish", 1}}
Event("LOOT_READY")
Event("LOOT_SLOT_CLEARED", 1)
Event("LOOT_CLOSED")
TEST.combat = false
Event("PLAYER_REGEN_ENABLED")
assert(BankFishingDB.total == 0 and not BankFishingDB.ui.enabled)
assert(not BankFishingScreenButton:IsShown() and not next(TEST.overrides))
''')


if __name__ == "__main__":
    for flavor, interface in FLAVORS.items():
        check_disabled_reload(flavor, interface)
        lua = LuaRuntime()
        g = lua.globals()
        g.TEST_FLAVOR, g.TEST_INTERFACE = flavor, interface
        lua.execute(MOCKS)
        lua.execute(SETUP)
        g.addon = lua.table()
        for script in manifest_scripts():
            lua.execute((ADDON / script).read_bytes(), "BankFishing", g.addon, name=script)
        lua.execute(CHECKS)
        print("Channel timing, keyboard and combat checks passed for", flavor)
