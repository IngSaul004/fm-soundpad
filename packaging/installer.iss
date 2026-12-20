; Instalador de Windows (Inno Setup). Lo compila GitHub Actions:
;   iscc /DAppVersion=0.1.5 packaging\installer.iss
; Resultado: dist\FM-Soundpad-Setup.exe

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; AppId identifica la app para siempre: NO lo cambies o las actualizaciones
; se instalarían como un programa distinto.
AppId={{21D7FAB0-824D-4231-B86F-F28B6281C737}
AppName=FM Soundpad
AppVersion={#AppVersion}
AppPublisher=IngSaul004
AppPublisherURL=https://github.com/IngSaul004/fm-soundpad
; Se instala en la carpeta del USUARIO: no pide administrador, y la app se
; puede actualizar sola sin la ventanita de permisos.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\FM Soundpad
DefaultGroupName=FM Soundpad
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=FM-Soundpad-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\FM Soundpad.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Si la app está abierta, el instalador la cierra (necesario para reemplazar archivos).
CloseApplications=force
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"
Name: "autostart"; Description: "Iniciar con Windows (en segundo plano)"; GroupDescription: "Opciones:"

[Files]
Source: "..\dist\FM Soundpad\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\FM Soundpad"; Filename: "{app}\FM Soundpad.exe"
Name: "{group}\Desinstalar FM Soundpad"; Filename: "{uninstallexe}"
Name: "{userdesktop}\FM Soundpad"; Filename: "{app}\FM Soundpad.exe"; Tasks: desktopicon

[Registry]
; Mismo valor que escribe la casilla "Iniciar con Windows" dentro de la app.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "FMSoundpad"; ValueData: """{app}\FM Soundpad.exe"" --minimized"; Tasks: autostart; Flags: uninsdeletevalue
; Al desinstalar, borra el arranque automático aunque se haya activado desde la app.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "FMSoundpad"; Flags: uninsdeletevalue dontcreatekey

[Run]
; Instalación normal: casilla "Abrir FM Soundpad" al final.
Filename: "{app}\FM Soundpad.exe"; Description: "Abrir FM Soundpad"; Flags: nowait postinstall skipifsilent
; Actualización automática (silenciosa): reabre la app si la app lo pidió con /REOPEN.
Filename: "{app}\FM Soundpad.exe"; Flags: nowait; Check: ShouldReopen

[Code]
function ShouldReopen: Boolean;
begin
  Result := WizardSilent and (Pos('/REOPEN', UpperCase(GetCmdTail)) > 0);
end;
