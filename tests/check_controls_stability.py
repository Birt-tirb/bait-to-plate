"""Regression cases for fishing bindings, preferences and minimap state."""
from check_cross_client import ADDON, FLAVORS, MOCKS, LuaRuntime, manifest_scripts


def check(flavor, interface):
    lua = LuaRuntime()
    g = lua.globals()
    g.TEST_FLAVOR, g.TEST_INTERFACE = flavor, interface
    lua.execute(MOCKS)
    lua.execute(r'''
TEST.keys = {}
function GetBindingKey() if not TEST.unbound then return "J", "CTRL-W" end end
function IsKeyDown(input) return TEST.keys[input] end
function IsControlKeyDown() return TEST.keys.CTRL end
Minimap:SetScript("OnSizeChanged", function() TEST.resizes = (TEST.resizes or 0) + 1 end)
TEST.inventory[16], TEST.inventory[28] = 6256, 900001
BankFishingDB = {items={}, total=0, ui={minimapAngle=math.pi/2}}
function Cast() TEST.channel = "Fishing"; Event("UNIT_SPELLCAST_CHANNEL_START", "player") end
function Stop() TEST.channel = nil; Event("UNIT_SPELLCAST_CHANNEL_STOP", "player") end
local convert = C_Map.GetWorldPosFromMapPos
TEST.mapCalls = 0
C_Map.GetWorldPosFromMapPos = function(map, pos)
    TEST.mapCalls = TEST.mapCalls + 1
    if map == 1447 and not TEST.ready and pos:GetXY() > 0.5 then return end
    return convert(map, pos)
end
function Pins()
    local count = 0
    for _, f in ipairs(TEST.frames) do
        if f.kind=="Texture" and type(f.file)=="string" and f.file:match("FishingPoolFish%.tga$") and f:IsVisible() then
            count = count + 1
        end
    end
    return count
end
''')
    g.addon = lua.table()
    for script in manifest_scripts():
        lua.execute((ADDON / script).read_bytes(), "BankFishing", g.addon, name=script)
    lua.execute(r'''
-- One zone resolves in full, the other stalls partway through.
addon.PoolLocations = {[1413]={50005000}, [1447]={49995000,50015000,50025000}}
Event("ADDON_LOADED","BankFishing")
Event("PLAYER_LOGIN")
local hud, mini = BankFishingScreenButton, BankFishingMinimapButton
if addon.Compat.supportsPoolData then
    local ticker = TEST.tickers[#TEST.tickers]
    assert(Pins() == 2, "A missing conversion must not discard already usable points")
    TEST.mapCalls = 0
    for i=1,10 do TEST.now = TEST.now + 0.1; ticker.callback() end
    assert(TEST.mapCalls == 10 and Pins() == 2, "Only the player should be converted between retries")
    TEST.ready = true
    TEST.now = TEST.now + 5
    ticker.callback()
    assert(Pins() == 4 and TEST.mapCalls == 13, "Retry only the missing suffix without duplicate pins")
    TEST.now = TEST.now + 10
    ticker.callback()
    assert(Pins() == 4 and TEST.mapCalls == 14)
else
    assert(#TEST.tickers == 0 and Pins() == 0)
end
Minimap:SetSize(350,300)
assert(TEST.resizes == 1 and math.abs(mini.point[4]) < 0.001 and math.abs(mini.point[5]-155) < 0.001)
assert(BankFishingDB.ui.minimapAngle == math.pi/2)
mini.scripts.OnDragStart(mini)
mini.scripts.OnDragStop(mini)
local angle = BankFishingDB.ui.minimapAngle
Minimap:SetSize(250,200)
assert(math.abs(mini.point[4]-130*math.cos(angle)) < 0.001 and math.abs(mini.point[5]-105*math.sin(angle)) < 0.001)
assert(TEST.resizes == 2 and angle == BankFishingDB.ui.minimapAngle)

TEST.keys.W = true
Cast()
assert(TEST.overrides.J and TEST.overrides["CTRL-W"])
Stop()
Tick(0.01)
assert(not next(TEST.overrides) and hud.text == "Cast Fishing", "Plain W is not Ctrl+W")
TEST.keys.CTRL = true
Cast()
Stop()
TEST.keys.CTRL = nil
Tick(0.01)
assert(TEST.overrides["CTRL-W"] and not TEST.overrides.J and hud.text == "Cast Fishing")
assert(TEST.cvars.SoftTargetInteractRange == "10", "Release delay must not keep the longer range")
TEST.keys.W = nil
Tick(0.01)
assert(not next(TEST.overrides))
TEST.keys.J = true
Cast()
Stop()
Tick(0.01)
assert(TEST.overrides.J and not TEST.overrides["CTRL-W"])
Cast()
assert(TEST.overrides["CTRL-W"], "A new channel cancels an old release wait")
TEST.combat = true
Event("PLAYER_REGEN_DISABLED")
Stop()
TEST.keys.J = nil
Tick(0.01)
TEST.combat = false
Event("PLAYER_REGEN_ENABLED")
assert(not next(TEST.overrides) and hud.text == "Cast Fishing")

local opt = Settings.GetSetting("PROXY_ENABLE_INTERACT")
opt:SetValue(false)
TEST.cvars.SoftTargetInteract = "0"
TEST.unbound = true
addon.ToggleFishingButton()
Cast()
assert(TEST.cvars.SoftTargetInteractRange == "10" and hud.text == "Click bobber")
Stop()
Tick()
mini.scripts.OnClick(mini, "LeftButton")
assert(not opt:GetValue() and TEST.cvars.SoftTargetInteract == "0")
mini.scripts.OnClick(mini, "LeftButton")
TEST.unbound = false
hud.scripts.PreClick(hud)
assert(hud.attributes.type == "spell" and not opt:GetValue())
Cast()
hud.scripts.PreClick(hud)
assert(hud.attributes.type == nil and TEST.errors[#TEST.errors]:find("Interact Key"))
Stop()
Tick()
assert(not opt:GetValue() and TEST.cvars.SoftTargetInteract == "0")
local label = FindText("Enable Interact Key (required)")
local checkbox = label.point[2]
checkbox:SetChecked(true)
checkbox.scripts.OnClick(checkbox)
assert(opt:GetValue(), "Explicit opt-in via the existing checkbox")
Cast()
hud.scripts.PreClick(hud)
if addon.Compat.isForever then assert(hud.attributes.type == "macro") end
Stop()
Tick()
assert(opt:GetValue())
Settings.GetSetting = nil
assert(not addon.Compat.IsInteractKeyEnabled())
TEST.cvars.SoftTargetInteract = "3"
assert(addon.Compat.IsInteractKeyEnabled())
''')
    print("Controls, preferences and minimap checks passed for", flavor)


if __name__ == "__main__":
    for flavor, interface in FLAVORS.items():
        check(flavor, interface)
