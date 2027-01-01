Scriptname SoftenTheBodyNative Hidden

; Native SKSE functions registered by Data/SKSE/Plugins/SoftenTheBody.dll
; Writes updated CBPC (.txt) and Faster HDT-SMP (.xml) configs on disk and
; optionally runs 'cbp reload' and 'smp reset' live inside Skyrim.

Bool Function ApplyPhysics( \
    Int a_presetIndex, \
    Float a_softness, \
    Float a_bounce, \
    Float a_damping, \
    Float a_gravity, \
    Float a_breastScale, \
    Float a_buttScale, \
    Float a_bellyScale, \
    Float a_legScale, \
    Bool a_ostimCollisions, \
    Float a_bellyBulgeSpeed, \
    Bool a_reloadCBPC, \
    Bool a_reloadFSMP) global native

String Function GetLastStatus() global native
