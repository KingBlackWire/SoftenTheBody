Scriptname SoftenTheBody_MCM extends MCM_ConfigBase

; ============================================================================
; Soften the Body — MCM Helper Controller Script
; Attach this script to Quest FormID 0x000800 (Start Game Enabled) in
; SoftenTheBody.esp (ESL-flagged).
; ============================================================================

Bool _dirty = false
Bool _updatingPreset = false

Int Function GetVersion()
    return 1
EndFunction

Event OnConfigInit()
    ; MCM Helper sets ModName automatically from config.json displayName
EndEvent

Event OnConfigOpen()
    _dirty = false
EndEvent

Event OnSettingChange(String a_ID)
    if _updatingPreset
        return
    endif

    _dirty = true

    ; When the player selects Gentle / Plush / Ultra in the dropdown,
    ; snap the global sliders to that preset's values automatically.
    if a_ID == "iPreset:Main"
        Int preset = GetModSettingInt("iPreset:Main")
        if preset == 0
            ; Gentle Soft
            _SetSliders(3.5, 4.0, 6.5, 4.0)
        elseif preset == 1
            ; Plush Soft (Recommended)
            _SetSliders(6.0, 5.5, 5.0, 5.5)
        elseif preset == 2
            ; Ultra Soft
            _SetSliders(8.5, 7.5, 3.5, 7.0)
        endif
        RefreshMenu()
    elseif a_ID == "fSoftness:Main" || a_ID == "fBounce:Main" || a_ID == "fDamping:Main" || a_ID == "fGravity:Main"
        ; Editing any slider switches dropdown to Custom (3)
        _updatingPreset = true
        SetModSettingInt("iPreset:Main", 3)
        _updatingPreset = false
        RefreshMenu()
    endif
EndEvent

Event OnConfigClose()
    if _dirty
        _ApplySettingsInternal(true)
        _dirty = false
    endif
EndEvent

; Called by the "Apply Physics Now" button in MCM
Function ApplyNow()
    _ApplySettingsInternal(true)
    _dirty = false
EndFunction

; Called by the "Reset to Plush Soft Defaults" button in MCM
Function ResetDefaults()
    _updatingPreset = true
    SetModSettingInt("iPreset:Main", 1)
    SetModSettingFloat("fSoftness:Main", 6.0)
    SetModSettingFloat("fBounce:Main", 5.5)
    SetModSettingFloat("fDamping:Main", 5.0)
    SetModSettingFloat("fGravity:Main", 5.5)
    SetModSettingBool("bReloadCBPC:Main", true)
    SetModSettingBool("bReloadFSMP:Main", true)
    SetModSettingFloat("fBreastScale:Regions", 1.0)
    SetModSettingFloat("fButtScale:Regions", 1.0)
    SetModSettingFloat("fBellyScale:Regions", 1.0)
    SetModSettingFloat("fLegScale:Regions", 1.0)
    SetModSettingBool("bOStimCollisions:OStim", true)
    SetModSettingFloat("fBellyBulgeSpeed:OStim", 0.65)
    _updatingPreset = false
    RefreshMenu()
    _ApplySettingsInternal(true)
    _dirty = false
EndFunction

Function _SetSliders(Float a_soft, Float a_bounce, Float a_damp, Float a_grav)
    _updatingPreset = true
    SetModSettingFloat("fSoftness:Main", a_soft)
    SetModSettingFloat("fBounce:Main", a_bounce)
    SetModSettingFloat("fDamping:Main", a_damp)
    SetModSettingFloat("fGravity:Main", a_grav)
    _updatingPreset = false
EndFunction

Function _ApplySettingsInternal(Bool a_notify)
    Int preset = GetModSettingInt("iPreset:Main")
    Float softness = GetModSettingFloat("fSoftness:Main")
    Float bounce = GetModSettingFloat("fBounce:Main")
    Float damping = GetModSettingFloat("fDamping:Main")
    Float gravity = GetModSettingFloat("fGravity:Main")
    Float breastScale = GetModSettingFloat("fBreastScale:Regions")
    Float buttScale = GetModSettingFloat("fButtScale:Regions")
    Float bellyScale = GetModSettingFloat("fBellyScale:Regions")
    Float legScale = GetModSettingFloat("fLegScale:Regions")
    Bool ostimCols = GetModSettingBool("bOStimCollisions:OStim")
    Float bulgeSpeed = GetModSettingFloat("fBellyBulgeSpeed:OStim")
    Bool reloadCBPC = GetModSettingBool("bReloadCBPC:Main")
    Bool reloadFSMP = GetModSettingBool("bReloadFSMP:Main")

    Bool ok = SoftenTheBodyNative.ApplyPhysics( \
        preset, softness, bounce, damping, gravity, \
        breastScale, buttScale, bellyScale, legScale, \
        ostimCols, bulgeSpeed, reloadCBPC, reloadFSMP)

    if a_notify
        if ok
            String status = SoftenTheBodyNative.GetLastStatus()
            if status != ""
                Debug.Notification("Soften the Body: " + status)
            else
                Debug.Notification("Soften the Body: Physics updated & reloaded!")
            endif
        else
            Debug.Notification("Soften the Body: DLL missing or write error (check SoftenTheBody.log).")
        endif
    endif
EndFunction
