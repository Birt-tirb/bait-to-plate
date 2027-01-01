local _, addon = ...

local getCVar = C_CVar and C_CVar.GetCVar or GetCVar
local setCVar = C_CVar and C_CVar.SetCVar or SetCVar
local events = CreateFrame("Frame")
local enabled, fishing, active = false, false, false
local boostFailed = false
local volume = 1
local saved = {}
local settings = {
    { name = "Sound_MasterVolume", volume = true },
    { name = "Sound_SFXVolume", volume = true },
    { name = "Sound_EnableMusic", value = 0 },
    { name = "Sound_EnableAmbience", value = 0 },
}

local function ReadCVar(name)
    if not getCVar then
        return
    end
    local ok, value = pcall(getCVar, name)
    if ok and (type(value) == "string" or type(value) == "number") then
        return tostring(value)
    end
end

local function SameValue(left, right)
    local leftNumber, rightNumber = tonumber(left), tonumber(right)
    if leftNumber and rightNumber then
        return math.abs(leftNumber - rightNumber) < 0.00001
    end
    return left == right
end

local function WriteCVar(name, value)
    local ok, result = pcall(setCVar, name, value)
    -- Some clients return nothing even on success. Always verify the result.
    return ok and result ~= false and SameValue(ReadCVar(name), value)
end

local function RestoreSaved()
    for name, entry in pairs(saved) do
        local current = ReadCVar(name)
        if entry.overridden or (not entry.pending and SameValue(entry.applied, entry.original)) then
            saved[name] = nil
        elseif current then
            -- A failed slider write might have left either the old boost or the
            -- attempted value. Never undo a new value chosen by the player.
            local ours = SameValue(current, entry.applied) or SameValue(current, entry.pending)
            if not ours or SameValue(current, entry.original) or WriteCVar(name, entry.original) then
                saved[name] = nil
            end
        end
    end
    return next(saved) == nil
end

-- Only run a frame callback while a restore is outstanding. Keep the snapshot
-- after the last retry so the next cast or logout can still finish cleanup.
local retryDelays = { 0.1, 0.4, 1 }
local retryIndex, retryElapsed
local function RetryRestore(self, elapsed)
    retryElapsed = retryElapsed + elapsed
    if retryElapsed < retryDelays[retryIndex] then
        return
    end
    if RestoreSaved() or retryIndex == #retryDelays then
        self:SetScript("OnUpdate", nil)
    else
        retryIndex, retryElapsed = retryIndex + 1, 0
    end
end

local function RestoreAudio()
    active = false
    if RestoreSaved() then
        events:SetScript("OnUpdate", nil)
        return true
    end
    if not events:GetScript("OnUpdate") then
        retryIndex, retryElapsed = 1, 0
        events:SetScript("OnUpdate", RetryRestore)
    end
    return false
end

local function ApplyAudio()
    for _, setting in ipairs(settings) do
        local name = setting.name
        local current = ReadCVar(name)
        if not current or not tonumber(current) or not setCVar then
            return false
        end
        local entry = saved[name]
        if not entry then
            entry = { original = current, applied = current }
            saved[name] = entry
        elseif not SameValue(current, entry.applied) then
            entry.overridden = true
        end

        local desired = tostring(setting.volume and volume or setting.value)
        if not entry.overridden and not SameValue(current, desired) then
            entry.pending = desired
            if not WriteCVar(name, desired) then
                return false
            end
            entry.applied, entry.pending = desired, nil
        end
    end
    return true
end

local function BoostAudio()
    -- Roll back the entire change if one setting fails. Do not reapply a
    -- failed boost on unrelated events during the same cast.
    active = ApplyAudio()
    if not active then
        boostFailed = true
        RestoreAudio()
    end
end

-- Never lift a mute or a zero volume. Only check at the start of a boost
-- so the player can move the fishing slider back up from zero mid-cast.
local function CanBoost()
    return tonumber(ReadCVar("Sound_EnableAllSound") or "") == 1
        and tonumber(ReadCVar("Sound_EnableSFX") or "") == 1
        and (tonumber(ReadCVar("Sound_MasterVolume") or "") or 0) > 0
        and (tonumber(ReadCVar("Sound_SFXVolume") or "") or 0) > 0
end

function addon.UpdateFishingAudio(isFishing)
    fishing = isFishing == true
    if not enabled or not fishing or InCombatLockdown() then
        boostFailed = false
        RestoreAudio()
    elseif not active and not boostFailed then
        -- Never start a new boost on top of an unresolved restore.
        if RestoreAudio() and CanBoost() then
            BoostAudio()
        else
            boostFailed = true
        end
    end
end

function addon.SetFishingAudioEnabled(value)
    enabled = value == true
    addon.UpdateFishingAudio(fishing)
end

function addon.GetFishingAudioVolume()
    return volume
end

function addon.SetFishingAudioVolume(value)
    local number = tonumber(value)
    if not number or number ~= number or number == math.huge or number == -math.huge then
        number = 1
    end
    local selected = math.max(0, math.min(1, number))
    if selected ~= volume then
        volume = selected
        if active then
            BoostAudio()
        end
    end
    return volume
end

events:RegisterUnitEvent("UNIT_SPELLCAST_CHANNEL_STOP", "player")
events:RegisterUnitEvent("UNIT_SPELLCAST_INTERRUPTED", "player")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:RegisterEvent("PLAYER_LEAVING_WORLD")
events:RegisterEvent("PLAYER_LOGOUT")
events:SetScript("OnEvent", function(self, event)
    addon.UpdateFishingAudio(false)
    if event == "PLAYER_LOGOUT" and next(saved) then
        -- Logout and UI reload cannot rely on another frame.
        self:SetScript("OnUpdate", nil)
        RestoreSaved()
    end
end)
