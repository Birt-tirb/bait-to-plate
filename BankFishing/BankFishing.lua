local addonName, addon = ...
local displayName = "Bait to Plate"
local compat = addon.Compat
local issecretvalue = compat.IsSecret
local C_Item = compat.Item
local logoTexture = "Interface\\AddOns\\BankFishing\\Logo.tga"
local binding = "CLICK BankFishingCastButton:LeftButton"
addon.binding = binding
local fishingSpellID = 7620
local mainHandSlot = 16
_G["BINDING_NAME_" .. binding] = displayName .. ": Cast / Reel In"

local castButton = CreateFrame("Button", "BankFishingCastButton", UIParent, "SecureActionButtonTemplate")
castButton:SetSize(1, 1)
castButton:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", 0, -1)
castButton:EnableMouse(false)
castButton:RegisterForClicks("AnyUp", "AnyDown")
castButton:SetAttribute("useOnKeyDown", false)

-- Only this frame owns the temporary reel bindings. WoW's state driver can
-- drop them on combat entry, when ordinary addon code cannot edit bindings.
local bindingOwner = CreateFrame("Frame", nil, nil, "SecureHandlerStateTemplate")
if RegisterStateDriver then
    bindingOwner:SetAttribute("_onstate-combat", [[
        if newstate == "locked" then self:ClearBindings() end
    ]])
    RegisterStateDriver(bindingOwner, "combat", "[combat] locked; unlocked")
end

local events = CreateFrame("Frame")
local fishingName
local interactKeys = {}
local waitingForRelease = false
local channelEnded = false
local fishingEnabled = true
local fishingButtonHidden = false
local uiState
local restorePending = false
local pendingPositions = {}

local function SavePosition(frame, key)
    if InCombatLockdown() then
        pendingPositions[key] = frame
        return
    end
    pendingPositions[key] = nil
    frame:StopMovingOrSizing()
    local x, y = frame:GetCenter()
    local parentX, parentY = UIParent:GetCenter()
    if uiState and x and y and parentX and parentY then
        uiState[key] = { x = x - parentX, y = y - parentY }
    end
end

local function RestorePosition(frame, position)
    if type(position) == "table" and type(position.x) == "number" and type(position.y) == "number" then
        frame:ClearAllPoints()
        frame:SetPoint("CENTER", UIParent, "CENTER", position.x, position.y)
    end
end

local function UpdateInteractBindings(keys)
    if InCombatLockdown() then
        return
    end

    local changed = #keys ~= #interactKeys
    for index, key in ipairs(keys) do
        changed = changed or key ~= interactKeys[index]
    end
    if not changed then
        return
    end

    interactKeys = keys
    ClearOverrideBindings(bindingOwner)
    for _, key in ipairs(keys) do
        SetOverrideBinding(bindingOwner, false, key, "INTERACTTARGET")
    end
end

local function IsFishing()
    -- The old channel can still be readable after STOP. Do not let a late
    -- query restart audio, targeting or bindings without a new START.
    if channelEnded then return false end
    local name = UnitChannelInfo("player")
    return not issecretvalue(name) and name ~= nil and name == fishingName
end

local function EnableToolbarDrag(frame, mover, allowLeftButton)
    frame:EnableMouse(true)
    if allowLeftButton then
        frame:RegisterForDrag("LeftButton", "RightButton")
    else
        frame:RegisterForDrag("RightButton")
    end
    frame:SetScript("OnMouseDown", function(self)
        self.toolbarDragged = false
        self.toolbarMoving = false
    end)
    frame:SetScript("OnDragStart", function(self)
        self.toolbarDragged = true
        GameTooltip:Hide()
        if not InCombatLockdown() then
            mover:StartMoving()
            self.toolbarMoving = true
        end
    end)
    frame:SetScript("OnDragStop", function(self)
        if self.toolbarMoving then
            SavePosition(mover, "fishingButton")
        end
        self.toolbarMoving = false
    end)
end

local fishingButton = CreateFrame("Button", "BankFishingScreenButton", UIParent,
    "SecureActionButtonTemplate,UIPanelButtonTemplate")
fishingButton:SetPoint("CENTER", UIParent, "CENTER", 215, -130)
fishingButton:SetSize(132, 32)
fishingButton:SetText("Cast Fishing")
fishingButton:RegisterForClicks("LeftButtonUp")
fishingButton:SetAttribute("useOnKeyDown", false)
fishingButton:SetMovable(true)
fishingButton:SetClampedToScreen(true)
fishingButton:SetClampRectInsets(-6, 126, 6, -20)
fishingButton:SetDontSavePosition(true)
EnableToolbarDrag(fishingButton, fishingButton)
fishingButton:Hide()

-- Cosmetic frames stay attached to the existing secure controls.
local toolbar = CreateFrame("Frame", nil, fishingButton, "BackdropTemplate")
toolbar:SetFrameLevel(math.max(0, fishingButton:GetFrameLevel() - 1))
toolbar:SetPoint("TOPLEFT", fishingButton, "TOPLEFT", -6, 6)
toolbar:SetSize(264, 44)
toolbar:SetBackdrop({
    bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background-Dark",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
    tile = true, tileSize = 32, edgeSize = 14,
    insets = { left = 4, right = 4, top = 4, bottom = 4 },
})
toolbar:SetBackdropColor(1, 1, 1, 0.96)
toolbar:SetBackdropBorderColor(0.72, 0.59, 0.36)
EnableToolbarDrag(toolbar, fishingButton, true)

local function StyleItemButton(button)
    button:GetNormalTexture():SetTexCoord(0.07, 0.93, 0.07, 0.93)
    local border = button:CreateTexture(nil, "ARTWORK")
    border:SetTexture("Interface\\Buttons\\UI-Quickslot2")
    border:SetPoint("CENTER")
    border:SetSize(54, 54)
end

local function RefreshFishingButton()
    local poleEquipped = compat.CanShowFishingControls()
    if not InCombatLockdown() then
        fishingButton:SetShown(fishingEnabled and not fishingButtonHidden and poleEquipped)
    end
    addon.SetPoolPinsEnabled(compat.supportsPoolData and fishingEnabled and uiState ~= nil and uiState.enabled ~= false
        and uiState.showFishingPools ~= false and poleEquipped)
end

local lastReelCheck
local function ShowFishingError(message)
    UIErrorsFrame:AddMessage(displayName .. ": " .. message, 1, 0.82, 0)
end

local function CheckInteractKey()
    if compat.IsInteractKeyEnabled() then
        return true
    end
    ShowFishingError("Enable Interact Key in settings to reel in, or right-click the bobber.")
    return false
end

-- Arm a cast only for the user's release. When Interact is off, the key
-- retains its normal binding but cannot recast over an existing bobber.
castButton:SetScript("PreClick", function(self, _, down)
    if down or not fishingEnabled or InCombatLockdown() then return end
    CheckInteractKey()
    if fishingName and not waitingForRelease and not IsFishing() then
        self:SetAttribute("type", "spell")
    end
end)

local function DisarmAfterClick(self)
    if not InCombatLockdown() then self:SetAttribute("type", nil) end
end
castButton:SetScript("PostClick", DisarmAfterClick)
fishingButton:SetScript("PostClick", DisarmAfterClick)

fishingButton:SetScript("PreClick", function(self)
    if not fishingEnabled or InCombatLockdown() then
        return
    end

    self:SetAttribute("type", nil)
    local interactEnabled = CheckInteractKey()
    if not IsFishing() then
        if fishingName then
            self:SetAttribute("spell", fishingName)
            self:SetAttribute("type", "spell")
        end
        return
    end

    if not interactEnabled then
        lastReelCheck = "Interact Key disabled."
        return
    end

    local interactName = compat.GetNativeInteractName()
    if not interactName then
        lastReelCheck = "On-screen interaction unavailable."
        ShowFishingError("Press your bound Cast / Reel In key or right-click the bobber.")
        return
    end
    local canReel, reason = compat.CanReachBobber()
    lastReelCheck = (reason or "Bobber in range.") .. " " .. compat.InteractTargetingStatus()
    if not canReel then
        ShowFishingError(reason)
        return
    end

    -- Blizzard's Interact button handles a down/up pair as one tap.
    local tap = "/click " .. interactName .. " LeftButton "
    self:SetAttribute("macrotext", "/stopmacro [combat]\n" .. tap .. "1\n" .. tap .. "0")
    self:SetAttribute("type", "macro")
end)

function addon.ToggleFishingButton()
    if fishingEnabled and not InCombatLockdown() then
        fishingButtonHidden = not fishingButtonHidden
        RefreshFishingButton()
    end
end

local function SyncBindings()
    local isFishing = fishingEnabled and IsFishing()
    addon.UpdateFishingAudio(isFishing)
    if not InCombatLockdown() then
        local interact = isFishing and compat.IsInteractKeyEnabled()
        compat.UpdateInteractTargeting(interact)
        local reelLabel = not interact and "Click bobber" or (compat.isForever and "Reel In" or "Use bound key")
        fishingButton:SetText(isFishing and reelLabel or "Cast Fishing")
        UpdateInteractBindings(interact and { GetBindingKey(binding) } or {})
    end
end

local modifiers = { ALT = IsAltKeyDown, CTRL = IsControlKeyDown, SHIFT = IsShiftKeyDown, META = IsMetaKeyDown }

local function HeldInput(key)
    local input = key
    while true do
        local modifier, rest = input:match("^(%u+)%-(.+)$")
        if not modifier then break end
        local isDown = modifiers[modifier]
        if not isDown or not isDown() then return end
        input = rest
    end
    return IsKeyDown(input, true) and input or nil
end

local function CancelReleaseWait()
    events:SetScript("OnUpdate", nil)
    waitingForRelease = false
end

-- Channel information and temporary targeting settings can lag the start
-- event. Recheck once on the next frame, independently of a held reel key.
local channelCheck = CreateFrame("Frame")
local function CancelChannelCheck()
    channelCheck:SetScript("OnUpdate", nil)
end

local function RecheckChannel()
    CancelChannelCheck()
    if fishingEnabled and not InCombatLockdown() and IsFishing() then
        CancelReleaseWait()
        SyncBindings()
    end
end

local function WaitForRelease()
    if not fishingEnabled or waitingForRelease then
        return
    end
    -- Check the whole chord at channel end. If Ctrl is released before W,
    -- still wait for W up, but plain movement must never hold Ctrl+W open.
    local held = {}
    for _, key in ipairs({ GetBindingKey(binding) }) do
        held[key] = HeldInput(key)
    end
    compat.UpdateInteractTargeting(false)
    if not InCombatLockdown() then
        fishingButton:SetText("Cast Fishing")
    end
    waitingForRelease = true
    events:SetScript("OnUpdate", function()
        -- Keep only the held overrides through key up, preventing a second cast.
        for key, input in pairs(held) do
            if not IsKeyDown(input, true) then held[key] = nil end
        end
        if next(held) then
            local remaining = {}
            for _, key in ipairs(interactKeys) do
                if held[key] then remaining[#remaining + 1] = key end
            end
            UpdateInteractBindings(remaining)
            return
        end
        CancelReleaseWait()
        SyncBindings()
    end)
end

events:SetScript("OnEvent", function(_, event, slot)
    if event == "PLAYER_REGEN_ENABLED" then
        -- Reconcile the local cache with the secure combat handler.
        UpdateInteractBindings({})
        for key, frame in pairs(pendingPositions) do
            SavePosition(frame, key)
        end
    end
    if event == "PLAYER_LOGOUT" or event == "PLAYER_LEAVING_WORLD" or event == "PLAYER_REGEN_DISABLED" then
        channelEnded = true
        CancelChannelCheck()
        CancelReleaseWait()
        if event == "PLAYER_REGEN_DISABLED" then
            fishingButton:SetText("In combat")
        else
            UpdateInteractBindings({})
        end
        compat.UpdateInteractTargeting(false)
        return
    end
    if event == "UNIT_SPELLCAST_CHANNEL_STOP" or event == "UNIT_SPELLCAST_INTERRUPTED" then
        channelEnded = true
        CancelChannelCheck()
        if not InCombatLockdown() then WaitForRelease() end
        return
    end
    if event == "PLAYER_TARGET_CHANGED" then
        if fishingEnabled and not waitingForRelease and not InCombatLockdown() and IsFishing() then
            compat.UpdateInteractTargeting(compat.IsInteractKeyEnabled())
        end
        return
    end
    if event == "UNIT_SPELLCAST_CHANNEL_START" then
        channelEnded = false
    end
    if event == "UNIT_SPELLCAST_CHANNEL_START" and fishingEnabled and not InCombatLockdown() then
        channelCheck:SetScript("OnUpdate", RecheckChannel)
        if waitingForRelease and IsFishing() then CancelReleaseWait() end
    end

    if event == "PLAYER_EQUIPMENT_CHANGED" then
        if slot == mainHandSlot or compat.isRetail then
            RefreshFishingButton()
        end
        return
    end

    if InCombatLockdown() then
        return
    end

    if event == "PLAYER_LOGIN" or event == "PLAYER_ENTERING_WORLD" or event == "PLAYER_REGEN_ENABLED"
        or event == "SPELLS_CHANGED" or event == "SKILL_LINES_CHANGED" then
        RefreshFishingButton()
    end

    if event == "PLAYER_LOGIN" or event == "SPELLS_CHANGED" or event == "PLAYER_REGEN_ENABLED" then
        local name = compat.GetSpellName(fishingSpellID)
        if name and name ~= fishingName then
            fishingName = name
            castButton:SetAttribute("spell", name)
        end
    end

    if restorePending and (event == "PLAYER_LOGIN" or event == "PLAYER_REGEN_ENABLED") then
        addon.RestoreUIState()
    end

    if not waitingForRelease then
        SyncBindings()
    end
end)

events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("PLAYER_ENTERING_WORLD")
events:RegisterEvent("PLAYER_LEAVING_WORLD")
if compat.isForever then events:RegisterEvent("PLAYER_TARGET_CHANGED") end
events:RegisterEvent("PLAYER_LOGOUT")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:RegisterEvent("PLAYER_REGEN_ENABLED")
events:RegisterEvent("PLAYER_EQUIPMENT_CHANGED")
events:RegisterEvent("SPELLS_CHANGED")
events:RegisterEvent("SKILL_LINES_CHANGED")
events:RegisterEvent("UPDATE_BINDINGS")
events:RegisterUnitEvent("UNIT_SPELLCAST_CHANNEL_START", "player")
events:RegisterUnitEvent("UNIT_SPELLCAST_CHANNEL_STOP", "player")
events:RegisterUnitEvent("UNIT_SPELLCAST_INTERRUPTED", "player")

-- Catch stats window
do
    local stats = CreateFrame("Frame", nil, UIParent, "BackdropTemplate")
    stats:Hide()
    stats:SetPoint("CENTER", UIParent, "CENTER", 425, -145)
    stats:SetSize(360, 420)
    stats:SetFrameStrata("MEDIUM")
    stats:SetClampedToScreen(true)
    stats:SetMovable(true)
    stats:SetDontSavePosition(true)
    stats:EnableMouse(true)
    stats:RegisterForDrag("LeftButton")
    local function StartJournalDrag()
        stats.journalMoving = false
        if not InCombatLockdown() then
            stats:StartMoving()
            stats.journalMoving = true
        end
    end
    local function StopJournalDrag()
        if stats.journalMoving then
            SavePosition(stats, "statsWindow")
        end
        stats.journalMoving = false
    end
    stats:SetScript("OnDragStart", StartJournalDrag)
    stats:SetScript("OnDragStop", StopJournalDrag)
    stats:SetBackdrop({
        bgFile = "Interface\\Buttons\\WHITE8X8",
        edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border",
        tile = true, tileSize = 32, edgeSize = 32,
        insets = { left = 11, right = 11, top = 11, bottom = 11 },
    })
    stats:SetBackdropColor(0.055, 0.042, 0.027, 1)
    stats:SetBackdropBorderColor(1, 0.92, 0.76)

    local function SetStatsShown(shown)
        if InCombatLockdown() then
            ShowFishingError("You can open or close the journal after combat.")
            return
        end
        stats:SetShown(shown)
    end

    local close = CreateFrame("Button", nil, stats, "UIPanelCloseButton")
    close:SetPoint("TOPRIGHT", -3, -3)
    close:SetScript("OnClick", function()
        SetStatsShown(false)
    end)

    local function MakeLine(parent, font, x, y, width)
        local line = parent:CreateFontString(nil, "ARTWORK", font)
        line:SetPoint("TOPLEFT", x, y)
        line:SetWidth(width)
        line:SetWordWrap(false)
        line:SetJustifyH("LEFT")
        return line
    end

    local function MakeFill(parent, x, y, width, height, r, g, b, alpha)
        local fill = parent:CreateTexture(nil, "BACKGROUND")
        fill:SetPoint("TOPLEFT", x, y)
        fill:SetSize(width, height)
        fill:SetColorTexture(r, g, b, alpha)
        return fill
    end

    local function MakeIcon(parent, x, y, size, file)
        local icon = parent:CreateTexture(nil, "ARTWORK")
        icon:SetPoint("TOPLEFT", x, y)
        icon:SetSize(size, size)
        icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
        icon:SetTexture(file)
        local border = parent:CreateTexture(nil, "OVERLAY")
        border:SetTexture("Interface\\Common\\WhiteIconFrame")
        border:SetPoint("CENTER", icon, "CENTER")
        border:SetSize(size + 2, size + 2)
        border:SetVertexColor(0.70, 0.57, 0.35)
        icon.border = border
        return icon
    end

    local function MakePanel(parent, x, y, width, height, r, g, b, alpha)
        MakeFill(parent, x, y, width, height, r, g, b, alpha)
        MakeFill(parent, x, y, width, 1, 0.63, 0.49, 0.25, 0.55)
        MakeFill(parent, x, y - height + 1, width, 1, 0.63, 0.49, 0.25, 0.35)
    end

    local function MakeSection()
        local section = CreateFrame("Frame", nil, stats)
        section:SetAllPoints(stats)
        return section
    end

    MakeIcon(stats, 20, -19, 36, logoTexture)
    MakeLine(stats, "GameFontNormalLarge", 66, -21, 247):SetText(displayName)
    local subtitle = MakeLine(stats, "GameFontHighlightSmall", 66, -43, 247)
    subtitle:SetTextColor(0.78, 0.73, 0.63)
    subtitle:SetText("Catch journal & cooking guide")
    MakeFill(stats, 18, -63, 324, 1, 0.63, 0.49, 0.25, 0.65)

    local dashboard = MakeSection()
    local function MakeMetric(x, label)
        MakePanel(dashboard, x, -109, 157, 58, 0.16, 0.12, 0.07, 0.85)
        local caption = MakeLine(dashboard, "GameFontHighlightSmall", x + 10, -119, 137)
        caption:SetTextColor(0.82, 0.76, 0.64)
        caption:SetText(label)
        return MakeLine(dashboard, "GameFontNormalLarge", x + 10, -139, 137)
    end

    local totalMetric = MakeMetric(18, "FISH & OTHER CATCHES")
    local typesMetric = MakeMetric(185, "CATCH TYPES")
    local function MakeCatchLine(y, label)
        local row = CreateFrame("Frame", nil, dashboard)
        row:SetPoint("TOPLEFT", 18, y)
        row:SetSize(324, 24)
        local icon = MakeIcon(row, 3, 0, 24)
        local caption = MakeLine(row, "GameFontNormalSmall", 36, -6, 48)
        caption:SetText(label)
        local value = MakeLine(row, "GameFontHighlight", 87, -5, 234)
        return { frame = row, icon = icon, value = value }
    end
    local latest = MakeCatchLine(-181, "Latest")
    local first = MakeCatchLine(-213, "First")
    MakeFill(dashboard, 18, -248, 324, 1, 0.63, 0.49, 0.25, 0.45)
    MakeLine(dashboard, "GameFontNormalSmall", 21, -258, 300):SetText("TOP CATCHES")

    local rows = {}
    for index = 1, 5 do
        local y = -277 - (index - 1) * 22
        local row = CreateFrame("Frame", nil, dashboard)
        row:SetPoint("TOPLEFT", 18, y)
        row:SetSize(324, 20)
        MakeFill(row, 0, 0, 324, 20, 0.12, 0.10, 0.07, 0.8)
        local bar = MakeFill(row, 0, 0, 1, 20, 0.38, 0.28, 0.10, 0.8)
        local quantity = MakeLine(row, "GameFontNormalSmall", 280, -4, 35)
        quantity:SetJustifyH("RIGHT")
        rows[index] = {
            frame = row, bar = bar, quantity = quantity,
            icon = MakeIcon(row, 4, -2, 15),
            name = MakeLine(row, "GameFontHighlightSmall", 27, -4, 245),
        }
    end
    local empty = MakeLine(dashboard, "GameFontHighlightSmall", 21, -285, 318)
    empty:SetText("Loot a catch to start filling the journal.")
    local footer = MakeLine(dashboard, "GameFontHighlightSmall", 21, -393, 318)
    footer:SetTextColor(0.67, 0.62, 0.53)

    local cooking = MakeSection()
    cooking:Hide()
    local parchment = MakeFill(cooking, 16, -103, 328, 280, 0.84, 0.76, 0.59, 1)
    if C_Texture and C_Texture.GetAtlasInfo and C_Texture.GetAtlasInfo("QuestBG-Parchment") then
        parchment:SetAtlas("QuestBG-Parchment")
    end
    local cookingSummary = MakeLine(cooking, "GameFontNormal", 25, -115, 309)
    cookingSummary:SetTextColor(0.26, 0.15, 0.05)
    local cookingHint = MakeLine(cooking, "GameFontHighlightSmall", 25, -136, 309)
    cookingHint:SetTextColor(0.35, 0.26, 0.16)
    cookingHint:SetWordWrap(true)

    local recipes = addon.CookingRecipes
    local ingredientNames = addon.CookingIngredientNames
    local recipeSources = addon.CookingRecipeSources
    local recipeByCatch = {}
    for _, recipe in ipairs(recipes) do
        recipeByCatch[recipe[5]] = recipe
    end

    local function GetCookingSkill()
        return compat.GetCookingSkill()
    end

    local function GetRecipeKnowledge()
        local guid = UnitGUID("player")
        if type(BankFishingDB) ~= "table" or issecretvalue(guid) or not guid then
            return
        end
        if type(BankFishingDB.cookingKnown) ~= "table" then
            BankFishingDB.cookingKnown = {}
        end
        local known = BankFishingDB.cookingKnown[guid]
        if type(known) ~= "table" then
            known = {}
            BankFishingDB.cookingKnown[guid] = known
        end
        compat.RecheckLegacyCooking(recipes, known)
        return known
    end

    local function ScanCookingRecipes()
        local known = GetRecipeKnowledge()
        if known then
            compat.ScanCookingRecipes(recipes, known)
        end
    end

    local function TooltipSection(title)
        GameTooltip:AddLine(" ")
        GameTooltip:AddLine(title, 1, 0.82, 0)
    end

    local function RecipeStatus(entry)
        if entry.known then
            return "Learned"
        elseif entry.hasScroll then
            return "Recipe in bags"
        elseif entry.known == nil then
            return "Check recipe"
        end
        return entry.scroll and "Recipe missing" or "Visit trainer"
    end

    local hoveredRow
    local function OwnsTooltip(row)
        return hoveredRow == row and (not GameTooltip.IsOwned or GameTooltip:IsOwned(row))
    end

    local function HideTooltip(row)
        if OwnsTooltip(row) then
            GameTooltip:Hide()
        end
        if hoveredRow == row then
            hoveredRow = nil
        end
    end

    local function ShowRecipeTooltip(row)
        local entry = row.entry
        if not entry then
            return
        end
        hoveredRow = row
        GameTooltip:SetOwner(row, "ANCHOR_LEFT")
        GameTooltip:SetText(entry.name)
        TooltipSection("Requirements")
        GameTooltip:AddDoubleLine("Cooking skill", tostring(entry.skill), 1, 1, 1, 1, 1, 1)
        GameTooltip:AddDoubleLine("Station", entry.station, 1, 1, 1, 1, 1, 1)
        GameTooltip:AddDoubleLine("Recipe", RecipeStatus(entry), 1, 1, 1, 1, 0.80, 0.43)
        if entry.known == nil then
            GameTooltip:AddLine(entry.checked and "Check your Cooking list and filters."
                or "Open Cooking to check if you know it.", 1, 1, 1, true)
        end

        TooltipSection("Ingredients per craft")
        GameTooltip:AddDoubleLine("Ingredient", "In bags / Needed", 0.70, 0.74, 0.74, 0.70, 0.74, 0.74)
        for _, item in ipairs(entry.ingredients) do
            local name = C_Item.GetItemNameByID(item.id) or ingredientNames[item.id]
            local quantity = ("%d / %d"):format(item.have, item.need)
            local missing = item.need - item.have
            if missing > 0 then
                GameTooltip:AddDoubleLine(name, quantity .. ("  (need %d more)"):format(missing), 1, 1, 1, 1, 0.58, 0.40)
            else
                GameTooltip:AddDoubleLine(name, quantity, 1, 1, 1, 0.58, 0.88, 0.71)
            end
        end
        local sources = recipeSources[entry.id]
        if sources then
            TooltipSection("Where to get the recipe")
            for _, source in ipairs(sources) do
                GameTooltip:AddLine(source, 1, 1, 1, true)
            end
        end
        GameTooltip:Show()
    end

    local cookingRows = {}
    for index = 1, 5 do
        local row = CreateFrame("Frame", nil, cooking)
        row:SetPoint("TOPLEFT", 23, -159 - (index - 1) * 43)
        row:SetSize(314, 40)
        row:EnableMouse(true)
        MakeFill(row, 0, 0, 314, 40, 0.28, 0.18, 0.07, index % 2 == 1 and 0.10 or 0.04)
        row.icon = MakeIcon(row, 5, -5, 30)
        row.name = MakeLine(row, "GameFontHighlight", 44, -5, 263)
        row.name:SetTextColor(0.20, 0.12, 0.04)
        row.status = MakeLine(row, "GameFontHighlightSmall", 44, -23, 263)
        row:SetScript("OnEnter", ShowRecipeTooltip)
        row:SetScript("OnLeave", HideTooltip)
        row:SetScript("OnHide", HideTooltip)
        cookingRows[index] = row
    end

    local previous = CreateFrame("Button", nil, cooking, "UIPanelButtonTemplate")
    previous:SetPoint("TOPLEFT", 18, -385)
    previous:SetSize(60, 22)
    previous:SetText("Prev")
    local nextPage = CreateFrame("Button", nil, cooking, "UIPanelButtonTemplate")
    nextPage:SetPoint("TOPLEFT", 82, -385)
    nextPage:SetSize(60, 22)
    nextPage:SetText("Next")
    local pageText = MakeLine(cooking, "GameFontHighlightSmall", 150, -392, 65)
    local openCooking = CreateFrame("Button", nil, cooking, "SecureActionButtonTemplate,UIPanelButtonTemplate")
    openCooking:SetPoint("TOPLEFT", 224, -385)
    openCooking:SetSize(118, 22)
    openCooking:SetText("Open Cooking")
    openCooking:RegisterForClicks("LeftButtonUp")
    openCooking:SetAttribute("useOnKeyDown", false)
    compat.ConfigureCookingButton(openCooking)
    openCooking:SetScript("PostClick", function()
        compat.OpenCooking()
    end)
    openCooking:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_LEFT")
        GameTooltip:SetText("Open Cooking")
        GameTooltip:AddLine("Opens WoW's Cooking window and checks your recipes.", 1, 1, 1, true)
        TooltipSection("Cooking basics")
        GameTooltip:AddLine("Craft near the station shown on the recipe.", 1, 1, 1, true)
        GameTooltip:AddLine("Starter foods: Charred Wolf Meat and Herb Baked Egg.", 1, 1, 1, true)
        GameTooltip:AddLine("Check finished food for level and Well Fed effects.", 1, 1, 1, true)
        GameTooltip:Show()
    end)
    openCooking:SetScript("OnLeave", function()
        GameTooltip:Hide()
    end)

    -- Share the same character, skill and bag checks between the Cooking
    -- list and a single hovered catch. Counts live only for this refresh.
    local function RecipeReader(skill)
        local known = GetRecipeKnowledge() or {}
        local bagCounts = {}
        local function CountItem(itemID)
            if not bagCounts[itemID] then
                bagCounts[itemID] = C_Item.GetItemCount(itemID, false, false, false, false)
            end
            return bagCounts[itemID]
        end
        local function ReadRecipe(recipe)
            local id, required, name, scroll, fish, extras, oven = unpack(recipe, 1, 7)
            local learned = known[id]
            if type(learned) ~= "boolean" then
                learned = nil
            end
            -- The character can learn a recipe while the add-on is unloaded.
            if learned ~= true and compat.IsSpellKnown(id) then
                learned = true
                known[id] = true
            end
            local fishCount = CountItem(fish)
            local ingredients = { { id = fish, have = fishCount, need = 1 } }
            local portions = fishCount
            for _, reagent in ipairs(extras or {}) do
                local itemID, amount = unpack(reagent)
                local have = CountItem(itemID)
                ingredients[#ingredients + 1] = { id = itemID, have = have, need = amount }
                portions = math.min(portions, math.floor(have / amount))
            end
            return {
                id = id, skill = required, name = name, fish = fish, fishCount = fishCount,
                ingredients = ingredients, portions = portions, known = learned, checked = known.checked == true,
                canCook = learned == true and skill ~= nil and skill >= required and portions > 0,
                scroll = scroll, hasScroll = learned ~= true and scroll and CountItem(scroll) > 0,
                oven = oven, station = oven and "an Iron Oven" or "a cooking fire",
            }
        end
        return ReadRecipe, known.checked
    end

    local page = 1
    local function RefreshCooking()
        local skill, maximum = GetCookingSkill()
        local readRecipe, checked = RecipeReader(skill)
        local available, ready = {}, 0
        for _, recipe in ipairs(recipes) do
            local entry = readRecipe(recipe)
            available[#available + 1] = entry
            if entry.canCook then ready = ready + 1 end
        end
        table.sort(available, function(a, b)
            if a.canCook ~= b.canCook then
                return a.canCook
            end
            if (a.fishCount > 0) ~= (b.fishCount > 0) then
                return a.fishCount > 0
            end
            if a.skill ~= b.skill then
                return a.skill < b.skill
            end
            return a.name < b.name
        end)

        if skill == nil then
            cookingSummary:SetText(addon.CookingGuideName .. " skill unknown")
            cookingHint:SetText("Open Cooking or expand Secondary Skills to check.")
        elseif skill == 0 then
            cookingSummary:SetText(addon.CookingGuideName .. " untrained")
            cookingHint:SetText("Learn Cooking from a trainer to get started.")
        else
            cookingSummary:SetText(("%s %d / %d  |  %d ready"):format(addon.CookingGuideName, skill, maximum, ready))
            cookingHint:SetText(checked == true and "Hover a recipe for ingredients and requirements."
                or "Open Cooking to check your learned recipes.")
        end
        openCooking:SetEnabled(skill ~= 0)
        local pages = math.ceil(#available / #cookingRows)
        page = math.min(math.max(1, page), pages)
        previous:SetEnabled(page > 1)
        nextPage:SetEnabled(page < pages)
        pageText:SetText(("%d / %d"):format(page, pages))

        for index, row in ipairs(cookingRows) do
            local entry = available[(page - 1) * #cookingRows + index]
            row.entry = entry
            row:SetShown(entry ~= nil)
            if entry then
                row.icon:SetTexture(C_Item.GetItemIconByID(entry.fish) or 134400)
                row.name:SetText(entry.name)
                if entry.canCook then
                    row.status:SetText(("Can make %d"):format(entry.portions))
                    row.status:SetTextColor(0.10, 0.36, 0.13)
                else
                    local status
                    if skill == nil then
                        status = "Requires Cooking " .. entry.skill
                    elseif skill < entry.skill then
                        status = "Needs Cooking " .. entry.skill
                    elseif entry.known ~= true then
                        status = RecipeStatus(entry)
                    else
                        status = entry.fishCount == 0 and "No fish in bags" or "Missing ingredients"
                    end
                    row.status:SetText(status)
                    row.status:SetTextColor(0.52, 0.20, 0.07)
                end
                if OwnsTooltip(row) then
                    ShowRecipeTooltip(row)
                end
            end
        end
    end

    local session = { items = {}, total = 0 }
    local history = { items = {}, total = 0 }
    local showingHistory = false

    local readyColor = { 0.58, 0.88, 0.71 }
    local missingColor = { 1, 0.58, 0.40 }
    local function AddCatchRecipe(entry, skill)
        GameTooltip:AddLine(" ")
        GameTooltip:AddDoubleLine(entry.name, entry.oven and "Iron Oven" or "", 1, 0.82, 0, 1, 0.82, 0)
        local trained = skill ~= nil and skill >= entry.skill
        local requirement = trained and ("Cooking " .. entry.skill) or ("Needs Cooking " .. entry.skill)
        if skill == nil then requirement = "Requires Cooking " .. entry.skill end
        local status = RecipeStatus(entry)
        if entry.known == nil and not entry.hasScroll then
            status = skill == 0 and "Untrained" or (entry.checked and "Check recipe list" or "Open Cooking to check")
        end
        GameTooltip:AddDoubleLine(requirement, status, 1, trained and 1 or 0.65, trained and 1 or 0.4,
            unpack(entry.known and readyColor or missingColor))
        if trained and entry.known then
            GameTooltip:AddDoubleLine("Can cook now", tostring(entry.portions), 1, 1, 1,
                unpack(entry.canCook and readyColor or missingColor))
        end

        -- The Cooking tab lists ingredients for one craft. Here, show what
        -- is missing to finish the fish in the player's bags.
        local label = entry.fishCount == 1 and "Missing" or ("For all " .. entry.fishCount)
        for index = 2, #entry.ingredients do
            local item = entry.ingredients[index]
            local missing = entry.fishCount * item.need - item.have
            if missing > 0 then
                local name = C_Item.GetItemNameByID(item.id) or ingredientNames[item.id]
                GameTooltip:AddDoubleLine(label, ("%d more %s"):format(missing, name), 1, 1, 1, unpack(missingColor))
                label = ""
            end
        end
    end

    local function ShowCatchTooltip(row)
        local catch = row.catch
        if not catch or stats.journalMoving then
            HideTooltip(row)
            return
        end
        local id = tonumber(catch.id)
        local recipe = recipeByCatch[id]
        local entry, skill
        if recipe then
            skill = GetCookingSkill()
            local readRecipe = RecipeReader(skill)
            entry = readRecipe(recipe)
        end
        local count = entry and entry.fishCount or C_Item.GetItemCount(id, false, false, false, false)
        local item = (showingHistory and history or session).items[catch.id]
        hoveredRow = row
        GameTooltip:SetOwner(row, "ANCHOR_LEFT")
        GameTooltip:SetText(catch.name)
        if item then
            GameTooltip:AddDoubleLine(showingHistory and "Caught all-time" or "Caught this session",
                tostring(item.total), 1, 1, 1, 1, 1, 1)
        end
        GameTooltip:AddDoubleLine("In bags", tostring(count), 1, 1, 1, 1, 1, 1)
        if entry then AddCatchRecipe(entry, skill) end
        GameTooltip:Show()
    end

    local function RefreshCatchTooltip()
        if hoveredRow and dashboard:IsVisible() and OwnsTooltip(hoveredRow) then
            ShowCatchTooltip(hoveredRow)
        end
    end

    local function EnableCatchTooltip(row)
        row:EnableMouse(true)
        row:SetScript("OnEnter", ShowCatchTooltip)
        row:SetScript("OnLeave", HideTooltip)
        row:SetScript("OnHide", HideTooltip)
        row:RegisterForDrag("LeftButton")
        row:SetScript("OnDragStart", function(self)
            HideTooltip(self)
            StartJournalDrag()
        end)
        row:SetScript("OnDragStop", StopJournalDrag)
    end
    EnableCatchTooltip(first.frame)
    EnableCatchTooltip(latest.frame)
    for _, row in ipairs(rows) do EnableCatchTooltip(row.frame) end

    previous:SetScript("OnClick", function()
        page = page - 1
        RefreshCooking()
    end)
    nextPage:SetScript("OnClick", function()
        page = page + 1
        RefreshCooking()
    end)
    cooking:SetScript("OnShow", function()
        page = 1
        ScanCookingRecipes()
        RefreshCooking()
    end)
    cooking:RegisterEvent("BAG_UPDATE_DELAYED")
    cooking:RegisterEvent("SKILL_LINES_CHANGED")
    cooking:RegisterEvent("NEW_RECIPE_LEARNED")
    cooking:RegisterEvent("TRADE_SKILL_SHOW")
    cooking:RegisterEvent("TRADE_SKILL_LIST_UPDATE")
    cooking:RegisterEvent("TRADE_SKILL_DATA_SOURCE_CHANGED")
    cooking:SetScript("OnEvent", function(self, event, recipeID)
        if event == "NEW_RECIPE_LEARNED" then
            local known = GetRecipeKnowledge()
            if known and recipeID and not issecretvalue(recipeID) then
                for _, recipe in ipairs(recipes) do
                    if recipe[1] == recipeID then
                        known[recipeID] = true
                        break
                    end
                end
            end
        elseif event ~= "BAG_UPDATE_DELAYED" and event ~= "SKILL_LINES_CHANGED" then
            ScanCookingRecipes()
        end
        if self:IsVisible() then
            RefreshCooking()
        else
            RefreshCatchTooltip()
        end
    end)

    local pending = {}

    local function PositiveInteger(value)
        local number = tonumber(value)
        if number and number > 0 and number < math.huge and number == math.floor(number) then
            return number
        end
    end

    local function SavedItemID(value)
        local number = PositiveInteger(value)
        if number and number <= 2147483647 then
            return tostring(number)
        end
    end

    local function RestoreHistory()
        if type(BankFishingDB) == "table" then
            history = BankFishingDB
        else
            BankFishingDB = history
        end
        if type(history.ui) ~= "table" then
            history.ui = {}
        end

        -- Isolate unreadable records without nesting copies of the saved database.
        local function Preserve(key, value)
            if type(history.recovery) ~= "table" then
                history.recovery = {}
            end
            history.recovery[key] = value
        end

        local items, subtotal = {}, 0
        if type(history.items) == "table" then
            for key, item in pairs(history.items) do
                local id = SavedItemID(key)
                local total = type(item) == "table" and PositiveInteger(item.total)
                if id and total and (not items[id] or items[id].total < total) then
                    if items[id] then
                        Preserve("item:" .. id, items[id])
                    end
                    if type(item.name) ~= "string" or item.name == "" or item.name == "Item #" .. id then
                        item.name = C_Item.GetItemNameByID(tonumber(id)) or ("Item #" .. id)
                    end
                    item.icon = PositiveInteger(item.icon)
                    item.total = total
                    items[id] = item
                else
                    Preserve("item:" .. tostring(key), item)
                end
            end
        elseif history.items ~= nil then
            Preserve("items", history.items)
        end
        history.items = items
        for _, item in pairs(items) do
            subtotal = subtotal + item.total
        end
        -- A valid aggregate can include catches whose individual rows are damaged.
        history.total = math.max(PositiveInteger(history.total) or 0, subtotal)
        for _, key in ipairs({ "first", "latest" }) do
            local entry = history[key]
            if entry ~= nil then
                local id = type(entry) == "table" and SavedItemID(entry.id)
                local quantity = id and PositiveInteger(entry.quantity)
                if quantity and (type(entry.name) == "string" or items[id]) then
                    entry.id, entry.quantity = id, quantity
                    entry.icon = PositiveInteger(entry.icon)
                    if type(entry.name) ~= "string" or entry.name == "" or entry.name == "Item #" .. id then
                        entry.name = (items[id] and items[id].name) or C_Item.GetItemNameByID(tonumber(id))
                            or ("Item #" .. id)
                    end
                else
                    Preserve(key, entry)
                    history[key] = nil
                end
            end
        end
    end

    local function RefreshStats()
        local view = showingHistory and history or session
        local ranked = {}
        for id, item in pairs(view.items) do
            ranked[#ranked + 1] = { id = id, name = item.name, total = item.total, icon = item.icon }
        end
        table.sort(ranked, function(a, b)
            if a.total == b.total then
                return a.name < b.name
            end
            return a.total > b.total
        end)

        local function ShowCatch(line, entry)
            line.frame.catch = entry
            line.icon:SetShown(entry ~= nil)
            line.icon.border:SetShown(entry ~= nil)
            if entry then
                line.icon:SetTexture(entry.icon or C_Item.GetItemIconByID(tonumber(entry.id)) or 134400)
                line.value:SetText(entry.quantity .. " x " .. entry.name)
            else
                line.value:SetText("No catch yet")
            end
        end
        totalMetric:SetText(tostring(view.total))
        typesMetric:SetText(tostring(#ranked))
        ShowCatch(latest, view.latest)
        ShowCatch(first, view.first)
        empty:SetShown(#ranked == 0)
        for index, row in ipairs(rows) do
            local item = ranked[index]
            row.frame.catch = item
            row.frame:SetShown(item ~= nil)
            if item then
                row.icon:SetTexture(item.icon or C_Item.GetItemIconByID(tonumber(item.id)) or 134400)
                row.name:SetText(item.name)
                row.quantity:SetText(tostring(item.total))
                row.bar:SetWidth(math.max(1, 324 * item.total / ranked[1].total))
            end
        end
        local others = #ranked - #rows
        local period = showingHistory and "Saved across sessions" or "Session starts on reload or login"
        footer:SetText(others > 0 and ("+" .. others .. " other item types") or period)
        RefreshCatchTooltip()
    end

    local tabs = {}
    for index, label in ipairs({ "Session", "All-Time", "Cooking" }) do
        local tab = CreateFrame("Button", nil, stats, "UIPanelButtonTemplate")
        tab:SetPoint("TOPLEFT", 18 + (index - 1) * 110, -73)
        tab:SetSize(104, 23)
        tab:SetText(label)
        tab:SetScript("OnClick", function()
            if InCombatLockdown() then
                ShowFishingError("You can change journal tabs after combat.")
                return
            end
            for buttonIndex, button in ipairs(tabs) do
                button:SetEnabled(buttonIndex ~= index)
            end
            showingHistory = index == 2
            dashboard:SetShown(index ~= 3)
            cooking:SetShown(index == 3)
            RefreshStats()
        end)
        tabs[index] = tab
    end
    tabs[1]:Disable()

    local function SnapshotFishingLoot(changedSlot)
        local fishingLoot = IsFishingLoot()
        if issecretvalue(fishingLoot) or not fishingLoot then
            return
        end
        local count = GetNumLootItems()
        if issecretvalue(count) or not count or issecretvalue(changedSlot)
            or (changedSlot and (changedSlot < 1 or changedSlot > count)) then
            return
        end
        for slot = changedSlot or 1, changedSlot or count do
            local link = GetLootSlotLink(slot)
            local id = not issecretvalue(link) and link and link:match("|Hitem:(%d+)")
            if id and pending[slot] ~= false then
                local icon, name, quantity = GetLootSlotInfo(slot)
                if not issecretvalue(name) and name and not issecretvalue(quantity) and quantity and quantity > 0 then
                    local safeIcon = not issecretvalue(icon) and type(icon) == "number" and icon or nil
                    pending[slot] = { id = id, name = name, quantity = quantity, icon = safeIcon }
                end
            end
        end
    end

    local function RecordCatch(view, entry)
        local item = view.items[entry.id]
        if not item then
            item = { total = 0 }
            view.items[entry.id] = item
        end
        -- A fresh catch can repair a placeholder or a name from a different locale.
        item.name, item.icon = entry.name, entry.icon
        item.total = item.total + entry.quantity
        view.total = view.total + entry.quantity
        view.first = view.first or entry
        if view.first.id == entry.id then
            view.first.name, view.first.icon = entry.name, entry.icon or view.first.icon
        end
        view.latest = entry
    end

    stats:RegisterEvent("ADDON_LOADED")
    stats:RegisterEvent("LOOT_READY")
    stats:RegisterEvent("LOOT_OPENED")
    stats:RegisterEvent("LOOT_SLOT_CHANGED")
    stats:RegisterEvent("LOOT_SLOT_CLEARED")
    stats:RegisterEvent("LOOT_CLOSED")
    stats:SetScript("OnEvent", function(_, event, slot)
        if event == "ADDON_LOADED" then
            if slot == addonName then
                RestoreHistory()
                uiState = history.ui
                -- A reload in combat can delay the UI restore. Respect the
                -- saved tracking preference as soon as the database is ready.
                fishingEnabled = uiState.enabled ~= false
                restorePending = true
                stats:UnregisterEvent("ADDON_LOADED")
                RefreshStats()
            end
        elseif not fishingEnabled then
            return
        elseif event == "LOOT_READY" or event == "LOOT_OPENED" then
            SnapshotFishingLoot()
        elseif event == "LOOT_SLOT_CHANGED" then
            -- The link can become readable after LOOT_OPENED. Only a clear counts.
            SnapshotFishingLoot(slot)
        elseif event == "LOOT_CLOSED" then
            pending = {}
        else
            if issecretvalue(slot) then
                return
            end
            local entry = pending[slot]
            if not entry then
                return
            end
            pending[slot] = false
            local previousItem = history.items[entry.id]
            if entry.name == "" then
                entry.name = (previousItem and previousItem.name) or C_Item.GetItemNameByID(tonumber(entry.id))
                    or ("Item #" .. entry.id)
            end
            entry.icon = PositiveInteger(entry.icon) or (previousItem and previousItem.icon)
            RecordCatch(session, entry)
            RecordCatch(history, entry)
            RefreshStats()
        end
    end)

    function addon.ToggleStats()
        -- Explicit journal requests never enable the toolbar or loot tracking.
        SetStatsShown(not stats:IsShown())
    end

    function addon.ShowCatchStats(enabled)
        pending = {}
        SetStatsShown(enabled)
    end

    function addon.RestoreStatsPosition()
        RestorePosition(stats, uiState.statsWindow)
    end

    RefreshStats()
end

local minimapButton = CreateFrame("Button", "BankFishingMinimapButton", Minimap)
minimapButton:SetSize(31, 31)
minimapButton:SetFrameLevel(Minimap:GetFrameLevel() + 8)
minimapButton:RegisterForClicks("LeftButtonUp", "RightButtonUp")
minimapButton:RegisterForDrag("RightButton")
minimapButton:SetNormalTexture(logoTexture)
local minimapIcon = minimapButton:GetNormalTexture()
minimapIcon:ClearAllPoints()
minimapIcon:SetPoint("CENTER")
minimapIcon:SetSize(18, 18)
minimapIcon:SetTexCoord(0.05, 0.95, 0.05, 0.95)
local minimapBackground = minimapButton:CreateTexture(nil, "BACKGROUND")
minimapBackground:SetTexture("Interface\\Minimap\\UI-Minimap-Background")
minimapBackground:SetSize(24, 24)
minimapBackground:SetPoint("CENTER")
local minimapBorder = minimapButton:CreateTexture(nil, "OVERLAY")
minimapBorder:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
minimapBorder:SetSize(50, 50)
minimapBorder:SetPoint("TOPLEFT", minimapButton, "TOPLEFT", 0, 0)
minimapButton:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")

local defaultMinimapAngle = math.rad(225)
local function PositionMinimapButton(angle)
    local iconLibrary = LibStub and LibStub("LibDBIcon-1.0", true)
    local inset = iconLibrary and iconLibrary.radius or 5
    local xRadius = Minimap:GetWidth() / 2 + inset
    local yRadius = Minimap:GetHeight() / 2 + inset
    local x, y = math.cos(angle), math.sin(angle)
    if GetMinimapShape and GetMinimapShape() == "SQUARE" and xRadius > 0 and yRadius > 0 then
        -- Follow the pointer's ray all the way to the nearest straight edge.
        local scale = math.max(math.abs(x) / xRadius, math.abs(y) / yRadius)
        x, y = x / scale, y / scale
    else
        x, y = xRadius * x, yRadius * y
    end
    minimapButton:ClearAllPoints()
    minimapButton:SetPoint("CENTER", Minimap, "CENTER", x, y)
end

PositionMinimapButton(defaultMinimapAngle)

Minimap:HookScript("OnSizeChanged", function()
    local angle = uiState and uiState.minimapAngle
    PositionMinimapButton(type(angle) == "number" and angle or defaultMinimapAngle)
end)

local function UpdateMinimapDrag()
    local x, y = GetCursorPosition()
    local centerX, centerY = Minimap:GetCenter()
    if not centerX or not centerY then
        return
    end
    local scale = Minimap:GetEffectiveScale()
    local angle = math.atan2(y / scale - centerY, x / scale - centerX)
    PositionMinimapButton(angle)
    if uiState then
        uiState.minimapAngle = angle
    end
end

local draggedMinimapButton = false
minimapButton:SetScript("OnMouseDown", function(_, button)
    if button == "RightButton" then
        draggedMinimapButton = false
    end
end)

minimapButton:SetScript("OnDragStart", function(self)
    draggedMinimapButton = true
    GameTooltip:Hide()
    self:SetScript("OnUpdate", UpdateMinimapDrag)
end)

minimapButton:SetScript("OnDragStop", function(self)
    self:SetScript("OnUpdate", nil)
    UpdateMinimapDrag()
end)

local function SetFishingEnabled(enabled)
    fishingEnabled = enabled
    CancelChannelCheck()
    addon.SetFishingAudioVolume(uiState and uiState.fishingSoundVolume)
    addon.SetFishingAudioEnabled(fishingEnabled and uiState ~= nil and uiState.boostFishingSound == true)
    CancelReleaseWait()
    fishingButtonHidden = false
    RefreshFishingButton()
    addon.ShowCatchStats(false)
    minimapIcon:SetDesaturated(not fishingEnabled)
    SyncBindings()
end

function addon.RestoreUIState()
    restorePending = false
    RestorePosition(fishingButton, uiState.fishingButton)
    addon.RestoreStatsPosition()
    local angle = type(uiState.minimapAngle) == "number" and uiState.minimapAngle or defaultMinimapAngle
    PositionMinimapButton(angle)
    uiState.showStatsOnStartup = nil
    SetFishingEnabled(uiState.enabled ~= false)
end

minimapButton:SetScript("OnClick", function(_, button)
    if button == "RightButton" then
        if not draggedMinimapButton then
            addon.OpenSettings()
        end
        return
    end
    if InCombatLockdown() then
        ShowFishingError("You can toggle the addon after combat.")
        return
    end
    local enabled = not fishingEnabled
    if uiState then
        uiState.enabled = enabled
    end
    SetFishingEnabled(enabled)
end)

minimapButton:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_LEFT")
    GameTooltip:AddLine(displayName)
    GameTooltip:AddLine(fishingEnabled and "Left-click to hide" or "Left-click to show", 1, 1, 1)
    GameTooltip:AddLine("Right-click for settings", 1, 1, 1)
    GameTooltip:AddLine("Right-drag to move", 1, 1, 1)
    GameTooltip:Show()
end)
minimapButton:SetScript("OnLeave", function()
    GameTooltip:Hide()
end)

-- Add-on settings panel
local panel = CreateFrame("Frame")
panel:Hide()

local title = panel:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
title:SetPoint("TOPLEFT", 16, -18)
title:SetText(displayName)

local instructions = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
instructions:SetPoint("TOPLEFT", title, "BOTTOMLEFT", 0, -12)
instructions:SetPoint("RIGHT", panel, "RIGHT", -20, 0)
instructions:SetJustifyH("LEFT")
instructions:SetText(compat.isForever
    and "Equip a pole and enable Interact Key below. Click Cast Fishing, then Reel In after the splash. Drag the frame or right-drag any toolbar button to move it."
    or "Enable Interact Key and bind Cast / Reel In below. Press it to cast and again after the splash. Drag the frame or right-drag any toolbar button to move it.")

local bindingText = panel:CreateFontString(nil, "ARTWORK", "GameFontNormal")
bindingText:SetPoint("TOPLEFT", instructions, "BOTTOMLEFT", 0, -24)

local keybindings = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
keybindings:SetPoint("TOPLEFT", bindingText, "BOTTOMLEFT", 0, -8)
keybindings:SetSize(160, 24)
keybindings:SetText("Open Keybindings")
keybindings:SetScript("OnClick", function()
    Settings.OpenToCategory(Settings.KEYBINDINGS_CATEGORY_ID)
end)

local bindingHint = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
bindingHint:SetPoint("TOPLEFT", keybindings, "BOTTOMLEFT", 0, -8)
bindingHint:SetText("Under AddOns, look for " .. displayName .. ": Cast / Reel In.")

local function CreateSettingCheckbox(label, variable)
    local checkbox = CreateFrame("CheckButton", nil, panel, "UICheckButtonTemplate")
    local text = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    text:SetPoint("LEFT", checkbox, "RIGHT", 4, 0)
    text:SetText(label)

    local function Refresh()
        local setting = Settings and Settings.GetSetting and Settings.GetSetting(variable)
        checkbox:SetEnabled(setting ~= nil)
        checkbox:SetChecked(setting and setting:GetValue() or false)
    end

    checkbox:SetScript("OnClick", function(self)
        local setting = Settings and Settings.GetSetting and Settings.GetSetting(variable)
        if setting then
            setting:SetValue(self:GetChecked())
            if variable == "PROXY_ENABLE_INTERACT" and not waitingForRelease and not InCombatLockdown() then
                SyncBindings()
            end
        end
        Refresh()
    end)
    return checkbox, Refresh
end

local interact, RefreshInteract = CreateSettingCheckbox("Enable Interact Key (required)", "PROXY_ENABLE_INTERACT")
interact:SetPoint("TOPLEFT", bindingHint, "BOTTOMLEFT", -4, -17)
local autoLoot, RefreshAutoLoot = CreateSettingCheckbox("Auto Loot (optional)", "autoLootDefault")
autoLoot:SetPoint("TOPLEFT", interact, "BOTTOMLEFT", 0, -3)

local poolPins = CreateFrame("CheckButton", "BankFishingPoolPinsCheckbox", panel, "UICheckButtonTemplate")
poolPins:SetPoint("TOPLEFT", autoLoot, "BOTTOMLEFT", 0, -3)
local poolLabel = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
poolLabel:SetPoint("LEFT", poolPins, "RIGHT", 4, 0)
poolLabel:SetText("Show fishing pool pins on minimap")
poolPins:SetScript("OnClick", function(self)
    if uiState then
        uiState.showFishingPools = self:GetChecked()
        RefreshFishingButton()
    end
end)
poolPins:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    GameTooltip:AddLine("Fishing pool pins on minimap")
    GameTooltip:AddLine("Untick to hide all of Bait to Plate's pool and wreckage pins immediately.", 1, 1, 1, true)
    GameTooltip:AddLine("Your choice is saved between sessions. Fishing controls and catch tracking still work.", 1, 1, 1, true)
    GameTooltip:AddLine("When enabled, pins appear while a fishing pole is equipped.", 1, 1, 1, true)
    GameTooltip:AddLine(compat.supportsPoolData and "A location can be empty when you visit."
        or "The included locations cover Forever and pre-Cataclysm Azeroth.", 0.7, 0.85, 0.83, true)
    GameTooltip:Show()
end)
poolPins:SetScript("OnLeave", function()
    GameTooltip:Hide()
end)

local fishingAudio = CreateFrame("CheckButton", "BankFishingAudioCheckbox", panel, "UICheckButtonTemplate")
fishingAudio:SetPoint("TOPLEFT", poolPins, "BOTTOMLEFT", 0, -3)
local audioLabel = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
audioLabel:SetPoint("LEFT", fishingAudio, "RIGHT", 4, 0)
audioLabel:SetText("Louder fishing splash")

local audioVolume = CreateFrame("Slider", "BankFishingAudioVolumeSlider", panel, "OptionsSliderTemplate")
audioVolume:SetPoint("TOPLEFT", fishingAudio, "BOTTOMLEFT", 8, -16)
audioVolume:SetSize(220, 16)
audioVolume:SetMinMaxValues(0, 100)
audioVolume:SetValueStep(5)
audioVolume:SetObeyStepOnDrag(true)
_G.BankFishingAudioVolumeSliderText:SetText("Fishing volume")
_G.BankFishingAudioVolumeSliderLow:SetText("0%")
_G.BankFishingAudioVolumeSliderHigh:SetText("100%")
local audioVolumeText = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
audioVolumeText:SetPoint("LEFT", audioVolume, "RIGHT", 12, 0)
local refreshingAudioVolume = false

local function RefreshAudioVolume()
    local percent = addon.GetFishingAudioVolume() * 100
    refreshingAudioVolume = true
    audioVolume:SetValue(percent)
    refreshingAudioVolume = false
    audioVolumeText:SetText(("%d%%"):format(math.floor(percent + 0.5)))
    audioVolume:SetEnabled(uiState ~= nil and uiState.boostFishingSound == true)
end

audioVolume:SetScript("OnValueChanged", function(_, value)
    audioVolumeText:SetText(("%d%%"):format(math.floor(value + 0.5)))
    if not refreshingAudioVolume and uiState then
        uiState.fishingSoundVolume = value / 100
        addon.SetFishingAudioVolume(uiState.fishingSoundVolume)
    end
end)
fishingAudio:SetScript("OnClick", function(self)
    if uiState then
        uiState.boostFishingSound = self:GetChecked()
        addon.SetFishingAudioEnabled(fishingEnabled and uiState.boostFishingSound == true)
        addon.UpdateFishingAudio(fishingEnabled and IsFishing())
        RefreshAudioVolume()
    end
end)
fishingAudio:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    GameTooltip:AddLine("Louder fishing splash")
    local percent = math.floor(addon.GetFishingAudioVolume() * 100 + 0.5)
    GameTooltip:AddLine(("Set Master and Effects volume to %d%% while fishing."):format(percent), 1, 1, 1, true)
    GameTooltip:AddLine("Mute music and ambience until fishing ends, then restore your sound settings.", 0.7, 0.85, 0.83, true)
    GameTooltip:AddLine("Skipped if Master or Effects is muted or at zero. Other effects also play at this volume.", 0.7, 0.85, 0.83, true)
    GameTooltip:Show()
end)
fishingAudio:SetScript("OnLeave", function()
    GameTooltip:Hide()
end)

local lureSound = CreateFrame("CheckButton", "BankFishingLureSoundCheckbox", panel, "UICheckButtonTemplate")
lureSound:SetPoint("TOPLEFT", audioVolume, "BOTTOMLEFT", -8, -28)
local lureSoundLabel = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
lureSoundLabel:SetPoint("LEFT", lureSound, "RIGHT", 4, 0)
lureSoundLabel:SetText("Lure expiry sound")
lureSound:SetScript("OnClick", function(self)
    if uiState then
        uiState.lureExpirySound = self:GetChecked()
    end
end)
lureSound:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    GameTooltip:AddLine("Lure expiry sound")
    GameTooltip:AddLine("Play one short reminder when an active lure expires on your equipped pole.", 1, 1, 1, true)
    GameTooltip:AddLine("The lure icon briefly glows even when this sound is off.", 0.7, 0.85, 0.83, true)
    GameTooltip:Show()
end)
lureSound:SetScript("OnLeave", function()
    GameTooltip:Hide()
end)

local statsButton = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
statsButton:SetPoint("TOPLEFT", lureSound, "BOTTOMLEFT", 4, -12)
statsButton:SetSize(160, 24)
statsButton:SetText("Toggle Catch Stats")
statsButton:SetScript("OnClick", addon.ToggleStats)

local function Refresh()
    local keys = { GetBindingKey(addon.binding) }
    local display = #keys > 0 and table.concat(keys, " / ") or "Unassigned"
    bindingText:SetText("Current binding: " .. display)
    RefreshInteract()
    RefreshAutoLoot()
    poolPins:SetEnabled(uiState ~= nil and compat.supportsPoolData)
    poolPins:SetChecked(compat.supportsPoolData and uiState ~= nil and uiState.showFishingPools ~= false)
    fishingAudio:SetEnabled(uiState ~= nil)
    fishingAudio:SetChecked(uiState ~= nil and uiState.boostFishingSound == true)
    RefreshAudioVolume()
    lureSound:SetEnabled(uiState ~= nil)
    lureSound:SetChecked(uiState ~= nil and uiState.lureExpirySound == true)
end

panel:SetScript("OnShow", Refresh)
panel:RegisterEvent("UPDATE_BINDINGS")
panel:RegisterEvent("CVAR_UPDATE")
panel:SetScript("OnEvent", function(self, event, name)
    if event == "CVAR_UPDATE" and not issecretvalue(name) and name == "SoftTargetInteract"
        and fishingEnabled and not waitingForRelease and not InCombatLockdown() and IsFishing() then
        SyncBindings()
    end
    if self:IsVisible() then
        Refresh()
    end
end)

local category = Settings.RegisterCanvasLayoutCategory(panel, displayName)
Settings.RegisterAddOnCategory(category)
function addon.OpenSettings()
    Settings.OpenToCategory(category:GetID())
end
SLASH_BANKFISHING1 = "/bankfishing"
SLASH_BANKFISHING2 = "/reelandrecord"
SLASH_BANKFISHING3 = "/baittoplate"
SlashCmdList.BANKFISHING = function(message)
    if message == "check" then
        print(displayName .. " - Interact Key " .. (compat.IsInteractKeyEnabled() and "on. " or "off. ")
            .. compat.InteractTargetingStatus())
        print("Last Reel In click - " .. (lastReelCheck or "No click since login or reload."))
        return
    end
    if message == "button" then
        addon.ToggleFishingButton()
        return
    end
    if message == "stats" then
        addon.ToggleStats()
        return
    end
    addon.OpenSettings()
end

-- Lure control
do
    local lures = {
        { id = 6529, name = "Shiny Bauble" },
        { id = 268880, name = '"Secret" Bait', foreverOnly = true },
        { id = 6530, name = "Nightcrawlers" },
        { id = 6811, name = "Aquadynamic Fish Lens" },
        { id = 291005, name = "Camper's Lure", foreverOnly = true },
        { id = 6532, name = "Bright Baubles" },
        { id = 7307, name = "Flesh Eating Worm" },
        { id = 6533, name = "Aquadynamic Fish Attractor" },
    }
    if not compat.isForever then
        for index = #lures, 1, -1 do
            if lures[index].foreverOnly then
                table.remove(lures, index)
            end
        end
    end
    local lureButton = CreateFrame("Button", "BankFishingLureButton", fishingButton, "SecureActionButtonTemplate")
    lureButton:SetPoint("LEFT", fishingButton, "RIGHT", 8, 0)
    lureButton:SetSize(32, 32)
    lureButton:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    lureButton:SetAttribute("useOnKeyDown", false)
    lureButton:SetNormalTexture(134400)
    lureButton:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
    StyleItemButton(lureButton)
    EnableToolbarDrag(lureButton, fishingButton)

    local countText = lureButton:CreateFontString(nil, "OVERLAY", "NumberFontNormal")
    countText:SetPoint("BOTTOMRIGHT", -2, 1)
    local timerText = lureButton:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    timerText:SetPoint("TOP", lureButton, "BOTTOM", 0, -8)

    local expiryGlow = lureButton:CreateTexture("BankFishingLureExpiryGlow", "OVERLAY")
    expiryGlow:SetTexture("Interface\\Buttons\\UI-ActionButton-Border")
    expiryGlow:SetBlendMode("ADD")
    expiryGlow:SetVertexColor(1, 0.72, 0.15)
    expiryGlow:SetPoint("CENTER")
    expiryGlow:SetSize(48, 48)
    expiryGlow:Hide()
    local glowRemaining = 0
    local missingGrace = 2
    local lureExpiresAt
    local missingSince
    local observedPoleSlot

    local function StopLureGlow()
        glowRemaining = 0
        expiryGlow:SetAlpha(1)
        expiryGlow:Hide()
    end

    local function ResetLureReminder()
        lureExpiresAt = nil
        missingSince = nil
        observedPoleSlot = nil
        StopLureGlow()
    end

    local function LureExpired()
        glowRemaining = 4
        expiryGlow:SetAlpha(1)
        expiryGlow:Show()
        if uiState and uiState.lureExpirySound == true and PlaySound then
            PlaySound(SOUNDKIT and SOUNDKIT.READY_CHECK or 8960)
        end
    end

    local function SelectedItem(items, setting)
        local firstInBags
        for _, item in ipairs(items) do
            if uiState and uiState[setting] == item.id then
                return item
            end
            if not firstInBags and C_Item.GetItemCount(item.id) > 0 then
                firstInBags = item
            end
        end
        return firstInBags or items[1]
    end

    -- Resolve automatic choices only when drawing. A bag update must never
    -- substitute a different item between the player's press and release.
    local function TrackItem(button, items, setting)
        local selection = {}
        local pressed
        button:HookScript("OnMouseDown", function(_, mouseButton)
            pressed = mouseButton == "LeftButton" and selection.current or nil
        end)

        function selection.Refresh()
            local item = SelectedItem(items, setting)
            if item ~= selection.current then
                selection.current = item
                if GameTooltip.IsOwned and GameTooltip:IsOwned(button) then
                    button:GetScript("OnEnter")(button)
                end
            end
            return item
        end

        function selection.ForClick(refresh)
            local item = selection.current
            local changed = pressed and pressed ~= item
            pressed = nil
            if not changed and item and C_Item.GetItemCount(item.id) > 0 then
                return item
            end
            refresh()
            if changed or item ~= selection.current then
                ShowFishingError("Item changed. Check the icon and click again.")
            else
                ShowFishingError("No " .. item.name .. " in your bags. Right-click to choose another item.")
            end
        end
        return selection
    end

    local legacyMenu
    local function ShowItemMenu(button, title, items, setting, refresh)
        local function ChooseItem(id)
            if uiState then
                uiState[setting] = id
                refresh()
            end
        end
        if not MenuUtil or not MenuUtil.CreateContextMenu then
            legacyMenu = legacyMenu or CreateFrame("Frame", nil, UIParent, "UIDropDownMenuTemplate")
            local entries = { { text = title, isTitle = true, notCheckable = true } }
            for _, item in ipairs(items) do
                local id = item.id
                local name = C_Item.GetItemNameByID(id) or item.name
                entries[#entries + 1] = {
                    text = ("%s (%d)"):format(name, C_Item.GetItemCount(id)),
                    checked = SelectedItem(items, setting).id == id,
                    func = function() ChooseItem(id) end,
                }
            end
            EasyMenu(entries, legacyMenu, button, 0, 0, "MENU")
            return
        end
        MenuUtil.CreateContextMenu(button, function(_, menu)
            menu:CreateTitle(title)
            for _, item in ipairs(items) do
                local name = C_Item.GetItemNameByID(item.id) or item.name
                menu:CreateRadio(("%s (%d)"):format(name, C_Item.GetItemCount(item.id)), function(id)
                    return SelectedItem(items, setting).id == id
                end, ChooseItem, item.id)
            end
        end)
    end

    local lureSelection = TrackItem(lureButton, lures, "lureID")

    local function RefreshLureTime(poleSlot)
        local seconds = 0
        if not fishingEnabled or not lureButton:IsVisible() or not poleSlot then
            ResetLureReminder()
        else
            if poleSlot ~= observedPoleSlot then
                ResetLureReminder()
                observedPoleSlot = poleSlot
            end
            local now = GetTime()
            seconds = compat.PoleLureTime()
            if seconds > 0 then
                lureExpiresAt = now + seconds
                missingSince = nil
                StopLureGlow()
            elseif lureExpiresAt then
                -- Brief data gaps use the last deadline for both the timer and
                -- the click guard. A sustained early loss means removal.
                missingSince = missingSince or now
                if now >= lureExpiresAt then
                    lureExpiresAt, missingSince = nil, nil
                    LureExpired()
                elseif now - missingSince < missingGrace then
                    seconds = lureExpiresAt - now
                else
                    lureExpiresAt, missingSince = nil, nil
                end
            end
        end
        lureButton:GetNormalTexture():SetDesaturated(seconds == 0)
        local display = math.ceil(seconds)
        timerText:SetText(display > 0 and ("%d:%02d"):format(math.floor(display / 60), display % 60) or "--")
        return seconds
    end

    local function RefreshLure()
        local lure = lureSelection.Refresh()
        local count = C_Item.GetItemCount(lure.id)
        lureButton:GetNormalTexture():SetTexture(C_Item.GetItemIconByID(lure.id) or 134400)
        RefreshLureTime(compat.GetFishingPoleSlot())
        countText:SetText(tostring(count))
        if count == 0 then
            countText:SetTextColor(1, 0.25, 0.2)
        elseif count <= 3 then
            countText:SetTextColor(1, 0.7, 0.15)
        else
            countText:SetTextColor(1, 1, 1)
        end
    end

    lureButton:SetScript("PreClick", function(self, button)
        if button ~= "LeftButton" or InCombatLockdown() then
            return
        end
        self:SetAttribute("type1", nil)
        if not fishingEnabled or not self:IsVisible() then
            return
        end
        local poleSlot = compat.GetFishingPoleSlot()
        if not poleSlot then
            ShowFishingError("Equip a fishing pole first.")
            return
        end
        if IsFishing() then
            ShowFishingError("Reel in before applying a lure.")
            return
        end
        if RefreshLureTime(poleSlot) > 0 then
            ShowFishingError("Your pole already has an active lure.")
            return
        end
        local lure = lureSelection.ForClick(RefreshLure)
        if not lure then
            return
        end
        self:SetAttribute("macrotext1", ("/stopmacro [combat]\n/use item:%d\n/use %d"):format(lure.id, poleSlot))
        self:SetAttribute("type1", "macro")
    end)

    lureButton:SetScript("PostClick", function(self, button)
        if button == "LeftButton" then
            if not InCombatLockdown() then
                self:SetAttribute("type1", nil)
            end
        elseif button == "RightButton" and not self.toolbarDragged then
            ShowItemMenu(self, "Choose a fishing lure", lures, "lureID", RefreshLure)
        end
    end)

    lureButton:SetScript("OnEnter", function(self)
        if not lureSelection.current then
            return
        end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetItemByID(lureSelection.current.id)
        GameTooltip:AddLine(" ")
        GameTooltip:AddLine("Left-click to apply the selected lure.", 1, 1, 1)
        GameTooltip:AddLine("Right-click to choose a lure.", 1, 1, 1)
        GameTooltip:AddLine("Right-drag to move the fishing toolbar.", 1, 1, 1)
        GameTooltip:AddLine("The timer shows the lure on your equipped pole.", 0.7, 0.85, 0.83)
        GameTooltip:AddLine("Amber count: 3 or fewer lures. Red: none left.", 0.7, 0.85, 0.83)
        GameTooltip:AddLine("The icon briefly glows when an active lure expires.", 0.7, 0.85, 0.83)
        GameTooltip:Show()
    end)
    lureButton:SetScript("OnLeave", function()
        GameTooltip:Hide()
    end)

    local refreshElapsed = 0
    lureButton:SetScript("OnUpdate", function(_, elapsed)
        if glowRemaining > 0 then
            glowRemaining = math.max(0, glowRemaining - elapsed)
            if glowRemaining == 0 then
                StopLureGlow()
            else
                expiryGlow:SetAlpha(0.35 + 0.65 * (0.5 + 0.5 * math.sin((4 - glowRemaining) * math.pi * 3)))
            end
        end
        refreshElapsed = refreshElapsed + elapsed
        if refreshElapsed >= 1 then
            refreshElapsed = 0
            RefreshLure()
        end
    end)
    lureButton:SetScript("OnShow", function()
        ResetLureReminder()
        refreshElapsed = 0
        RefreshLure()
    end)
    lureButton:SetScript("OnHide", ResetLureReminder)
    lureButton:RegisterEvent("PLAYER_LOGIN")
    lureButton:RegisterEvent("PLAYER_EQUIPMENT_CHANGED")
    lureButton:RegisterEvent("BAG_UPDATE_DELAYED")
    lureButton:SetScript("OnEvent", function(self, event, slot)
        if event == "PLAYER_LOGIN" or (event == "PLAYER_EQUIPMENT_CHANGED" and (slot == 16 or slot == 28)) then
            ResetLureReminder()
        end
        if self:IsVisible() then
            RefreshLure()
        end
    end)

    local campItems = {
        { id = 279981, name = "Basic Campfire Kit" },
        { id = 279961, name = "Journeyman Campfire Kit" },
        { id = 279974, name = "Expert Campfire Kit" },
        { id = 279967, name = "Fish Bowl" },
        { id = 279965, name = "Fishing Rack" },
        { id = 279966, name = "Fishing Hut" },
    }
    local campfireButton = CreateFrame("Button", "BankFishingCampfireButton", fishingButton, "SecureActionButtonTemplate")
    campfireButton:SetPoint("LEFT", lureButton, "RIGHT", 8, 0)
    campfireButton:SetSize(32, 32)
    campfireButton:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    campfireButton:SetAttribute("useOnKeyDown", false)
    campfireButton:SetNormalTexture(135805)
    campfireButton:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
    StyleItemButton(campfireButton)
    EnableToolbarDrag(campfireButton, fishingButton)

    local journalButton = CreateFrame("Button", "BankFishingJournalButton", fishingButton)
    journalButton:SetPoint("LEFT", campfireButton, "RIGHT", 8, 0)
    journalButton:SetSize(32, 32)
    journalButton:SetNormalTexture(logoTexture)
    journalButton:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
    StyleItemButton(journalButton)
    EnableToolbarDrag(journalButton, fishingButton)
    journalButton:SetScript("OnClick", function(self)
        if not self.toolbarDragged then
            addon.ToggleStats()
        end
    end)
    journalButton:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText(displayName .. " journal")
        GameTooltip:AddLine("Click to show or hide catch stats and the Cooking guide.", 1, 1, 1, true)
        GameTooltip:AddLine("Right-drag to move the fishing toolbar.", 1, 1, 1)
        GameTooltip:Show()
    end)
    journalButton:SetScript("OnLeave", function()
        GameTooltip:Hide()
    end)

    local kitCount = campfireButton:CreateFontString(nil, "OVERLAY", "NumberFontNormal")
    kitCount:SetPoint("BOTTOMRIGHT", -2, 1)
    local campSelection = TrackItem(campfireButton, campItems, "campfireKitID")

    local function RefreshCampfire()
        if not compat.isForever then
            kitCount:SetText("")
            campfireButton:GetNormalTexture():SetDesaturated(not compat.IsSpellKnown(818))
            return
        end
        local item = campSelection.Refresh()
        local count = C_Item.GetItemCount(item.id)
        local texture = campfireButton:GetNormalTexture()
        texture:SetTexture(C_Item.GetItemIconByID(item.id) or 135805)
        texture:SetDesaturated(count == 0)
        kitCount:SetText(tostring(count))
    end

    campfireButton:SetScript("PreClick", function(self, button)
        if button ~= "LeftButton" or InCombatLockdown() then
            return
        end
        self:SetAttribute("type1", nil)
        if not fishingEnabled or not self:IsVisible() then
            return
        end
        if IsFishing() then
            ShowFishingError("Reel in before placing a camp item.")
            return
        end
        if not compat.isForever then
            if not compat.IsSpellKnown(818) then
                ShowFishingError("Learn Cooking to build a campfire.")
                return
            end
            self:SetAttribute("spell1", compat.GetSpellName(818))
            self:SetAttribute("type1", "spell")
            return
        end
        local item = campSelection.ForClick(RefreshCampfire)
        if not item then
            return
        end
        self:SetAttribute("macrotext1", ("/stopmacro [combat]\n/use item:%d"):format(item.id))
        self:SetAttribute("type1", "macro")
    end)

    campfireButton:SetScript("PostClick", function(self, button)
        if button == "LeftButton" then
            if not InCombatLockdown() then
                self:SetAttribute("type1", nil)
            end
        elseif button == "RightButton" and compat.isForever and not self.toolbarDragged then
            ShowItemMenu(self, "Choose a camp item", campItems, "campfireKitID", RefreshCampfire)
        end
    end)

    campfireButton:SetScript("OnEnter", function(self)
        if compat.isForever and not campSelection.current then
            return
        end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        if not compat.isForever then
            GameTooltip:SetText("Campfire")
            GameTooltip:AddLine(compat.IsSpellKnown(818) and "Left-click to build a campfire using Cooking."
                or "Learn Cooking to build a campfire.", 1, 1, 1)
            GameTooltip:AddLine("Right-drag to move the fishing toolbar.", 1, 1, 1)
            GameTooltip:Show()
            return
        end
        GameTooltip:SetItemByID(campSelection.current.id)
        GameTooltip:AddLine(" ")
        GameTooltip:AddLine("Left-click to place the selected item.", 1, 1, 1)
        GameTooltip:AddLine("Right-click to choose a camp item.", 1, 1, 1)
        GameTooltip:AddLine("Right-drag to move the fishing toolbar.", 1, 1, 1)
        GameTooltip:Show()
    end)
    campfireButton:SetScript("OnLeave", function()
        GameTooltip:Hide()
    end)
    campfireButton:SetScript("OnShow", RefreshCampfire)
    campfireButton:RegisterEvent("PLAYER_LOGIN")
    campfireButton:RegisterEvent("SPELLS_CHANGED")
    campfireButton:RegisterEvent("BAG_UPDATE_DELAYED")
    campfireButton:SetScript("OnEvent", function(self)
        if self:IsVisible() then
            RefreshCampfire()
        end
    end)
end
