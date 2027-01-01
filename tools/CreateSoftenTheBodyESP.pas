{
  Soften the Body — One-Click SSEEdit (xEdit) ESP Generator
  =========================================================
  Creates an ESL-flagged plugin: SoftenTheBody.esp
  with Quest FormID 0x000800 (SoftenTheBody_MCMQuest, Start Game Enabled)
  and attaches the MCM Helper script: SoftenTheBody_MCM

  HOW TO USE IN SSEEdit (xEdit):
    1. Copy this file into your SSEEdit\Edit Scripts\ folder.
    2. Open SSEEdit (check only Skyrim.esm and click OK).
    3. Right-click Skyrim.esm -> Apply Script... -> choose CreateSoftenTheBodyESP.
    4. Close SSEEdit and check SoftenTheBody.esp when prompted to save!
}
unit CreateSoftenTheBodyESP;

function Finalize: integer;
var
  plugin, hdr, qustGroup, quest, vmad, scripts, scriptEntry: IInterface;
begin
  Result := 0;

  // Create a new plugin file with Skyrim.esm as master and ESL flag enabled
  plugin := AddNewFileName('SoftenTheBody.esp', True);
  if not Assigned(plugin) then begin
    AddMessage('ERROR: Could not create SoftenTheBody.esp (it may already exist).');
    Exit;
  end;

  AddMasterIfMissing(plugin, 'Skyrim.esm');

  // Set ESL flag (0x00000200) on TES4 header so it uses 0 ESP slots
  hdr := ElementBySignature(plugin, 'TES4');
  if Assigned(hdr) then
    SetElementNativeValues(hdr, 'Record Header\Record Flags\ESL', 1);

  // Add QUST group and MCM quest at FormID 0x000800
  qustGroup := Add(plugin, 'QUST', True);
  quest := Add(qustGroup, 'QUST', True);
  SetLoadOrderFormID(quest, (GetLoadOrder(plugin) shl 24) + $000800);
  SetEditorID(quest, 'SoftenTheBody_MCMQuest');
  SetElementEditValues(quest, 'FULL', 'Soften the Body MCM');

  // Quest Flags: Start Game Enabled (bit 0) + Run Once = false
  SetElementNativeValues(quest, 'DNAM\Flags\Start Game Enabled', 1);
  SetElementNativeValues(quest, 'DNAM\Priority', 50);

  // Attach SoftenTheBody_MCM script via VMAD
  vmad := Add(quest, 'VMAD', True);
  SetElementNativeValues(vmad, 'Version', 5);
  SetElementNativeValues(vmad, 'Object Format', 2);
  scripts := ElementByPath(vmad, 'Scripts');
  scriptEntry := ElementAssign(scripts, HighInteger, nil, False);
  SetElementEditValues(scriptEntry, 'scriptName', 'SoftenTheBody_MCM');

  AddMessage('SUCCESS: Created ESL-flagged SoftenTheBody.esp with SoftenTheBody_MCMQuest (0x000800).');
end;

end.
