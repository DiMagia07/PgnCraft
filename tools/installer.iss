; Instalador do PgnCraft (Inno Setup 6).
;
; Não é obrigatório: a release principal é o .zip. Este script existe para quem
; prefere um instalador com atalhos e desinstalação.
;
; Gerar:
;   1. python tools\build_exe.py           (cria dist\PgnCraft)
;   2. iscc /DMyAppVersion=1.2.0 tools\installer.iss
;      (ou "python tools\build_exe.py --installer", que preenche a versão)
;
; O resultado vai para dist\PgnCraft-Setup-<versão>.exe. Instala por usuário
; ({localappdata}\Programs\PgnCraft), sem pedir senha de administrador.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

#define MyAppName "PgnCraft"
#define MyAppExeName "PgnCraft.exe"
#define MyAppPublisher "PgnCraft"
#define MyAppURL "https://github.com/DiMagia07/PgnCraft"

[Setup]
AppId={{6F0C8E3A-9B4B-4E5A-9D0E-7C1A2B3D4E5F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=PgnCraft-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; Flags: unchecked

[Files]
Source: "..\dist\PgnCraft\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir o PgnCraft"; Flags: nowait postinstall skipifsilent
