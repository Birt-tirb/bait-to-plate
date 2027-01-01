"""Normal-entry smoke checks for Bait to Plate's client adapters.

These mocks verify code paths and state transitions. Live client behavior still
requires an in-game check on each supported client.
"""
from pathlib import Path
from lupa.lua51 import LuaRuntime

ADDON = Path(__file__).resolve().parents[1] / "BankFishing"

MOCKS = r'''
local unpack = unpack
TEST = {
    frames = {}, byName = {}, overrides = {}, cvars = {
        SoftTargetInteractRange = "10", SoftTargetInteract = "3", rotateMinimap = "0",
        Sound_MasterVolume = "0.3", Sound_SFXVolume = "0.2", Sound_EnableSFX = "1",
        Sound_EnableAllSound = "1", Sound_MusicVolume = "0.4", Sound_AmbienceVolume = "0.5",
        Sound_EnableMusic = "1", Sound_EnableAmbience = "1", Sound_EnableDialog = "1",
        Sound_EnablePetSounds = "1", Sound_EnableSoundWhenGameIsInBG = "0",
    },
    bag = {[6291] = 4, [6530] = 3, [6532] = 12},
    inventory = {}, errors = {}, tooltip = {}, tickers = {}, cvarWrites = {}, sounds = {},
    known = {[7620] = true, [7751] = true}, loot = {}, combat = false, now = 12345,
}
WOW_PROJECT_MAINLINE, WOW_PROJECT_CLASSIC = 1, 2
WOW_PROJECT_ID = TEST_FLAVOR == "retail" and 1 or 2
function GetBuildInfo() return "test", "test", "", TEST_INTERFACE end
function InCombatLockdown() return TEST.combat end
function GetTime() return TEST.now end
function GetBindingKey() return "J" end
function IsKeyDown() return false end
function ClearOverrideBindings() assert(not TEST.combat); TEST.overrides = {} end
function SetOverrideBinding(_, _, key, action) assert(not TEST.combat); TEST.overrides[key] = action end
function UnitGUID(unit)
    if unit == "player" then return "Player-0-Smoke" end
    if unit == "softinteract" then return "GameObject-0-1-2-3-35591-ABC" end
end
function UnitChannelInfo() return TEST.channel end
function UnitIsInInteractRange() return true end
function GetInventoryItemID(_, slot) return TEST.inventory[slot] end
function GetCursorPosition() return 200, 200 end
function GetPlayerFacing() return 0 end
function GetMinimapShape() return "ROUND" end
function IsInInstance() return false end
function IsIndoors() return false end
function GetCVar(name) return TEST.cvars[name] end
function SetCVar(name, value)
    TEST.cvarWrites[#TEST.cvarWrites + 1] = {name = name, value = tostring(value)}
    if TEST.failCVar == name and (TEST.failCount or 0) > 0 then
        TEST.failCount = TEST.failCount - 1
        error("Temporary CVar write failure")
    end
    TEST.cvars[name] = tostring(value)
    if TEST.emitCVarUpdate and Event then
        TEST.cvarUpdateCount = (TEST.cvarUpdateCount or 0) + 1
        TEST.cvarEventDepth = (TEST.cvarEventDepth or 0) + 1
        TEST.maximumCVarEventDepth = math.max(TEST.maximumCVarEventDepth or 0, TEST.cvarEventDepth)
        assert(TEST.cvarEventDepth < 10, "Synchronous CVar updates must not recurse")
        Event("CVAR_UPDATE", name, tostring(value))
        TEST.cvarEventDepth = TEST.cvarEventDepth - 1
    end
end
function GetCVarBool(name) return GetCVar(name) == "1" end
function CreateVector2D(x, y) return {GetXY = function() return x, y end} end
function PlaySound(soundID, channel)
    assert(type(soundID) == "number")
    TEST.sounds[#TEST.sounds + 1] = {soundID = soundID, channel = channel}
    return true, #TEST.sounds
end
SOUNDKIT = {RAID_WARNING = 8959, READY_CHECK = 8960}
if TEST_FLAVOR == "forever" or TEST_FLAVOR == "retail" then
    C_Texture = {GetAtlasInfo = function() return {} end}
elseif TEST_FLAVOR == "era" then
    C_Texture = {GetAtlasInfo = function() return nil end}
end

local frameMethods = {}
function frameMethods:SetSize(w, h)
    self.width, self.height = w, h
    if self.scripts.OnSizeChanged then self.scripts.OnSizeChanged(self, w, h) end
end
function frameMethods:SetPoint(...) self.point = {...} end
function frameMethods:ClearAllPoints() self.point = nil end
function frameMethods:GetCenter() return self.x or 100, self.y or 100 end
function frameMethods:GetWidth() return self.width or 200 end
function frameMethods:GetHeight() return self.height or 200 end
function frameMethods:GetSize() return self:GetWidth(), self:GetHeight() end
function frameMethods:GetEffectiveScale() return 1 end
function frameMethods:GetFrameLevel() return self.level or 1 end
function frameMethods:SetFrameLevel(level) self.level = level end
function frameMethods:EnableMouse() end
function frameMethods:SetMovable() end
function frameMethods:SetDontSavePosition() end
function frameMethods:SetClampedToScreen() end
function frameMethods:SetClampRectInsets() end
function frameMethods:RegisterForDrag(...) self.dragButtons = {...} end
function frameMethods:StartMoving()
    self.startMovingCalls = (self.startMovingCalls or 0) + 1
    self.moving = true
end
function frameMethods:StopMovingOrSizing()
    assert(not TEST.combat, "Protected movement cannot be stopped during combat")
    self.stopMovingCalls = (self.stopMovingCalls or 0) + 1
    self.moving = false
end
function frameMethods:SetAllPoints() end
function frameMethods:SetColorTexture() end
function frameMethods:SetTextColor(...) self.textColor = {...} end
function frameMethods:SetVertexColor(...) self.vertexColor = {...} end
function frameMethods:SetBlendMode(mode) self.blendMode = mode end
function frameMethods:SetAlpha(alpha) self.alpha = alpha end
function frameMethods:GetAlpha() return self.alpha or 1 end
function frameMethods:SetWidth(w) self.width = w end
function frameMethods:SetWordWrap() end
function frameMethods:SetFrameStrata() end
function frameMethods:SetBackdrop() end
function frameMethods:SetBackdropColor() end
function frameMethods:SetBackdropBorderColor() end
function frameMethods:SetJustifyH() end
function frameMethods:SetTexCoord() end
function frameMethods:SetHighlightTexture() end
function frameMethods:SetDesaturated(value) self.desaturated = value end
function frameMethods:SetText(text) self.text = text end
function frameMethods:GetText() return self.text end
function frameMethods:SetFormattedText(format, ...) self.text = string.format(format, ...) end
function frameMethods:SetTexture(texture) self.file = texture end
function frameMethods:SetAtlas(atlas) self.atlas = atlas end
function frameMethods:IsShown() return self.shown end
function frameMethods:IsVisible() return self.shown and (not self.parent or self.parent:IsVisible()) end
function frameMethods:SetShown(value)
    if self.secure then assert(not TEST.combat, "Protected frame visibility changed in combat") end
    if self.shown == value then return end
    local before = {}
    for _, frame in ipairs(TEST.frames) do before[frame] = frame:IsVisible() end
    self.shown = value
    for _, frame in ipairs(TEST.frames) do
        local visible = frame:IsVisible()
        if before[frame] ~= visible then
            local callback = frame.scripts[visible and "OnShow" or "OnHide"]
            if callback then callback(frame) end
        end
    end
end
function frameMethods:Show() self:SetShown(true) end
function frameMethods:Hide() self:SetShown(false) end
function frameMethods:SetAttribute(key, value)
    if self.secure then assert(not TEST.combat, "Protected attribute changed in combat") end
    self.attributes[key] = value
end
function frameMethods:GetAttribute(key) return self.attributes[key] end
function frameMethods:SetScript(key, callback) self.scripts[key] = callback end
function frameMethods:HookScript(key, callback)
    local original = self.scripts[key]
    self.scripts[key] = function(...)
        if original then original(...) end
        callback(...)
    end
end
function frameMethods:GetScript(key) return self.scripts[key] end
function frameMethods:RegisterEvent(event) self.events[event] = true end
function frameMethods:UnregisterEvent(event) self.events[event] = nil end
function frameMethods:RegisterUnitEvent(event, unit) self.units[event] = unit end
function frameMethods:RegisterForClicks(...) self.clicks = {...} end
function frameMethods:SetChecked(value) self.checked = value end
function frameMethods:GetChecked() return self.checked end
function frameMethods:SetMinMaxValues(low, high) self.minimum, self.maximum = low, high end
function frameMethods:GetMinMaxValues() return self.minimum, self.maximum end
function frameMethods:SetValueStep(step) self.valueStep = step end
function frameMethods:SetObeyStepOnDrag(obey) self.obeyStep = obey end
function frameMethods:SetOrientation(orientation) self.orientation = orientation end
function frameMethods:SetThumbTexture(texture) self.thumb = texture end
function frameMethods:SetValue(value)
    local changed = self.value ~= value
    self.value = value
    if changed and self.scripts.OnValueChanged then self.scripts.OnValueChanged(self, value, false) end
end
function frameMethods:GetValue() return self.value end
function frameMethods:SetEnabled(value) self.enabled = value end
function frameMethods:Enable() self.enabled = true end
function frameMethods:Disable() self.enabled = false end
function frameMethods:CreateFontString() return CreateFrame("FontString", nil, self) end
function frameMethods:CreateTexture(name, layer)
    local texture = CreateFrame("Texture", name, self)
    texture.layer = layer
    return texture
end
function frameMethods:SetNormalTexture(texture)
    self.texture = CreateFrame("Texture", nil, self)
    self.texture.file = texture
end
function frameMethods:GetNormalTexture() return self.texture end
function frameMethods:GetZoom() return 0 end
function CreateFrame(kind, name, parent, template)
    local frame = setmetatable({kind = kind, name = name, parent = parent, template = template,
        scripts = {}, events = {}, units = {}, attributes = {}, shown = true, enabled = true,
        secure = template and template:find("SecureActionButtonTemplate", 1, true) ~= nil}, {__index = frameMethods})
    TEST.frames[#TEST.frames + 1] = frame
    if name then _G[name] = frame; TEST.byName[name] = frame end
    if template == "OptionsSliderTemplate" then
        for _, suffix in ipairs({"Text", "Low", "High"}) do
            CreateFrame("FontString", name .. suffix, frame)
        end
    end
    return frame
end
UIParent = CreateFrame("Frame", "UIParent")
Minimap = CreateFrame("Frame", "Minimap", UIParent)
C_Map = {
    GetBestMapForUnit = function() return 1413 end,
    GetPlayerMapPosition = function() return CreateVector2D(0.5, 0.5) end,
    GetWorldPosFromMapPos = function(_, p)
        local x, y = p:GetXY(); return 1, CreateVector2D((1-y)*10000, (1-x)*10000)
    end,
}
C_Timer = {
    NewTicker = function(_, callback)
        local ticker = {callback = callback, canceled = false}
        function ticker:Cancel() self.canceled = true end
        TEST.tickers[#TEST.tickers + 1] = ticker
        return ticker
    end,
    After = function(_, callback) callback() end,
}
C_Minimap = {GetViewRadius = function() return 100 end, IsRotateMinimapIgnored = function() return false end}
UIErrorsFrame = {AddMessage = function(_, text) TEST.errors[#TEST.errors + 1] = text end}
GameTooltip = {
    Hide = function() end, SetOwner = function() TEST.tooltip = {} end, SetText = function(_, text) TEST.tooltip = {text} end,
    AddLine = function(_, text) TEST.tooltip[#TEST.tooltip + 1] = text end,
    AddDoubleLine = function(_, a, b) TEST.tooltip[#TEST.tooltip + 1] = a .. " | " .. b end,
    Show = function() end, SetItemByID = function(_, id) TEST.tooltip = {tostring(id)} end,
}
local function itemInfo(id)
    if id == 900001 or id == 900002 then return nil, nil, nil, nil, nil, 19, 9 end
    return nil, nil, nil, nil, nil, 2, (id == 6256 or id == 6365) and 20 or 7
end
local function spellName(id) if id == 2550 then return "Cooking" end; if id == 7620 or id == 131476 then return "Fishing" end; return "Spell " .. id end
local function itemName(id) return "Item " .. id end
local function itemCount(id) return TEST.bag[id] or 0 end
local function itemIcon(id) return id + 1000 end
local function knownSpell(id) return TEST.known[id] == true end
GetItemInfoInstant, GetItemInfo, GetItemCount, GetItemIcon = itemInfo, itemName, itemCount, itemIcon
GetSpellInfo, IsPlayerSpell, IsSpellKnown = spellName, knownSpell, knownSpell
function GetWeaponEnchantInfo() return TEST.enchantMs ~= nil, TEST.enchantMs end
function GetNumSkillLines() return 1 end
function GetSkillLineInfo() return "Cooking", false, 0, 300, 0, 0, 300 end
function GetTradeSkillLine() return TEST.cookingOpen and "Cooking" or "UNKNOWN", 300, 300 end
function GetNumTradeSkills() return TEST.cookingOpen and 1 or 0 end
function GetTradeSkillRecipeLink() return "|Henchant:7751|h[Brilliant Smallfish]|h" end
function IsTradeSkillLinked() return false end
Enum = {ItemClass = {Weapon = 2}, ItemWeaponSubclass = {Fishingpole = 20},
    WeaponSlot = {MainHand = 0}, ItemEnchantType = {Temporary = 2}, ForbiddenAspect = {ScriptedInput = 1}}
if TEST_FLAVOR == "forever" or TEST_FLAVOR == "retail" then
    function issecretvalue() return false end
    C_Spell = {GetSpellName = spellName}
    C_SpellBook = {IsSpellKnown = knownSpell}
    C_Item = {GetItemInfoInstant = itemInfo, GetItemNameByID = itemName, GetItemCount = itemCount, GetItemIconByID = itemIcon,
        GetWeaponEnchantInfo = function() return {{hasEnchant = TEST.enchantMs ~= nil, enchantType = 2, timeLeft = TEST.enchantMs}} end}
    C_CVar = {GetCVar = GetCVar, SetCVar = SetCVar, GetCVarBool = GetCVarBool,
        SetTempCVar = SetCVar, RemoveTempCVar = function(name) TEST.cvars[name] = "10" end}
    C_PetInfo = {IsPetOrderMoveToPending = function() return false end}
    C_TradeSkillUI = {
        IsTradeSkillReady = function() return TEST.cookingOpen == true end,
        IsTradeSkillLinked = function() return false end, IsTradeSkillGuild = function() return false end,
        IsTradeSkillGuildMember = function() return false end, IsNPCCrafting = function() return false end,
        GetBaseProfessionInfo = function() return {professionID = 185} end,
        GetProfessionInfoBySkillLineID = function(id) assert(id == (TEST_FLAVOR == "retail" and 2548 or 185)); return {skillLevel = 300, maxSkillLevel = 300} end,
        GetRecipeInfo = function(id) return {learned = TEST.known[id] == true} end,
        OpenTradeSkill = function(id) assert(id == 185); TEST.cookingOpen = true end,
    }
    if TEST_FLAVOR == "retail" then
        C_PaperDollInfo = {GetTemporaryEnchantmentInfo = function(slot)
            assert(slot == 28); return TEST.enchantMs and {remainingTimeMs = TEST.enchantMs}
        end}
    end
end
local settings = {}
for _, name in ipairs({"PROXY_ENABLE_INTERACT", "autoLootDefault"}) do
    settings[name] = {value = name == "PROXY_ENABLE_INTERACT" and TEST.cvars.SoftTargetInteract == "3",
        GetValue = function(self) return self.value end,
        SetValue = function(self, value) self.value = value end}
end
Settings = {
    GetSetting = function(name) return settings[name] end,
    OpenToCategory = function(id) TEST.openedCategory = id end, KEYBINDINGS_CATEGORY_ID = 4,
    RegisterCanvasLayoutCategory = function() return {GetID = function() return 42 end} end,
    RegisterAddOnCategory = function() end,
}
MenuUtil = {CreateContextMenu = function(_, build)
    TEST.menu = {}
    build(nil, {CreateTitle = function() end, CreateRadio = function(_, _, selected, choose, id)
        TEST.menu[id] = {selected = selected, choose = choose}
    end})
end}
if TEST_FLAVOR == "forever" then
    NativeTestInteract = {
        IsForbidden = function() return false end, HasAccessConstraints = function() return false end,
        HasAnyForbiddenAspects = function() return false end, GetName = function() return "NativeTestInteract" end,
        GetScript = function() return function() end end,
    }
    GamepadMainActionBarFrame = {PageUnit = {actionBars = {topBar = {Right = {ActionButton1 = NativeTestInteract}}}}}
end
SlashCmdList = {}
function IsFishingLoot() return TEST.fishingLoot == true end
function GetNumLootItems() return #TEST.loot end
function GetLootSlotLink(slot) return TEST.loot[slot][1] end
function GetLootSlotInfo(slot) return 1234, TEST.loot[slot][2], TEST.loot[slot][3] end
function Event(event, ...)
    local unit = ...
    for _, frame in ipairs(TEST.frames) do
        if (frame.events[event] or (frame.units[event] and frame.units[event] == unit)) and frame.scripts.OnEvent then
            frame.scripts.OnEvent(frame, event, ...)
        end
    end
end
function Tick(elapsed)
    elapsed = elapsed or 1
    TEST.now = TEST.now + elapsed
    for _, frame in ipairs(TEST.frames) do
        if frame:IsVisible() and frame.scripts.OnUpdate then frame.scripts.OnUpdate(frame, elapsed) end
    end
end
function FindText(text)
    for _, frame in ipairs(TEST.frames) do if frame.text == text then return frame end end
end
function AssertSavedPosition(frame, saved)
    local point = frame.point
    assert(point and point[1] == "CENTER" and point[2] == UIParent and point[3] == "CENTER"
        and point[4] == saved.x and point[5] == saved.y,
        "Restoring a moved window preserves the saved offset from the screen center")
end
'''

CHECKS = r'''
local stats = FindText("Catch journal & cooking guide").parent
assert(not stats:IsShown(), "Stats start hidden before saved state is loaded")
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
assert(not stats:IsShown(), "The journal stays minimized until the player opens it")
assert(BankFishingStartupStatsCheckbox == nil and BankFishingDB.ui.showStatsOnStartup == nil,
    "The removed startup preference cannot reopen the journal")
assert(BankFishingDB.total == 6 and BankFishingDB.items["5555"].total == 6, "Existing catch history survives login")
local hud = BankFishingScreenButton
AssertSavedPosition(hud, BankFishingDB.ui.fishingButton)
AssertSavedPosition(stats, BankFishingDB.ui.statsWindow)
if TEST_FLAVOR ~= "retail" then assert(not hud:IsShown(), "Classic HUD requires an equipped pole") end
local slot = TEST_FLAVOR == "retail" and 28 or 16
TEST.inventory[slot] = TEST_FLAVOR == "retail" and 900001 or 6256
Event("PLAYER_EQUIPMENT_CHANGED", slot)
assert(hud:IsShown(), "Equipped fishing tool shows controls")
local journal = BankFishingJournalButton
assert(journal and journal:IsVisible(), "The journal shortcut appears with the fishing toolbar")
local function CombatJournalClick(shown)
    local errorCount = #TEST.errors
    TEST.combat = true
    journal.scripts.OnClick(journal, "LeftButton")
    TEST.combat = false
    assert(stats:IsShown() == shown, "A combat journal click leaves the current visibility unchanged")
    assert(#TEST.errors == errorCount + 1 and TEST.errors[#TEST.errors]:find("after combat", 1, true),
        "A blocked journal click explains that the player must wait until combat ends")
end
assert(addon.Compat.GetFishingPoleSlot() == slot)
addon.OpenSettings()
assert(TEST.openedCategory == 42)
CombatJournalClick(false)
journal.scripts.OnClick(journal, "LeftButton")
assert(stats:IsShown(), "The journal shortcut opens the existing stats window")
for _, entry in ipairs({{hud, "fishingButton", 330, -49}, {stats, "statsWindow", 505, -47}}) do
    local frame, key, x, y = unpack(entry)
    frame.scripts.OnDragStart(frame)
    assert(frame.moving == true, "Moved controls retain their drag-start handler")
    frame.x, frame.y = x, y
    frame.scripts.OnDragStop(frame)
    local parentX, parentY = UIParent:GetCenter()
    assert(not frame.moving and BankFishingDB.ui[key].x == x - parentX
        and BankFishingDB.ui[key].y == y - parentY,
        "Dragging saves the final position relative to the screen center")
end
local background
for _, frame in ipairs(TEST.frames) do
    if frame.kind == "Frame" and frame.parent == hud and frame.scripts.OnDragStart then
        assert(not background, "The toolbar has one shared draggable background")
        background = frame
    end
end
assert(background and background.dragButtons[1] == "LeftButton" and background.dragButtons[2] == "RightButton",
    "The toolbar background can be dragged using either mouse button")
local dragSources = {hud, background, BankFishingLureButton, BankFishingCampfireButton, journal}
for index, frame in ipairs(dragSources) do
    if frame ~= background then
        assert(#frame.dragButtons == 1 and frame.dragButtons[1] == "RightButton",
            "Action controls retain left-click actions by using right-button dragging")
    end
    local buttons = frame == background and {"LeftButton", "RightButton"} or {"RightButton"}
    for _, mouseButton in ipairs(buttons) do
        frame.scripts.OnMouseDown(frame, mouseButton)
        assert(not frame.toolbarDragged, "A fresh mouse press resets the previous drag marker")
        frame.scripts.OnDragStart(frame, mouseButton)
        assert(frame.toolbarDragged and hud.moving, "Every drag source moves the shared fishing toolbar")
        if frame ~= hud then assert(not frame.moving, "Individual icons do not move independently") end
        hud.x, hud.y = 330 + index * 17, -49 - index * 13
        frame.scripts.OnDragStop(frame)
        local parentX, parentY = UIParent:GetCenter()
        assert(not hud.moving and BankFishingDB.ui.fishingButton.x == hud.x - parentX
            and BankFishingDB.ui.fishingButton.y == hud.y - parentY,
            "Dragging any toolbar surface saves the shared toolbar position")
    end
    local menuBefore, shownBefore = TEST.menu, stats:IsShown()
    if frame == BankFishingLureButton or frame == BankFishingCampfireButton then
        frame.scripts.PostClick(frame, "RightButton")
        assert(TEST.menu == menuBefore, "Releasing a right-drag does not open an item menu")
    elseif frame == journal then
        frame.scripts.OnClick(frame, "RightButton")
        assert(stats:IsShown() == shownBefore, "Releasing a journal drag does not toggle the journal")
    end
    local movementCalls = hud.startMovingCalls
    local stopCalls = hud.stopMovingCalls or 0
    local savedX, savedY = BankFishingDB.ui.fishingButton.x, BankFishingDB.ui.fishingButton.y
    frame.scripts.OnMouseDown(frame, "RightButton")
    TEST.combat = true
    frame.scripts.OnDragStart(frame, "RightButton")
    frame.scripts.OnDragStop(frame)
    TEST.combat = false
    assert(not hud.moving and hud.startMovingCalls == movementCalls,
        "No toolbar drag source starts protected movement during combat")
    Event("PLAYER_REGEN_ENABLED")
    assert((hud.stopMovingCalls or 0) == stopCalls
        and BankFishingDB.ui.fishingButton.x == savedX and BankFishingDB.ui.fishingButton.y == savedY,
        "A drag attempted during combat never stops movement or queues a phantom position save")
    frame.scripts.OnMouseDown(frame, "RightButton")
    assert(not frame.toolbarDragged)
end
local lureShortcut, campShortcut = BankFishingLureButton, BankFishingCampfireButton
local menuBefore = TEST.menu
lureShortcut.scripts.PostClick(lureShortcut, "RightButton")
assert(TEST.menu ~= menuBefore and TEST.menu[6532], "A normal lure right-click still opens its selector after dragging")
menuBefore = TEST.menu
campShortcut.scripts.PostClick(campShortcut, "RightButton")
assert((TEST_FLAVOR == "forever" and TEST.menu ~= menuBefore and TEST.menu[279981])
    or (TEST_FLAVOR ~= "forever" and TEST.menu == menuBefore),
    "Normal camp right-click retains the appropriate client menu behavior after dragging")
local shownBefore = stats:IsShown()
journal.scripts.OnMouseDown(journal, "LeftButton")
journal.scripts.OnClick(journal, "LeftButton")
assert(stats:IsShown() ~= shownBefore, "A normal journal click still works after dragging")
journal.scripts.OnMouseDown(journal, "LeftButton")
journal.scripts.OnClick(journal, "LeftButton")
assert(stats:IsShown() == shownBefore)
for index, entry in ipairs({{background, hud, "fishingButton"}, {stats, stats, "statsWindow"}}) do
    local source, mover, key = unpack(entry)
    if source.scripts.OnMouseDown then source.scripts.OnMouseDown(source, "RightButton") end
    source.scripts.OnDragStart(source, source == stats and "LeftButton" or "RightButton")
    assert(mover.moving, "A real drag starts before combat interrupts it")
    mover.x, mover.y = 640 + index * 11, 125 - index * 19
    local stopCalls = mover.stopMovingCalls or 0
    local savedX, savedY = BankFishingDB.ui[key].x, BankFishingDB.ui[key].y
    TEST.combat = true
    Event("PLAYER_REGEN_DISABLED")
    source.scripts.OnDragStop(source)
    assert(mover.moving and (mover.stopMovingCalls or 0) == stopCalls
        and BankFishingDB.ui[key].x == savedX and BankFishingDB.ui[key].y == savedY,
        "A combat-interrupted drag defers the protected stop and position save")
    TEST.combat = false
    Event("PLAYER_REGEN_ENABLED")
    local parentX, parentY = UIParent:GetCenter()
    assert(not mover.moving and mover.stopMovingCalls == stopCalls + 1
        and BankFishingDB.ui[key].x == mover.x - parentX and BankFishingDB.ui[key].y == mover.y - parentY,
        "Leaving combat flushes the queued drag position exactly once")
    Event("PLAYER_REGEN_ENABLED")
    assert(mover.stopMovingCalls == stopCalls + 1, "Flushed drag positions do not stop movement again")
end
local startCalls, stopCalls = stats.startMovingCalls, stats.stopMovingCalls
local savedX, savedY = BankFishingDB.ui.statsWindow.x, BankFishingDB.ui.statsWindow.y
TEST.combat = true
stats.scripts.OnDragStart(stats, "LeftButton")
stats.scripts.OnDragStop(stats)
TEST.combat = false
Event("PLAYER_REGEN_ENABLED")
assert(not stats.moving and stats.startMovingCalls == startCalls and stats.stopMovingCalls == stopCalls
    and BankFishingDB.ui.statsWindow.x == savedX and BankFishingDB.ui.statsWindow.y == savedY,
    "A journal drag attempted during combat never queues a phantom stop or position save")
CombatJournalClick(true)
journal.scripts.OnClick(journal, "LeftButton")
assert(not stats:IsShown(), "The journal shortcut closes the existing stats window")
local audio = BankFishingAudioCheckbox
assert(audio, "Audio preference exists")
assert(addon.GetFishingAudioVolume() == 1, "Fishing sound defaults to 100 percent")
local audioVolume = BankFishingAudioVolumeSlider
assert(audioVolume, "Fishing sound volume slider exists")
audio.checked = true
audio.scripts.OnClick(audio)
assert(BankFishingDB.ui.boostFishingSound == true)
TEST.channel = "Fishing"
Event("UNIT_SPELLCAST_CHANNEL_START", "player")
assert(TEST.overrides.J == "INTERACTTARGET", "One bound key switches to the native Interact action")
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 1 and tonumber(TEST.cvars.Sound_SFXVolume) == 1,
    "The default setting selects 100 percent Master and SFX volume")
assert(TEST.cvars.Sound_EnableMusic == "0" and TEST.cvars.Sound_EnableAmbience == "0",
    "Fishing quiets music and ambience")
assert(TEST.cvars.Sound_MusicVolume == "0.4" and TEST.cvars.Sound_AmbienceVolume == "0.5",
    "Muting preserves the player's channel volume preferences")
local _, volumeMaximum = audioVolume:GetMinMaxValues()
audioVolume:SetValue(volumeMaximum * 0.4)
assert(math.abs(BankFishingDB.ui.fishingSoundVolume - 0.4) < 0.0001,
    "The slider saves its selected volume")
assert(math.abs(addon.GetFishingAudioVolume() - 0.4) < 0.0001)
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 0.4 and tonumber(TEST.cvars.Sound_SFXVolume) == 0.4,
    "An active slider adjustment changes both channels")
hud.scripts.PreClick(hud)
if TEST_FLAVOR == "forever" then
    assert(hud.attributes.type == "macro" and hud.attributes.macrotext:find("NativeTestInteract", 1, true), "Forever uses its native reel button")
else
    assert(hud.attributes.type == nil and #TEST.errors > 0, "Missing native reel button has a manual keybind fallback")
    assert(hud.text == "Use bound key", "Other clients identify the supported reel input")
end

TEST.channel = nil
Event("UNIT_SPELLCAST_CHANNEL_STOP", "player")
Tick()
assert(next(TEST.overrides) == nil, "Releasing the reel key restores its cast binding")
assert(TEST.cvars.Sound_MasterVolume == "0.3" and TEST.cvars.Sound_SFXVolume == "0.2", "Original sound volumes are restored")
assert(TEST.cvars.Sound_EnableMusic == "1" and TEST.cvars.Sound_EnableAmbience == "1",
    "Music and ambience return after the cast ends")
local lure = BankFishingLureButton
lure.scripts.PostClick(lure, "RightButton")
assert(TEST.menu[6532])
TEST.menu[6532].choose(6532)
lure.scripts.PreClick(lure, "LeftButton")
assert(lure.attributes.type1 == "macro")
assert(lure.attributes.macrotext1 == "/stopmacro [combat]\n/use item:6532\n/use " .. slot)
lure.scripts.PostClick(lure, "LeftButton")
TEST.channel = "Fishing"
Event("UNIT_SPELLCAST_CHANNEL_START", "player")
TEST.cvars.Sound_SFXVolume = "0.55"
TEST.channel = nil
Event("UNIT_SPELLCAST_CHANNEL_STOP", "player")
Tick()
assert(TEST.cvars.Sound_MasterVolume == "0.3" and TEST.cvars.Sound_SFXVolume == "0.55", "Restoring audio preserves the user's in-session change")
TEST.cvars.Sound_SFXVolume = "0.2"
TEST.channel = "Fishing"
Event("UNIT_SPELLCAST_CHANNEL_START", "player")
TEST.combat = true
Event("PLAYER_REGEN_DISABLED")
assert(TEST.cvars.Sound_MasterVolume == "0.3" and TEST.cvars.Sound_SFXVolume == "0.2", "Combat restores original sound")
TEST.combat = false
TEST.channel = nil
Event("UNIT_SPELLCAST_CHANNEL_STOP", "player")
Tick()
Event("PLAYER_REGEN_ENABLED")
local camp = BankFishingCampfireButton
if TEST_FLAVOR ~= "forever" then
    assert(not TEST.menu[291005] and not TEST.menu[268880], "Forever lures stay outside other client menus")
    TEST.known[818] = true
    camp.scripts.PreClick(camp, "LeftButton")
    assert(camp.attributes.type1 == "spell" and camp.attributes.spell1 == addon.Compat.GetSpellName(818), "Other clients cast their normal campfire spell")
    camp.scripts.PostClick(camp, "LeftButton")
    local menu = TEST.menu
    camp.scripts.PostClick(camp, "RightButton")
    assert(TEST.menu == menu, "Other clients have no Forever camp item selector")
end
addon.ToggleStats()
assert(stats:IsShown(), "Open stats before using its Cooking tab")
FindText("Cooking").scripts.OnClick()
local openCooking = FindText("Open Cooking")
assert(openCooking.scripts.OnClick == nil, "Preserve inherited secure Cooking click handler")
openCooking.scripts.PostClick()
if TEST_FLAVOR ~= "forever" and TEST_FLAVOR ~= "retail" then
    assert(openCooking.attributes.type == "spell" and openCooking.attributes.spell == "Cooking", "Legacy Cooking opens through a secure spell button")
    TEST.cookingOpen = true
end
Event("TRADE_SKILL_LIST_UPDATE")
assert(BankFishingDB.cookingKnown["Player-0-Smoke"][7751] == true, "Current client's learned recipe scan is used")
assert(#addon.CookingRecipes == (TEST_FLAVOR == "forever" and 25 or 22))
addon.ToggleStats()
assert(not stats:IsShown(), "Catch window is hidden for background tracking")
TEST.fishingLoot = true
TEST.loot = {{"|Hitem:6291|h[Raw Brilliant Smallfish]|h", "Raw Brilliant Smallfish", 2}}
Event("LOOT_READY")
Event("LOOT_SLOT_CLEARED", 1)
Event("LOOT_CLOSED")
assert(BankFishingDB.total == 8, "Fishing catches update all-time totals")
assert(not stats:IsShown(), "Recording a catch leaves the hidden window closed")
TEST.inventory[slot] = nil
Event("PLAYER_EQUIPMENT_CHANGED", slot)
if TEST_FLAVOR ~= "retail" then assert(not hud:IsShown(), "Unequipping Classic's pole hides controls") end
local poolSetting = BankFishingPoolPinsCheckbox
poolSetting.checked = false
poolSetting.scripts.OnClick(poolSetting)
assert(BankFishingDB.ui.showFishingPools == false)
TEST.inventory[slot] = TEST_FLAVOR == "retail" and 900001 or 6256
Event("PLAYER_EQUIPMENT_CHANGED", slot)
TEST.channel = "Fishing"
Event("UNIT_SPELLCAST_CHANNEL_START", "player")
assert(TEST.cvars.Sound_EnableMusic == "0" and TEST.cvars.Sound_EnableAmbience == "0")
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(BankFishingDB.ui.enabled == false)
assert(not hud:IsShown(), "Global minimap switch hides controls")
assert(not journal:IsVisible(), "The journal shortcut hides with the disabled toolbar")
assert(TEST.cvars.Sound_MasterVolume == "0.3" and TEST.cvars.Sound_SFXVolume == "0.2")
assert(TEST.cvars.Sound_EnableMusic == "1" and TEST.cvars.Sound_EnableAmbience == "1",
    "Switching the addon off during a cast restores music and ambience")
TEST.channel = nil
'''

AUDIO_CHECKS = r'''
local function VerifyUnchangedChannels()
    assert(TEST.cvars.Sound_MusicVolume == "0.4" and TEST.cvars.Sound_AmbienceVolume == "0.5")
    assert(TEST.cvars.Sound_EnableDialog == "1" and TEST.cvars.Sound_EnablePetSounds == "1")
    assert(TEST.cvars.Sound_EnableSoundWhenGameIsInBG == "0")
    for _, entry in ipairs(TEST.cvarWrites) do
        assert(entry.name ~= "Sound_EnableDialog" and entry.name ~= "Sound_EnablePetSounds"
            and entry.name ~= "Sound_EnableSoundWhenGameIsInBG", "Unrelated sound preferences are never written")
    end
end
local function VerifyOriginalAudio(master, sfx)
    assert(tonumber(TEST.cvars.Sound_MasterVolume) == master)
    assert(tonumber(TEST.cvars.Sound_SFXVolume) == sfx)
    assert(TEST.cvars.Sound_EnableMusic == "1" and TEST.cvars.Sound_EnableAmbience == "1")
    VerifyUnchangedChannels()
end

addon.SetFishingAudioEnabled(false)
local writes = #TEST.cvarWrites
addon.SetFishingAudioVolume(-1)
assert(addon.GetFishingAudioVolume() == 0)
addon.SetFishingAudioVolume(4)
assert(addon.GetFishingAudioVolume() == 1)
addon.SetFishingAudioVolume(nil)
assert(addon.GetFishingAudioVolume() == 1)
addon.SetFishingAudioVolume("invalid")
assert(addon.GetFishingAudioVolume() == 1)
addon.SetFishingAudioVolume(0 / 0)
assert(addon.GetFishingAudioVolume() == 1, "NaN is replaced by the default volume")
addon.SetFishingAudioVolume(math.huge)
assert(addon.GetFishingAudioVolume() == 1)
addon.SetFishingAudioVolume(-math.huge)
assert(addon.GetFishingAudioVolume() == 1)
addon.SetFishingAudioVolume(0.4)
addon.UpdateFishingAudio(false)
assert(#TEST.cvarWrites == writes, "Idle volume selection and duplicate stop calls write no CVars")

TEST.cvars.Sound_EnableAllSound, TEST.cvars.Sound_EnableSFX = "0", "0"
addon.SetFishingAudioEnabled(true)
addon.UpdateFishingAudio(true)
assert(TEST.cvars.Sound_EnableAllSound == "0" and TEST.cvars.Sound_EnableSFX == "0",
    "The splash setting respects a muted game")
assert(#TEST.cvarWrites == writes, "Muted fishing makes no sound changes")
addon.UpdateFishingAudio(false)
assert(TEST.cvars.Sound_EnableAllSound == "0" and TEST.cvars.Sound_EnableSFX == "0",
    "Original sound enable flags return after fishing")
TEST.cvars.Sound_EnableAllSound, TEST.cvars.Sound_EnableSFX = "1", "1"

TEST.cvars.Sound_MasterVolume, TEST.cvars.Sound_SFXVolume = "0.9", "0.95"
addon.SetFishingAudioEnabled(true)
addon.UpdateFishingAudio(true)
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 0.4 and tonumber(TEST.cvars.Sound_SFXVolume) == 0.4,
    "The selected level also lowers louder original settings")
writes = #TEST.cvarWrites
addon.UpdateFishingAudio(true)
addon.SetFishingAudioVolume(0.4)
assert(#TEST.cvarWrites == writes, "Duplicate updates preserve the first snapshot without repeated writes")
addon.SetFishingAudioVolume(0.6)
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 0.6 and tonumber(TEST.cvars.Sound_SFXVolume) == 0.6)
addon.UpdateFishingAudio(false)
VerifyOriginalAudio(0.9, 0.95)

addon.SetFishingAudioVolume(0.4)
addon.UpdateFishingAudio(true)
TEST.cvars.Sound_SFXVolume = "0.55"
addon.SetFishingAudioVolume(0.6)
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 0.6)
assert(TEST.cvars.Sound_SFXVolume == "0.55", "Changing the slider preserves an external SFX edit")
addon.UpdateFishingAudio(false)
VerifyOriginalAudio(0.9, 0.55)
TEST.cvars.Sound_SFXVolume = "0.95"

for _, event in ipairs({"UNIT_SPELLCAST_INTERRUPTED", "PLAYER_REGEN_DISABLED", "PLAYER_LEAVING_WORLD", "PLAYER_LOGOUT"}) do
    addon.UpdateFishingAudio(true)
    assert(TEST.cvars.Sound_EnableMusic == "0" and TEST.cvars.Sound_EnableAmbience == "0")
    Event(event, "player")
    VerifyOriginalAudio(0.9, 0.95)
end
addon.UpdateFishingAudio(true)
addon.SetFishingAudioEnabled(false)
VerifyOriginalAudio(0.9, 0.95)

addon.SetFishingAudioEnabled(true)
addon.SetFishingAudioVolume(0.4)
addon.UpdateFishingAudio(true)
TEST.failCVar, TEST.failCount = "Sound_MasterVolume", 1
addon.UpdateFishingAudio(false)
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 0.4, "Failed restoration leaves the original snapshot available")
addon.UpdateFishingAudio(false)
VerifyOriginalAudio(0.9, 0.95)
TEST.failCVar = nil
addon.SetFishingAudioEnabled(false)
TEST.cvars.Sound_MasterVolume, TEST.cvars.Sound_SFXVolume = "0.3", "0.2"
'''

SYNC_AUDIO_CHECKS = r'''
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(BankFishingDB.ui.enabled == true)
local slider = BankFishingAudioVolumeSlider
local audioPanel = BankFishingAudioCheckbox.parent
audioPanel:Show()
assert(audioPanel:IsVisible(), "Synchronous CVar refresh test keeps the settings panel visible")
TEST.emitCVarUpdate = true
local _, maximum = slider:GetMinMaxValues()
slider:SetValue(maximum)
TEST.channel = "Fishing"
Event("UNIT_SPELLCAST_CHANNEL_START", "player")
assert(TEST.cvars.Sound_EnableMusic == "0" and TEST.cvars.Sound_EnableAmbience == "0")
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 1 and tonumber(TEST.cvars.Sound_SFXVolume) == 1)
assert(BankFishingDB.ui.fishingSoundVolume == 1)

local callbacks = TEST.cvarUpdateCount or 0
slider:SetValue(maximum * 0.65)
assert(math.abs(BankFishingDB.ui.fishingSoundVolume - 0.65) < 0.0001,
    "Synchronous CVar refresh preserves the player's selected slider preference")
assert(math.abs(addon.GetFishingAudioVolume() - 0.65) < 0.0001)
assert(tonumber(TEST.cvars.Sound_MasterVolume) == 0.65 and tonumber(TEST.cvars.Sound_SFXVolume) == 0.65,
    "The visible slider applies the selected mid-cast volume")
assert(TEST.cvarUpdateCount > callbacks and TEST.cvarEventDepth == 0)
assert(TEST.maximumCVarEventDepth == 1, "Panel refresh does not recursively write sound settings")

TEST.channel = nil
Event("UNIT_SPELLCAST_CHANNEL_STOP", "player")
Tick()
assert(TEST.cvars.Sound_MasterVolume == "0.3" and TEST.cvars.Sound_SFXVolume == "0.2")
assert(TEST.cvars.Sound_EnableMusic == "1" and TEST.cvars.Sound_EnableAmbience == "1")
assert(math.abs(BankFishingDB.ui.fishingSoundVolume - 0.65) < 0.0001,
    "Restoration refresh leaves the selected preference intact")
local writes = #TEST.cvarWrites
slider:SetValue(maximum * 0.4)
assert(#TEST.cvarWrites == writes, "An idle slider change does not touch game sound settings")
assert(math.abs(BankFishingDB.ui.fishingSoundVolume - 0.4) < 0.0001)
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(BankFishingDB.ui.enabled == false)
TEST.emitCVarUpdate = false
audioPanel:Hide()
'''

FLAVORS = {"forever": 16001, "retail": 120105, "era": 11509, "tbc": 20506, "wrath": 38002, "cataclysm": 40402, "mop": 50504}

def manifest_scripts():
    manifest = ADDON / "BankFishing.toc"
    scripts = [line.strip() for line in manifest.read_text().splitlines() if line.strip() and not line.startswith("#")]
    required = {"Compatibility.lua", "CookingRecipes.lua", "FishingAudio.lua", "PoolData.lua", "FishingPools.lua", "BankFishing.lua"}
    assert set(scripts) == required, ("Manifest does not load all cross-client modules yet", scripts)
    for other in ADDON.glob("*.toc"):
        other_scripts = [line.strip() for line in other.read_text().splitlines() if line.strip() and not line.startswith("#")]
        assert other_scripts == scripts, ("Client manifests must load the same module sequence", other.name)
    return scripts

def to_python(value):
    if hasattr(value, "items"):
        return {key: to_python(item) for key, item in value.items()}
    return value


def check_startup_modes(scripts, flavor, interface):
    for preference in (None, False, True):
        for enabled in (False, True):
            ui = {"enabled": enabled}
            if preference is not None:
                ui["showStatsOnStartup"] = preference
            saved = {"total": 6, "items": {"5555": {"name": "Old fish", "total": 6}}, "ui": ui}
            for phase in ("login", "reload after manually opening"):
                lua = LuaRuntime()
                lua.globals().TEST_FLAVOR = flavor
                lua.globals().TEST_INTERFACE = interface
                lua.execute(MOCKS)
                lua.globals().BankFishingDB = lua.table_from(saved, recursive=True)
                namespace = lua.table()
                for name in scripts:
                    lua.execute((ADDON / name).read_bytes(), "BankFishing", namespace)
                lua.globals().addon = namespace
                lua.execute(r'''
local stats = FindText("Catch journal & cooking guide").parent
assert(not stats:IsShown(), "Window starts hidden before startup restoration")
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
assert(not stats:IsShown(), "Every login and reload starts with the journal minimized")
assert(BankFishingDB.total == 6 and BankFishingDB.items["5555"].total == 6)
assert(BankFishingStartupStatsCheckbox == nil and BankFishingDB.ui.showStatsOnStartup == nil,
    "Legacy true, false and missing startup preferences are retired")
local slot = TEST_FLAVOR == "retail" and 28 or 16
TEST.inventory[slot] = TEST_FLAVOR == "retail" and 900001 or 6256
Event("PLAYER_EQUIPMENT_CHANGED", slot)
if not BankFishingDB.ui.enabled then
    BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
end
assert(not stats:IsShown(), "Enabling the fishing controls keeps the journal minimized")
local journal = BankFishingJournalButton
assert(journal:IsVisible())
journal.scripts.OnClick(journal, "LeftButton")
assert(stats:IsShown(), "The player can explicitly open the minimized journal")
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(not stats:IsShown(), "Disabling the addon hides an open journal")
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(not stats:IsShown(), "Re-enabling never automatically opens the journal")
SlashCmdList.BANKFISHING("stats")
assert(stats:IsShown(), "The stats command still opens the journal explicitly")
SlashCmdList.BANKFISHING("stats")
assert(not stats:IsShown())
FindText("Toggle Catch Stats").scripts.OnClick()
assert(stats:IsShown(), "The settings button still opens the journal explicitly")
''')
                saved = to_python(lua.globals().BankFishingDB)


def check_lure_reminders(scripts, flavor, interface):
    lua = LuaRuntime()
    lua.globals().TEST_FLAVOR = flavor
    lua.globals().TEST_INTERFACE = interface
    lua.execute(MOCKS)
    lua.execute('BankFishingDB = {total = 6, items = {["5555"] = {name = "Old fish", total = 6}}, ui = {enabled = true, lureID = 6532}}')
    namespace = lua.table()
    for name in scripts:
        lua.execute((ADDON / name).read_bytes(), "BankFishing", namespace)
    lua.globals().addon = namespace
    lua.execute(r'''
local slot = TEST_FLAVOR == "retail" and 28 or 16
local pole = TEST_FLAVOR == "retail" and 900001 or 6256
local secondPole = TEST_FLAVOR == "retail" and 900002 or 6365
TEST.inventory[slot] = pole
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
local button = BankFishingLureButton
local glow = BankFishingLureExpiryGlow
local sound = BankFishingLureSoundCheckbox
assert(button:IsVisible() and glow and sound)
sound.parent.scripts.OnShow()
assert(sound.checked == false and BankFishingDB.ui.lureExpirySound ~= true,
    "Lure expiry sound starts as an opt-in preference")
assert(not glow:IsShown() and #TEST.sounds == 0, "Startup without a lure is quiet")

local countText, timerText
for _, frame in ipairs(TEST.frames) do
    if frame.parent == button and frame.kind == "FontString" and frame.point then
        if frame.point[1] == "BOTTOMRIGHT" then countText = frame end
        if frame.point[1] == "TOP" then timerText = frame end
    end
end
assert(countText and timerText)
local function Count(quantity)
    TEST.bag[6532] = quantity
    Event("BAG_UPDATE_DELAYED")
    assert(countText.text == tostring(quantity))
    return unpack(countText.textColor)
end
local red, green, blue = Count(0)
assert(red >= 0.9 and green < 0.5 and blue < 0.5, "Empty lure supply is red")
for quantity = 1, 3 do
    red, green, blue = Count(quantity)
    assert(red >= 0.9 and green >= 0.5 and blue < 0.5, "One to three lures use amber text")
end
red, green, blue = Count(4)
assert(red == 1 and green == 1 and blue == 1, "Larger supplies use white text")
assert(not glow:IsShown() and #TEST.sounds == 0, "Bag changes do not invent an expiry")

TEST.enchantMs = 1000
Event("BAG_UPDATE_DELAYED")
assert(timerText.text == "0:01")
Tick(0.4)
TEST.enchantMs = nil
Tick(0.4)
assert(not glow:IsShown(), "The lure timer is polled at one-second intervals")
Tick(0.3)
assert(glow:IsShown() and #TEST.sounds == 0, "An observed expiry pulses silently by default")
assert(timerText.text == "--" and button.attributes.type1 == nil,
    "Expiry preserves the countdown display and never applies another lure")
Tick(4.1)
assert(not glow:IsShown(), "The brief pulse ends after four seconds")
Tick(5)
assert(not glow:IsShown() and #TEST.sounds == 0, "Further empty timer polls do not repeat the cue")

sound.checked = true
sound.scripts.OnClick(sound)
assert(BankFishingDB.ui.lureExpirySound == true)
TEST.enchantMs = 1000
Event("BAG_UPDATE_DELAYED")
TEST.enchantMs = nil
Tick(1)
assert(glow:IsShown() and #TEST.sounds == 1, "Sound opt-in plays one cue for an expiry")
Tick(1)
Tick(1)
assert(#TEST.sounds == 1, "An empty timer cannot repeat its sound")
Event("BAG_UPDATE_DELAYED")
button.scripts.PostClick(button, "RightButton")
TEST.menu[6530].choose(6530)
TEST.menu[6532].choose(6532)
assert(glow:IsShown() and #TEST.sounds == 1,
    "Bag redraws and menu selections cannot repeat the current expiry cue")
TEST.enchantMs = 2000
Event("BAG_UPDATE_DELAYED")
assert(not glow:IsShown() and timerText.text == "0:02", "Reapplying a lure clears the previous pulse")
TEST.enchantMs = nil
Tick(2)
assert(glow:IsShown() and #TEST.sounds == 2, "A newly applied lure arms the next expiry cue")

TEST.enchantMs = 10000
Event("BAG_UPDATE_DELAYED")
TEST.enchantMs = nil
Tick(1)
assert(not glow:IsShown() and #TEST.sounds == 2, "A transient zero before the observed deadline stays quiet")
TEST.enchantMs = 7000
Event("BAG_UPDATE_DELAYED")
assert(not glow:IsShown() and #TEST.sounds == 2, "Recovered timer data does not create an alert")
TEST.enchantMs = nil
Tick(1)
assert(not glow:IsShown() and #TEST.sounds == 2)
Tick(6)
assert(glow:IsShown() and #TEST.sounds == 3, "Zero timer data at the deadline creates one expiry cue")

TEST.enchantMs = 20000
Event("BAG_UPDATE_DELAYED")
TEST.inventory[slot], TEST.enchantMs = secondPole, nil
Event("PLAYER_EQUIPMENT_CHANGED", slot)
Tick(30)
assert(not glow:IsShown() and #TEST.sounds == 3, "Changing to another bare pole clears the old deadline")
TEST.enchantMs = 10000
Event("BAG_UPDATE_DELAYED")
TEST.inventory[slot], TEST.enchantMs = nil, nil
Event("PLAYER_EQUIPMENT_CHANGED", slot)
Tick(20)
TEST.inventory[slot] = pole
Event("PLAYER_EQUIPMENT_CHANGED", slot)
assert(not glow:IsShown() and #TEST.sounds == 3, "Unequipping and equipping a bare pole remain quiet")

TEST.enchantMs = 10000
Event("BAG_UPDATE_DELAYED")
addon.ToggleFishingButton()
assert(not button:IsVisible() and not glow:IsShown())
TEST.enchantMs = nil
Tick(20)
addon.ToggleFishingButton()
assert(button:IsVisible() and not glow:IsShown() and #TEST.sounds == 3,
    "A hidden toolbar resets its observed lure rather than alerting on show")

TEST.enchantMs = 10000
Event("BAG_UPDATE_DELAYED")
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
TEST.enchantMs = nil
Tick(20)
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(button:IsVisible() and not glow:IsShown() and #TEST.sounds == 3,
    "Global off and on clear the old lure state")
assert(TEST.bag[6532] == 4 and button.attributes.type1 == nil,
    "Reminders never consume, select or apply a lure automatically")

TEST.enchantMs = 5000
Event("BAG_UPDATE_DELAYED")
TEST.enchantMs = nil
Tick(60)
assert(glow:IsShown() and #TEST.sounds == 4, "A long frame still produces one expiry cue")
assert(TEST.sounds[4].soundID == 8960, "The optional alert uses WoW's ready-check sound")
Tick(0.2)
assert(glow:IsShown() and glow:GetAlpha() < 1, "The expiry border pulses instead of staying solid")
Tick(4.1)
assert(not glow:IsShown() and #TEST.sounds == 4)

TEST.enchantMs = 1000
Event("BAG_UPDATE_DELAYED")
TEST.enchantMs = nil
Tick(1)
assert(glow:IsShown() and #TEST.sounds == 5)
addon.ToggleFishingButton()
assert(not glow:IsShown() and glow:GetAlpha() == 1, "Hiding during a pulse clears its visual state")
addon.ToggleFishingButton()
assert(not glow:IsShown() and #TEST.sounds == 5, "Showing the toolbar cannot replay a cleared pulse")
''')

    saved = to_python(lua.globals().BankFishingDB)
    reload_lua = LuaRuntime()
    reload_lua.globals().TEST_FLAVOR = flavor
    reload_lua.globals().TEST_INTERFACE = interface
    reload_lua.execute(MOCKS)
    reload_lua.globals().BankFishingDB = reload_lua.table_from(saved, recursive=True)
    reload_namespace = reload_lua.table()
    for name in scripts:
        reload_lua.execute((ADDON / name).read_bytes(), "BankFishing", reload_namespace)
    reload_lua.execute(r'''
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
local sound = BankFishingLureSoundCheckbox
sound.parent.scripts.OnShow()
assert(BankFishingDB.ui.lureExpirySound == true and sound.checked == true,
    "The opt-in sound preference survives a complete reload")
assert(#TEST.sounds == 0 and not BankFishingLureExpiryGlow:IsShown(), "Reloading never replays an expiry")
''')


def check_pool_visibility(scripts, flavor, interface):
    def load_with_pool(saved):
        lua = LuaRuntime()
        lua.globals().TEST_FLAVOR = flavor
        lua.globals().TEST_INTERFACE = interface
        lua.execute(MOCKS)
        lua.globals().BankFishingDB = lua.table_from(saved, recursive=True)
        namespace = lua.table()
        for name in scripts:
            lua.execute((ADDON / name).read_bytes(), "BankFishing", namespace)
        lua.globals().addon = namespace
        lua.execute(r'''
-- Put one known pool exactly at the mocked player position so an enabled
-- renderer must create a visible pin, rather than merely save a preference.
addon.PoolLocations = {[1413] = {50005000}}
local slot = TEST_FLAVOR == "retail" and 28 or 16
TEST.inventory[slot] = TEST_FLAVOR == "retail" and 900001 or 6256
function VisiblePoolPins()
    local visible = 0
    for _, frame in ipairs(TEST.frames) do
        if frame.kind == "Texture" and type(frame.file) == "string"
            and frame.file:match("FishingPoolFish%.tga$") and frame:IsVisible() then
            visible = visible + 1
        end
    end
    return visible
end
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
BankFishingPoolPinsCheckbox.parent.scripts.OnShow()
''')
        return lua, namespace

    lua, namespace = load_with_pool({"ui": {"enabled": True, "showFishingPools": True}})
    if not namespace.Compat.supportsPoolData:
        lua.execute('''
assert(VisiblePoolPins() == 0 and #TEST.tickers == 0,
    "Clients without matching pool data never start the minimap renderer")
assert(BankFishingPoolPinsCheckbox.enabled == false)
''')
        return

    lua.execute(r'''
local setting = BankFishingPoolPinsCheckbox
assert(setting.enabled and setting.checked == true and VisiblePoolPins() == 1,
    "An equipped rod and enabled pool preference show a nearby known pool")
local ticker = TEST.tickers[#TEST.tickers]
assert(ticker and not ticker.canceled)
setting.checked = false
setting.scripts.OnClick(setting)
assert(BankFishingDB.ui.showFishingPools == false and VisiblePoolPins() == 0 and ticker.canceled,
    "Unchecking pool pins hides the existing pin and cancels its updates immediately")
local tickerCount = #TEST.tickers
local slot = TEST_FLAVOR == "retail" and 28 or 16
local rod = TEST.inventory[slot]
TEST.inventory[slot] = nil
Event("PLAYER_EQUIPMENT_CHANGED", slot)
TEST.inventory[slot] = rod
Event("PLAYER_EQUIPMENT_CHANGED", slot)
assert(VisiblePoolPins() == 0 and #TEST.tickers == tickerCount,
    "Re-equipping a rod does not override the disabled pool preference")
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(BankFishingDB.ui.enabled == true and BankFishingDB.ui.showFishingPools == false
    and VisiblePoolPins() == 0 and #TEST.tickers == tickerCount,
    "Switching the addon off and on keeps pool pins disabled")
''')
    saved = to_python(lua.globals().BankFishingDB)
    reloaded, _ = load_with_pool(saved)
    reloaded.execute(r'''
local setting = BankFishingPoolPinsCheckbox
assert(BankFishingDB.ui.enabled == true and BankFishingDB.ui.showFishingPools == false,
    "The disabled pool preference survives a full addon reload while the addon stays enabled")
assert(BankFishingScreenButton:IsVisible() and setting.checked == false
    and VisiblePoolPins() == 0 and #TEST.tickers == 0,
    "Reloading with a rod equipped leaves saved-disabled pins hidden without an updater")
setting.checked = true
setting.scripts.OnClick(setting)
local ticker = TEST.tickers[#TEST.tickers]
assert(BankFishingDB.ui.showFishingPools == true and VisiblePoolPins() == 1 and ticker and not ticker.canceled,
    "Rechecking pool pins restores the nearby pool immediately after reload")
setting.checked = false
setting.scripts.OnClick(setting)
assert(VisiblePoolPins() == 0 and ticker.canceled,
    "The re-enabled renderer can still be switched off immediately")
''')


def main():
    scripts = manifest_scripts()
    for flavor, interface in FLAVORS.items():
        lua = LuaRuntime()
        lua.globals().TEST_FLAVOR = flavor
        lua.globals().TEST_INTERFACE = interface
        lua.execute(MOCKS)
        lua.execute('''BankFishingDB = {total = 6, items = {["5555"] = {name = "Old fish", total = 6}},
            ui = {enabled = true, fishingButton = {x = 138, y = -205}, statsWindow = {x = -217, y = 86}}}''')
        namespace = lua.table()
        for name in scripts:
            lua.execute((ADDON / name).read_bytes(), "BankFishing", namespace)
        lua.globals().addon = namespace
        lua.execute(CHECKS)
        lua.execute(AUDIO_CHECKS)
        lua.execute(SYNC_AUDIO_CHECKS)
        saved = to_python(lua.globals().BankFishingDB)
        reload_lua = LuaRuntime()
        reload_lua.globals().TEST_FLAVOR = flavor
        reload_lua.globals().TEST_INTERFACE = interface
        reload_lua.execute(MOCKS)
        reload_lua.globals().BankFishingDB = reload_lua.table_from(saved, recursive=True)
        reload_namespace = reload_lua.table()
        for name in scripts:
            reload_lua.execute((ADDON / name).read_bytes(), "BankFishing", reload_namespace)
        reload_lua.globals().addon = reload_namespace
        reload_lua.execute('''
Event("ADDON_LOADED", "BankFishing")
Event("PLAYER_LOGIN")
assert(BankFishingDB.total == 8 and BankFishingDB.ui.enabled == false)
assert(BankFishingDB.ui.boostFishingSound == true and BankFishingDB.ui.showFishingPools == false)
assert(math.abs(BankFishingDB.ui.fishingSoundVolume - 0.4) < 0.0001)
assert(BankFishingDB.ui.showStatsOnStartup == nil, "A removed startup preference is not saved again")
assert(not FindText("Catch journal & cooking guide").parent:IsShown(),
    "The journal stays minimized after a full addon reload")
assert(not BankFishingScreenButton:IsShown(), "Saved global off survives a full addon reload")
AssertSavedPosition(BankFishingScreenButton, BankFishingDB.ui.fishingButton)
AssertSavedPosition(FindText("Catch journal & cooking guide").parent, BankFishingDB.ui.statsWindow)
local audio = BankFishingAudioCheckbox
audio.parent.scripts.OnShow()
assert(audio.checked == true and BankFishingPoolPinsCheckbox.checked == false)
assert(math.abs(addon.GetFishingAudioVolume() - 0.4) < 0.0001)
assert(BankFishingStartupStatsCheckbox == nil)
assert(TEST.cvars.Sound_MasterVolume == "0.3" and TEST.cvars.Sound_SFXVolume == "0.2")
local stats = FindText("Catch journal & cooking guide").parent
local journal = BankFishingJournalButton
assert(not journal:IsVisible(), "A saved disabled toolbar also hides its journal shortcut after reload")
local slot = TEST_FLAVOR == "retail" and 28 or 16
TEST.inventory[slot] = TEST_FLAVOR == "retail" and 900001 or 6256
Event("PLAYER_EQUIPMENT_CHANGED", slot)
assert(not journal:IsVisible(), "Equipping a pole while globally disabled leaves the shortcut hidden")
BankFishingMinimapButton.scripts.OnClick(BankFishingMinimapButton, "LeftButton")
assert(journal:IsVisible() and not stats:IsShown(), "Re-enabling restores the shortcut and keeps the journal minimized")
journal.scripts.OnClick(journal, "LeftButton")
assert(stats:IsShown(), "The shortcut still opens the journal after reload")
journal.scripts.OnClick(journal, "LeftButton")
assert(not stats:IsShown(), "The shortcut still closes the journal after reload")
''')
        check_startup_modes(scripts, flavor, interface)
        check_lure_reminders(scripts, flavor, interface)
        check_pool_visibility(scripts, flavor, interface)
        print(f"Normal-entry, audio, journal, saved-position, lure reminder, pool visibility and reload checks passed for {flavor} ({interface})")

if __name__ == "__main__":
    main()
