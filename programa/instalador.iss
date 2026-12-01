; Instalador do programa (Inno Setup 6). Instala só para o usuário atual, sem pedir administrador,
; em %LOCALAPPDATA%\Programs\MissionRewind. A atualização automática do programa troca o .exe
; nessa mesma pasta. Saves, backups e configurações NÃO ficam aqui (e o desinstalador não mexe neles).
;
; Gerado pelo gerar_exe.ps1 (no PC) e pelo GitHub Actions (release.yml):
;   ISCC.exe /DVersao=1.0.0 /DTag=v1.0.0 /DOrigem=dist /O<pasta de saída> instalador.iss

#define Nome "MissionRewind"
#define Titulo "Mission Rewind"
#ifndef Versao
  #define Versao "0.0.0"
#endif
#ifndef Tag
  #define Tag "dev"
#endif
#ifndef Origem
  #define Origem "dist"
#endif

[Setup]
; Não mudar o AppId: é ele que liga as versões instaladas (a atualização automática também usa).
AppId={{8C3E5B2A-4F1D-4B7E-9A61-5D2C7E0F3B19}
AppName={#Titulo}
AppVersion={#Versao}
AppVerName={#Titulo} {#Tag}
AppPublisher=Sheeerpha
AppPublisherURL=https://github.com/Sheeerpha/MissionRewind
AppSupportURL=https://github.com/Sheeerpha/MissionRewind/issues
DefaultDirName={localappdata}\Programs\{#Nome}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputBaseFilename={#Nome}_Instalador_{#Tag}
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\{#Nome}.exe
UninstallDisplayName={#Titulo}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Se o programa estiver aberto, pede para fechar antes de instalar
AppMutex=Local\ResetMissionsCOTW_uma_janela_so
CloseApplications=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "atalho_area_de_trabalho"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Origem}\{#Nome}.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#Titulo}"; Filename: "{app}\{#Nome}.exe"
Name: "{autodesktop}\{#Titulo}"; Filename: "{app}\{#Nome}.exe"; Tasks: atalho_area_de_trabalho

[Run]
Filename: "{app}\{#Nome}.exe"; Description: "{cm:LaunchProgram,{#Titulo}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; sobras da atualização automática
Type: files; Name: "{app}\{#Nome}.exe.antigo"
Type: files; Name: "{app}\{#Nome}.exe.novo"

[CustomMessages]
pt.JaInstaladoTitulo=O Mission Rewind já está instalado
pt.JaInstaladoSub=Encontrei a versão %1 neste computador. O que você quer fazer?
pt.OpcaoAtualizar=Atualizar para a versão %1 (recomendado)
pt.OpcaoReparar=Reparar (instalar de novo a versão %1)
pt.OpcaoMaisAntiga=Instalar a versão %1 no lugar da atual (é mais antiga)
pt.OpcaoDesinstalar=Desinstalar o Mission Rewind
pt.NotaDados=Em nenhum caso seus saves, backups e configurações são apagados.
pt.FalhaDesinstalar=Não consegui abrir o desinstalador. Use Configurações do Windows > Aplicativos.
en.JaInstaladoTitulo=Mission Rewind is already installed
en.JaInstaladoSub=I found version %1 on this computer. What do you want to do?
en.OpcaoAtualizar=Update to version %1 (recommended)
en.OpcaoReparar=Repair (install version %1 again)
en.OpcaoMaisAntiga=Install version %1 over the current one (it is older)
en.OpcaoDesinstalar=Uninstall Mission Rewind
en.NotaDados=Your saves, backups and settings are never deleted.
en.FalhaDesinstalar=I could not open the uninstaller. Use Windows Settings > Apps.
es.JaInstaladoTitulo=Mission Rewind ya está instalado
es.JaInstaladoSub=Encontré la versión %1 en este equipo. ¿Qué quieres hacer?
es.OpcaoAtualizar=Actualizar a la versión %1 (recomendado)
es.OpcaoReparar=Reparar (instalar otra vez la versión %1)
es.OpcaoMaisAntiga=Instalar la versión %1 en lugar de la actual (es más antigua)
es.OpcaoDesinstalar=Desinstalar Mission Rewind
es.NotaDados=En ningún caso se borran tus partidas, copias de seguridad ni configuración.
es.FalhaDesinstalar=No pude abrir el desinstalador. Usa Configuración de Windows > Aplicaciones.

[Code]
// Já instalado? Pergunta: atualizar / reparar (ou instalar a mais antiga) / desinstalar.
const
  ChaveDesinstalar = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8C3E5B2A-4F1D-4B7E-9A61-5D2C7E0F3B19}_is1';

var
  PaginaJa: TInputOptionWizardPage;
  VersaoInstalada, Desinstalador: String;
  Saindo: Boolean;

function ParteVersao(var S: String): Integer;
var
  P: Integer;
begin
  P := Pos('.', S);
  if P = 0 then
  begin
    Result := StrToIntDef(S, 0);
    S := '';
  end
  else
  begin
    Result := StrToIntDef(Copy(S, 1, P - 1), 0);
    Delete(S, 1, P);
  end;
end;

function CompararVersoes(A, B: String): Integer;
var
  I, X, Y: Integer;
begin
  Result := 0;
  for I := 1 to 4 do
  begin
    X := ParteVersao(A);
    Y := ParteVersao(B);
    if X <> Y then
    begin
      if X > Y then Result := 1 else Result := -1;
      exit;
    end;
  end;
end;

procedure InitializeWizard;
var
  Cmp: Integer;
begin
  PaginaJa := nil;
  Saindo := False;
  if not RegQueryStringValue(HKCU, ChaveDesinstalar, 'DisplayVersion', VersaoInstalada) then
    exit;
  if not RegQueryStringValue(HKCU, ChaveDesinstalar, 'UninstallString', Desinstalador) then
    Desinstalador := '';
  PaginaJa := CreateInputOptionPage(wpWelcome, CustomMessage('JaInstaladoTitulo'),
    FmtMessage(CustomMessage('JaInstaladoSub'), [VersaoInstalada]), CustomMessage('NotaDados'), True, False);
  Cmp := CompararVersoes('{#Versao}', VersaoInstalada);
  if Cmp > 0 then
    PaginaJa.Add(FmtMessage(CustomMessage('OpcaoAtualizar'), ['{#Versao}']))
  else if Cmp = 0 then
    PaginaJa.Add(FmtMessage(CustomMessage('OpcaoReparar'), ['{#Versao}']))
  else
    PaginaJa.Add(FmtMessage(CustomMessage('OpcaoMaisAntiga'), ['{#Versao}']));
  if Desinstalador <> '' then
    PaginaJa.Add(CustomMessage('OpcaoDesinstalar'));
  PaginaJa.SelectedValueIndex := 0;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Codigo: Integer;
begin
  Result := True;
  if (PaginaJa <> nil) and (CurPageID = PaginaJa.ID) and (PaginaJa.SelectedValueIndex = 1) then
  begin
    Result := False;
    if Exec(RemoveQuotes(Desinstalador), '', '', SW_SHOW, ewNoWait, Codigo) then
    begin
      Saindo := True;
      WizardForm.Close;
    end
    else
      MsgBox(CustomMessage('FalhaDesinstalar'), mbError, MB_OK);
  end;
end;

procedure CancelButtonClick(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  if Saindo then
    Confirm := False;
end;
