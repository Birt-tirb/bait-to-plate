"""Isolated Lua 5.1 checks for the splash boost's write and restore failures."""

from check_cross_client import ADDON, FLAVORS, MOCKS, LuaRuntime


FAULTS = r'''
local get, set = GetCVar, SetCVar
function GetCVar(name)
    if name == TEST.unavailable then return nil end
    return get(name)
end
function SetCVar(name, value)
    if name == TEST.ignored then return true end
    set(name, value)
    if name == TEST.failAfterWrite then
        TEST.failAfterWrite = nil
        return false
    end
end
if C_CVar then C_CVar.GetCVar, C_CVar.SetCVar = GetCVar, SetCVar end
'''


CHECKS = r'''
local cv = TEST.cvars
local master, sfx, music = "Sound_MasterVolume", "Sound_SFXVolume", "Sound_EnableMusic"
local function original()
    assert(cv[master] == "0.3" and cv[sfx] == "0.2")
    assert(cv[music] == "1" and cv.Sound_EnableAmbience == "1")
end
local function failRestore(times)
    TEST.failCVar, TEST.failCount = master, times
end
local function masterWrites()
    local count = 0
    for _, write in ipairs(TEST.cvarWrites) do
        if write.name == master then count = count + 1 end
    end
    return count
end
addon.SetFishingAudioEnabled(true)
TEST.emitCVarUpdate = true

-- Respect either mute flag or zero volume, even after a slider adjustment.
for _, name in ipairs({"Sound_EnableAllSound", "Sound_EnableSFX", master, sfx}) do
    local old, count = cv[name], #TEST.cvarWrites
    cv[name] = "0"
    addon.UpdateFishingAudio(true)
    addon.SetFishingAudioVolume(0.65)
    addon.UpdateFishingAudio(true)
    addon.UpdateFishingAudio(false)
    addon.SetFishingAudioVolume(1)
    assert(cv[name] == "0" and #TEST.cvarWrites == count)
    cv[name] = old
end
-- A zero on the fishing slider is different from a preexisting mute.
addon.SetFishingAudioVolume(0)
addon.UpdateFishingAudio(true)
assert(cv[master] == "0" and cv[sfx] == "0")
addon.SetFishingAudioVolume(1)
assert(cv[master] == "1" and cv[sfx] == "1")
addon.UpdateFishingAudio(false)
original()

-- A failed first write must not mute music or change the player's volume.
TEST.failCVar, TEST.failCount = master, 1
addon.UpdateFishingAudio(true)
addon.UpdateFishingAudio(true)
original()
assert(cv.Sound_EnableAllSound == "1")
addon.UpdateFishingAudio(false)

-- Both a silent no-op and a setter returning false after a write roll back
-- changes to the other settings.
for _, fault in ipairs({"ignored", "failAfterWrite", "unavailable"}) do
    TEST[fault] = "Sound_EnableAmbience"
    addon.UpdateFishingAudio(true)
    original()
    assert(cv.Sound_EnableAllSound == "1")
    TEST[fault] = nil
    addon.UpdateFishingAudio(false)
end

-- If a slider adjustment fails, revert to the initial settings, not the last
-- successful slider position. Leave a manual edit untouched.
addon.UpdateFishingAudio(true)
cv[music] = "1"
TEST.failCVar, TEST.failCount = sfx, 1
addon.SetFishingAudioVolume(0.65)
original()
addon.UpdateFishingAudio(false)
addon.SetFishingAudioVolume(1)

-- The restore must finish on its own even when combat produces no more events.
addon.UpdateFishingAudio(true)
failRestore(1)
TEST.combat = true
Event("PLAYER_REGEN_DISABLED")
assert(cv[master] == "1")
Tick(0.01)
assert(cv[master] == "1", "Do not retry immediately or synchronously")
Tick(0.15)
original()
TEST.combat = false

-- A manually changed setting is no longer the add-on's to restore.
addon.UpdateFishingAudio(true)
failRestore(1)
Event("UNIT_SPELLCAST_INTERRUPTED", "player")
cv[master] = "0.48"
local writes = masterWrites()
Tick(0.2)
assert(cv[master] == "0.48" and masterWrites() == writes)
cv[master] = "0.3"

-- A failed restore when disabling the feature still needs a delayed retry.
addon.UpdateFishingAudio(true)
failRestore(1)
addon.SetFishingAudioEnabled(false)
assert(cv[master] == "1")
Tick(0.2)
original()
addon.UpdateFishingAudio(false)
addon.SetFishingAudioEnabled(true)

-- A stale retry must not undo a newer cast.
addon.UpdateFishingAudio(true)
failRestore(1)
addon.UpdateFishingAudio(false)
addon.UpdateFishingAudio(true)
Tick(2)
assert(cv[master] == "1" and cv[music] == "0")
addon.UpdateFishingAudio(false)
original()

-- A persistent failure gets the initial attempt plus three delayed retries.
-- A new cast must never snapshot the old boost as the player's preference.
addon.UpdateFishingAudio(true)
failRestore(100)
writes = masterWrites()
addon.UpdateFishingAudio(false)
for i = 1, 30 do Tick(1) end
assert(masterWrites() == writes + 4 and cv[master] == "1")
addon.UpdateFishingAudio(true)
assert(cv[music] == "1" and cv[sfx] == "0.2")
failRestore(0)
Tick(1)
original()
addon.UpdateFishingAudio(false)

-- No future frame can be assumed on logout or reload.
addon.UpdateFishingAudio(true)
failRestore(1)
Event("PLAYER_LOGOUT")
original()
assert(TEST.maximumCVarEventDepth == 1)
'''


def main():
    source = (ADDON / "FishingAudio.lua").read_bytes()
    for flavor, interface in FLAVORS.items():
        lua = LuaRuntime()
        lua.globals().TEST_FLAVOR = flavor
        lua.globals().TEST_INTERFACE = interface
        lua.execute(MOCKS)
        lua.execute(FAULTS)
        lua.globals().addon = lua.table()
        lua.execute(source, "BankFishing", lua.globals().addon, name="FishingAudio.lua")
        lua.execute(CHECKS)
        print(f"Audio rollback and restore checks passed for {flavor} ({interface})")


if __name__ == "__main__":
    main()
