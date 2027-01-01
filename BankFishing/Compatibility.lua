local _, addon = ...
local Compat = {}
addon.Compat = Compat

local interface = GetBuildInfo and select(4, GetBuildInfo()) or 0
Compat.isForever = interface >= 16000 and interface < 17000
Compat.isRetail = not Compat.isForever and
    ((WOW_PROJECT_MAINLINE ~= nil and WOW_PROJECT_ID == WOW_PROJECT_MAINLINE) or interface >= 100000)
Compat.supportsPoolData = Compat.isForever or (interface >= 10000 and interface < 40000)

function Compat.IsSecret(value)
    return issecretvalue and issecretvalue(value) or false
end

function Compat.GetSpellName(spellID)
    if C_Spell and C_Spell.GetSpellName then
        return C_Spell.GetSpellName(spellID)
    end
    if GetSpellInfo then
        return GetSpellInfo(spellID)
    end
end

Compat.Item = {}

function Compat.Item.GetItemInfoInstant(item)
    local query = C_Item and C_Item.GetItemInfoInstant or GetItemInfoInstant
    if query then
        return query(item)
    end
end

function Compat.Item.GetItemNameByID(itemID)
    if C_Item and C_Item.GetItemNameByID then
        return C_Item.GetItemNameByID(itemID)
    end
    local query = C_Item and C_Item.GetItemInfo or GetItemInfo
    if query then
        return query(itemID)
    end
end

function Compat.Item.GetItemIconByID(itemID)
    local query = C_Item and C_Item.GetItemIconByID or GetItemIcon
    if query then
        return query(itemID)
    end
    local info = C_Item and C_Item.GetItemInfo or GetItemInfo
    if info then
        return select(10, info(itemID))
    end
end

function Compat.Item.GetItemCount(...)
    local query = C_Item and C_Item.GetItemCount or GetItemCount
    return query and query(...) or 0
end

function Compat.IsSpellKnown(spellID)
    if C_SpellBook and C_SpellBook.IsSpellKnown then
        return C_SpellBook.IsSpellKnown(spellID)
    end
    if IsPlayerSpell then
        return IsPlayerSpell(spellID)
    end
    return IsSpellKnown and IsSpellKnown(spellID) or false
end

function Compat.GetFishingPoleSlot()
    -- Retail's FishingToolSlot is a profession slot. Classic poles use main hand.
    local slot = Compat.isRetail and 28 or 16
    local itemID = GetInventoryItemID("player", slot)
    if Compat.IsSecret(itemID) or not itemID then
        return
    end
    local _, _, _, _, _, itemClass, subclass = Compat.Item.GetItemInfoInstant(itemID)
    if (itemClass == 2 and subclass == 20) or
        (Compat.isRetail and itemClass == 19 and subclass == 9) then
        return slot
    end
end

function Compat.FishingPoleEquipped()
    return Compat.GetFishingPoleSlot() ~= nil
end

function Compat.CanShowFishingControls()
    if Compat.isRetail then
        return Compat.IsSpellKnown(7620) or Compat.IsSpellKnown(131474)
    end
    return Compat.FishingPoleEquipped()
end

-- Keep sub-second precision for expiry checks. Only the displayed timer rounds up.
function Compat.PoleLureTime()
    local slot = Compat.GetFishingPoleSlot()
    if not slot then
        return 0
    end
    if C_PaperDollInfo and C_PaperDollInfo.GetTemporaryEnchantmentInfo then
        local enchant = C_PaperDollInfo.GetTemporaryEnchantmentInfo(slot)
        local remaining = enchant and enchant.remainingTimeMs
        if not Compat.IsSecret(remaining) and type(remaining) == "number" then
            return math.max(0, remaining / 1000)
        end
        return 0
    end
    if slot ~= 16 then
        return 0
    end
    if C_Item and C_Item.GetWeaponEnchantInfo and Enum and Enum.WeaponSlot and Enum.ItemEnchantType then
        local enchants = C_Item.GetWeaponEnchantInfo(Enum.WeaponSlot.MainHand)
        for _, enchant in ipairs(enchants or {}) do
            if not Compat.IsSecret(enchant.hasEnchant) and enchant.hasEnchant
                and enchant.enchantType == Enum.ItemEnchantType.Temporary
                and not Compat.IsSecret(enchant.timeLeft) and type(enchant.timeLeft) == "number" then
                return math.max(0, enchant.timeLeft / 1000)
            end
        end
        return 0
    end
    if GetWeaponEnchantInfo then
        local active, remaining = GetWeaponEnchantInfo()
        if not Compat.IsSecret(active) and active and not Compat.IsSecret(remaining)
            and type(remaining) == "number" then
            return math.max(0, remaining / 1000)
        end
    end
    return 0
end

local function IsOwnLegacyTradeWindow()
    return GetTradeSkillLine and not (IsTradeSkillLinked and IsTradeSkillLinked())
        and not (IsTradeSkillGuild and IsTradeSkillGuild())
        and not (IsTradeSkillGuildMember and IsTradeSkillGuildMember())
end

function Compat.GetCookingSkill()
    local trade = C_TradeSkillUI
    if Compat.isRetail then
        -- The included recipes belong to Retail's Classic Cooking skill line.
        local info = trade and trade.GetProfessionInfoBySkillLineID and trade.GetProfessionInfoBySkillLineID(2548)
        return info and info.skillLevel or 0, info and info.maxSkillLevel or 0
    end
    if GetProfessions and GetProfessionInfo then
        local cooking = select(5, GetProfessions())
        if cooking then
            local _, _, skill, maximum = GetProfessionInfo(cooking)
            return skill or 0, maximum or 0
        end
    end
    if trade and trade.GetProfessionInfoBySkillLineID then
        local info = trade.GetProfessionInfoBySkillLineID(185)
        return info and info.skillLevel or 0, info and info.maxSkillLevel or 0
    end
    -- A collapsed category can hide Cooking from the legacy skills list.
    -- Use the player's own open trade window without expanding any headings.
    local cookingName = Compat.GetSpellName(2550)
    if cookingName and IsOwnLegacyTradeWindow() then
        local name, skill, maximum = GetTradeSkillLine()
        if name == cookingName and skill and skill > 0 then
            return skill, maximum or skill
        end
    end
    if cookingName and GetNumSkillLines and GetSkillLineInfo then
        local hidden
        for index = 1, GetNumSkillLines() do
            local name, header, expanded, skill, _, _, maximum = GetSkillLineInfo(index)
            if not header and name == cookingName then
                return skill or 0, maximum or 0
            elseif header and not expanded and (not SECONDARY_SKILLS or name == SECONDARY_SKILLS) then
                hidden = true
            end
        end
        if hidden or Compat.IsSpellKnown(2550) then
            return nil, nil
        end
    end
    return 0, 0
end

local function IsOwnCookingWindow()
    local trade = C_TradeSkillUI
    if trade and trade.GetBaseProfessionInfo and trade.GetRecipeInfo then
        if (trade.IsTradeSkillReady and not trade.IsTradeSkillReady())
            or (trade.IsTradeSkillLinked and trade.IsTradeSkillLinked())
            or (trade.IsTradeSkillGuild and trade.IsTradeSkillGuild())
            or (trade.IsTradeSkillGuildMember and trade.IsTradeSkillGuildMember())
            or (trade.IsNPCCrafting and trade.IsNPCCrafting()) then
            return false
        end
        local info = trade.GetBaseProfessionInfo()
        return info and info.professionID == 185
    end
    if IsOwnLegacyTradeWindow() then
        local name = GetTradeSkillLine()
        return name ~= nil and name == Compat.GetSpellName(2550)
    end
    return false
end

function Compat.RecheckLegacyCooking(recipes, known)
    -- Before 0.10.5 a legacy guild list could count as a personal scan.
    -- Keep uncertain entries until the player's spellbook or list confirms them.
    local trade = C_TradeSkillUI
    if known.checked ~= true or known.personalScan or not (IsTradeSkillGuild or IsTradeSkillGuildMember)
        or (trade and trade.GetBaseProfessionInfo and trade.GetRecipeInfo) then
        return
    end
    for _, recipe in ipairs(recipes) do
        local id = recipe[1]
        if known[id] == true and not Compat.IsSpellKnown(id) then
            known[id] = "recheck"
        end
    end
    known.checked = nil
end

function Compat.ScanCookingRecipes(recipes, known)
    if not known or not IsOwnCookingWindow() then
        return
    end
    local trade = C_TradeSkillUI
    if trade and trade.GetBaseProfessionInfo and trade.GetRecipeInfo then
        for _, recipe in ipairs(recipes) do
            local id = recipe[1]
            local info = trade.GetRecipeInfo(id)
            if info and type(info.learned) == "boolean" then
                known[id] = info.learned
                known.checked = true
            end
        end
    elseif GetNumTradeSkills and GetTradeSkillRecipeLink then
        local listed = {}
        for index = 1, GetNumTradeSkills() do
            local link = GetTradeSkillRecipeLink(index)
            if not Compat.IsSecret(link) and type(link) == "string" then
                local id = tonumber(link:match("enchant:(%d+)"))
                if id then
                    listed[id] = true
                end
            end
        end
        for _, recipe in ipairs(recipes) do
            local id = recipe[1]
            if listed[id] or Compat.IsSpellKnown(id) then
                known[id] = true
            end
        end
        -- Hidden or filtered legacy rows leave unlisted recipes unverified.
        known.checked = true
        known.personalScan = true
    end
end

function Compat.OpenCooking()
    if C_TradeSkillUI and C_TradeSkillUI.OpenTradeSkill then
        C_TradeSkillUI.OpenTradeSkill(185)
    end
end

function Compat.ConfigureCookingButton(button)
    if not (C_TradeSkillUI and C_TradeSkillUI.OpenTradeSkill) then
        button:SetAttribute("type", "spell")
        button:SetAttribute("spell", Compat.GetSpellName(2550))
    end
end

local function GetCVarValue(name)
    local get = C_CVar and C_CVar.GetCVar or GetCVar
    return get and get(name)
end

-- Fishing is also reported for casts from the player's own spellbook.
-- Only the explicit settings checkbox should change this preference.
function Compat.IsInteractKeyEnabled()
    local setting = Settings and Settings.GetSetting and Settings.GetSetting("PROXY_ENABLE_INTERACT")
    if setting then
        return setting:GetValue()
    end
    local value = GetCVarValue("SoftTargetInteract")
    local mode = not Compat.IsSecret(value) and tonumber(value)
    return mode == 2 or mode == 3 -- Mode 1 is gamepad only.
end

function Compat.GetNativeInteractName()
    local frame = GamepadMainActionBarFrame
    local bars = frame and frame.PageUnit and frame.PageUnit.actionBars
    local button = bars and bars.topBar and bars.topBar.Right and bars.topBar.Right.ActionButton1
    local aspect = Enum and Enum.ForbiddenAspect and Enum.ForbiddenAspect.ScriptedInput
    if not button or not aspect or button:IsForbidden()
        or not button.HasAccessConstraints or button:HasAccessConstraints() ~= false
        or not button.HasAnyForbiddenAspects or button:HasAnyForbiddenAspects(aspect) ~= false
        or not button:GetScript("OnClick") then
        return
    end
    local name = button:GetName()
    if name and name:match("^[%w_]+$") and _G[name] == button then
        return name
    end
end

local function HasSelectedTarget()
    local selected = UnitExists and UnitExists("target")
    return not Compat.IsSecret(selected) and selected == true
end

function Compat.CanReachBobber()
    -- The native button resolves pending pet commands before interactions.
    if C_PetInfo and C_PetInfo.IsPetOrderMoveToPending and C_PetInfo.IsPetOrderMoveToPending() then
        return false, "Cancel the pending pet command before reeling in."
    end
    local guid = UnitGUID("softinteract")
    if Compat.IsSecret(guid) then
        return false, "Can't verify the bobber. Right-click it to reel in."
    end
    if type(guid) ~= "string" or guid:match("^GameObject%-%d+%-%d+%-%d+%-%d+%-(%d+)%-") ~= "35591" then
        if HasSelectedTarget() then
            return false, "Clear your selected target and face the bobber, or right-click the bobber."
        elseif guid then
            return false, "Interact is pointing at something else. Right-click the bobber."
        end
        return false, "No bobber targeted. Face the bobber or right-click it."
    end
    local inRange = UnitIsInInteractRange and UnitIsInInteractRange("softinteract")
    if Compat.IsSecret(inRange) or type(inRange) ~= "boolean" then
        return false, "Can't check bobber range. Right-click the bobber."
    end
    if not inRange then
        return false, "Bobber out of range. Move closer to the water before casting again."
    end
    return true
end

local applied = {}
local function NumericCVar(name)
    local value = GetCVarValue(name)
    if not Compat.IsSecret(value) then return tonumber(value) end
end

function Compat.InteractTargetingStatus()
    local range = NumericCVar("SoftTargetInteractRange")
    local status = "Targeting range " .. (range or "unknown") .. "."
    if not Compat.isForever or not HasSelectedTarget() then return status end
    local independent = NumericCVar("SoftTargetMatchLocked") == 0 and NumericCVar("SoftTargetWithLocked") == 2
    return status .. (independent and " Separate targeting on." or " Selected target may take priority.")
end

local function TemporarySetting(name, enabled, desired)
    local entry = applied[name]
    if (enabled and entry) or (not enabled and not entry) then return end
    local current = NumericCVar(name)
    if not current then return end
    if not enabled then
        if current ~= entry.value then
            applied[name] = nil -- A newer override has taken our place.
            return
        end
        if not pcall(C_CVar.RemoveTempCVar, name) then return end
        local underlying = NumericCVar(name)
        -- A silent failure can be retried at the next cleanup event.
        if underlying == entry.value then return end
        applied[name] = nil
        -- A previous temporary override may have covered a different saved
        -- value. Recover the effective value without changing the saved one.
        if underlying and underlying ~= entry.previous then
            pcall(C_CVar.SetTempCVar, name, tostring(entry.previous))
        end
    elseif current ~= desired then
        if name == "SoftTargetInteractRange" and current > desired then return end
        -- A successful Lua call can still be ignored by the client.
        if pcall(C_CVar.SetTempCVar, name, tostring(desired)) and NumericCVar(name) == desired then
            applied[name] = { value = desired, previous = current }
        end
    end
end

function Compat.UpdateInteractTargeting(isFishing)
    if not C_CVar or not C_CVar.SetTempCVar or not C_CVar.RemoveTempCVar then
        return
    end
    TemporarySetting("SoftTargetInteractRange", isFishing, 60)
    if Compat.isForever then
        -- Allow a separate interact target without clearing the player's NPC.
        local separateTarget = isFishing and HasSelectedTarget()
        TemporarySetting("SoftTargetWithLocked", separateTarget, 2)
        TemporarySetting("SoftTargetMatchLocked", separateTarget, 0)
    end
end

local minimapDiameters = {
    outdoor = { [0] = 466.6667, 400, 333.3333, 266.6667, 200, 133.3333 },
    indoor = { [0] = 300, 240, 180, 120, 80, 50 },
}

function Compat.GetMinimapViewRadius()
    if C_Minimap and C_Minimap.GetViewRadius then
        return C_Minimap.GetViewRadius()
    end
    local zoom = Minimap:GetZoom()
    if Compat.IsSecret(zoom) then
        return
    end
    local scales = IsIndoors and IsIndoors() and minimapDiameters.indoor or minimapDiameters.outdoor
    local diameter = scales[zoom]
    return diameter and diameter / 2
end

function Compat.IsMinimapRotationIgnored()
    return C_Minimap and C_Minimap.IsRotateMinimapIgnored and C_Minimap.IsRotateMinimapIgnored() or false
end
