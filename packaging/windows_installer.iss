[Setup]
AppId=SubAI
AppName=SubAI
AppVersion=3.0.0
AppPublisher=Uttam Chaudhary
AppPublisherURL=https://subai-mac.vercel.app/
DefaultDirName={localappdata}\Programs\SubAI
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=SubAI-v3.0.0-windows-x64-setup
Compression=lzma2/fast
SolidCompression=yes
UninstallDisplayIcon={app}\SubAI.exe
WizardStyle=modern

[Files]
Source: "..\dist\SubAI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SubAI"; Filename: "{app}\SubAI.exe"

[Run]
Filename: "{app}\SubAI.exe"; Description: "Launch SubAI"; Flags: nowait postinstall skipifsilent
