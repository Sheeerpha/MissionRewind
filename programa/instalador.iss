; Instalador do programa (Inno Setup 6). Instala só para o usuário atual, sem pedir administrador,
; em %LOCALAPPDATA%\Programs\MissionRewind. O programa vai em arquivos separados
; (abre mais rápido que o portátil, que é um .exe só). O instalador atualiza nessa mesma pasta. Saves, backups e configurações NÃO ficam aqui (e o desinstalador não mexe neles).
;
; Visual: imagens em instalador_img, cores e fontes do programa, claro ou escuro conforme o Windows.
; Precisa do Inno Setup 6.7 ou mais novo.
;
; Gerado pelo gerar_exe.ps1 (no PC) e pelo GitHub Actions (release.yml):
;   ISCC.exe /DVersao=1.0.0 /DTag=v1.0.0 /DOrigem=dist\MissionRewind /O<pasta de saída> instalador.iss

#define Nome "MissionRewind"
#define Titulo "Mission Rewind"
; pasta das peças do programa; o mesmo nome do --contents-directory do PyInstaller
#define Pecas "arquivos_do_app"
#ifndef Versao
  #define Versao "0.0.0"
#endif
#ifndef Tag
  #define Tag "dev"
#endif
#ifndef Origem
  #define Origem "dist\MissionRewind"
#endif

[Setup]
; Não mudar o AppId: é ele que liga as versões instaladas (a atualização automática também usa).
AppId={{8C3E5B2A-4F1D-4B7E-9A61-5D2C7E0F3B19}
AppName={#Titulo}
AppVersion={#Versao}
AppVerName={#Titulo} {#Tag}
AppPublisher=Sheeerpha (Sherpa)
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
WizardStyle=modern dynamic windows11 hidebevels
WizardSizePercent=150,130
WizardKeepAspectRatio=no
WizardBackColor=#f7f6f2
WizardBackColorDynamicDark=#121413
WizardBackImageFile=instalador_img\fundo_claro.png
WizardBackImageFileDynamicDark=instalador_img\fundo_escuro.png
WizardImageFile=
WizardSmallImageFile=
DisableWelcomePage=no
DisableReadyPage=yes
; Se o programa estiver aberto, pede para fechar antes de instalar
AppMutex=Local\ResetMissionsCOTW_uma_janela_so
CloseApplications=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[InstallDelete]
; peças da versão anterior, para não misturar com as novas
Type: filesandordirs; Name: "{app}\{#Pecas}"

[Files]
Source: "{#Origem}\{#Nome}.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Origem}\{#Pecas}\*"; DestDir: "{app}\{#Pecas}"; Flags: ignoreversion recursesubdirs createallsubdirs
; só para desenhar o instalador (não ficam no PC)
Source: "instalador_img\*.png"; Excludes: "fundo_*.png"; Flags: dontcopy
Source: "fontes\Nunito.ttf"; Flags: dontcopy
Source: "fontes\Manrope.ttf"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\{#Titulo}"; Filename: "{app}\{#Nome}.exe"; Check: QuerIniciar
Name: "{autodesktop}\{#Titulo}"; Filename: "{app}\{#Nome}.exe"; Check: QuerAreaDeTrabalho

[Run]
Filename: "{app}\{#Nome}.exe"; Description: "{cm:AbrirAgora}"; Flags: nowait postinstall skipifsilent; Check: InstalacaoNova

[UninstallDelete]
; sobras da atualização automática
Type: files; Name: "{app}\{#Nome}.exe.antigo"
Type: files; Name: "{app}\{#Nome}.exe.novo"
Type: filesandordirs; Name: "{app}\{#Pecas}"

[Messages]
pt.ExitSetupTitle=Já vai?
pt.ExitSetupMessage=Ainda não terminei de me instalar. Se sair agora, eu fico do lado de fora.%n%nSair mesmo assim?
pt.SetupAppRunningError=Eu já estou aberto. Me fecha e clique em OK para continuar, ou em Cancelar para sair.
pt.UninstallAppRunningError=Eu já estou aberto. Me fecha e clique em OK para continuar, ou em Cancelar para sair.
pt.ConfirmUninstall=Quer mesmo me desinstalar (%1)?%n%nSeus saves, backups e configurações ficam onde estão. Nem se a gente terminar brigado eu apago.
pt.UninstalledAll=Fui embora (%1). Seus saves e backups ficaram. Se sentir saudade, sabe onde me achar.
en.ExitSetupTitle=Leaving already?
en.ExitSetupMessage=I have not finished installing myself. If you leave now, I stay outside.%n%nLeave anyway?
en.SetupAppRunningError=I am already open. Close me and click OK to continue, or Cancel to leave.
en.UninstallAppRunningError=I am already open. Close me and click OK to continue, or Cancel to leave.
en.ConfirmUninstall=Do you really want to uninstall me (%1)?%n%nYour saves, backups and settings stay where they are. I would not delete them even if we end on bad terms.
en.UninstalledAll=I am gone (%1). Your saves and backups stayed. If you miss me, you know where to find me.
es.ExitSetupTitle=¿Ya te vas?
es.ExitSetupMessage=Aún no terminé de instalarme. Si sales ahora, me quedo afuera.%n%n¿Salir de todos modos?
es.SetupAppRunningError=Ya estoy abierto. Ciérrame y haz clic en Aceptar para continuar, o en Cancelar para salir.
es.UninstallAppRunningError=Ya estoy abierto. Ciérrame y haz clic en Aceptar para continuar, o en Cancelar para salir.
es.ConfirmUninstall=¿De verdad quieres desinstalarme (%1)?%n%nTus partidas, copias y configuración se quedan donde están. No las borraría ni aunque terminemos mal.
es.UninstalledAll=Ya me fui (%1). Tus partidas y copias se quedaron. Si me extrañas, ya sabes dónde encontrarme.

[CustomMessages]
pt.BemVindo=Posso entrar, caçador?
pt.BemVindo1=Sou o Mission Rewind. Reseto ou volto missões só dos mapas que você escolher no theHunter: Call of the Wild.
pt.BemVindo2=Me instalar leva menos de um minuto. Não peço senha de administrador e não mexo no seu save durante a instalação.
pt.BemVindo3=Antes de continuar: se eu já estiver aberto, me fecha. Me ver em dobro dá tontura.
pt.Versao=versão %1
pt.Instalado=instalado
pt.BtInstalarBora=Bora instalar
pt.BtInstalar=Me instalar
pt.BtContinuar=Continuar
pt.BtCacar=Vamos caçar
pt.BtFechar=Fechar
pt.BtVoltar=Voltar
pt.BtDesisti=Desisti
pt.BtPasta=Escolher pasta
pt.PastaTitulo=Onde eu vou morar?
pt.PastaSub=Uma pastinha só minha já resolve.
pt.PastaRotulo=Minha pasta
pt.AtalhosRotulo=Onde você quer me achar depois?
pt.AtalhoArea=Atalho na Área de Trabalho
pt.AtalhoAreaSub=Fico ali, na sua cara. Recomendo.
pt.AtalhoIniciar=Atalho no menu Iniciar
pt.AtalhoIniciarSub=Para quem gosta de procurar a caça.
pt.AtalhosNota=Dá para marcar os dois. Sem nenhum, só me acham dentro da pasta.
pt.InstalandoTitulo=Estou me instalando
pt.InstalandoSub=Segura a respiração. Como antes do tiro.
pt.InstalandoTexto=Arrumando minhas coisas na pasta nova…
pt.InstalandoNota=Seus saves, backups e configurações ficam fora daqui. Não encosto neles.
pt.Pronto=Pronto, já sou de casa!
pt.ProntoTexto=Agora é só me abrir. Eu explico cada passo, e nada muda no seu save sem você confirmar.
pt.ProntoNota=Se o Windows mostrar uma tela azul, clique em "Mais informações" e "Executar assim mesmo". É que ele ainda não me conhece.
pt.AbrirAgora=Abrir o Mission Rewind agora
pt.AtualizacaoConcluida=Atualização concluída, estou novinho em folha! Me abra pelo atalho de sempre ou pela minha pasta.
pt.ReparoConcluido=Terminei. Me abra pelo atalho de sempre ou pela minha pasta.
pt.JaTitulo=Opa, eu já moro aqui
pt.JaSub=Achei a minha versão %1 neste computador. E agora?
pt.JaAtualizar=Me atualizar para a %1
pt.JaAtualizarSub=Recomendado. Troco só o programa e guardo suas escolhas.
pt.JaReparar=Me reparar
pt.JaRepararSub=Instalo a %1 de novo, por cima. Bom para quando eu tropeço.
pt.JaAntiga=Voltar para a %1
pt.JaAntigaSub=É mais antiga que a atual: vou ficar mais jovem e mais bobo.
pt.JaDesinstalar=Me desinstalar
pt.JaDesinstalarSub=Eu entendo… Sem ressentimentos. Quase.
pt.NotaDados=Seus saves, backups e configurações nunca são apagados. Nem se a gente terminar brigado.
pt.FalhaDesinstalar=Não consegui abrir o desinstalador. Juro que não é apego. Use Configurações do Windows > Aplicativos.
en.BemVindo=May I come in, hunter?
en.BemVindo1=I am Mission Rewind. I reset or rewind missions only on the maps you choose in theHunter: Call of the Wild.
en.BemVindo2=Installing me takes less than a minute. I do not ask for an administrator password and I do not touch your save during setup.
en.BemVindo3=Before you continue: if I am already open, close me. Seeing double makes people dizzy.
en.Versao=version %1
en.Instalado=installed
en.BtInstalarBora=Let's install
en.BtInstalar=Install me
en.BtContinuar=Continue
en.BtCacar=Let's hunt
en.BtFechar=Close
en.BtVoltar=Back
en.BtDesisti=Never mind
en.BtPasta=Choose folder
en.PastaTitulo=Where will I live?
en.PastaSub=A little folder of my own will do.
en.PastaRotulo=My folder
en.AtalhosRotulo=Where do you want to find me later?
en.AtalhoArea=Desktop shortcut
en.AtalhoAreaSub=Right there, in your face. I recommend it.
en.AtalhoIniciar=Start menu shortcut
en.AtalhoIniciarSub=For those who like tracking their prey.
en.AtalhosNota=You can tick both. With neither, you will only find me inside the folder.
en.InstalandoTitulo=I am installing myself
en.InstalandoSub=Hold your breath. Like before the shot.
en.InstalandoTexto=Unpacking my things in the new folder…
en.InstalandoNota=Your saves, backups and settings live elsewhere. I do not touch them.
en.Pronto=Done, I feel at home!
en.ProntoTexto=Now just open me. I explain every step, and nothing changes in your save unless you confirm it.
en.ProntoNota=If Windows shows a blue screen, click "More info" and "Run anyway". It just does not know me yet.
en.AbrirAgora=Open Mission Rewind now
en.AtualizacaoConcluida=Update complete, I am good as new! Open me from the usual shortcut or from my folder.
en.ReparoConcluido=All done. Open me from the usual shortcut or from my folder.
en.JaTitulo=Hey, I already live here
en.JaSub=I found my version %1 on this computer. What now?
en.JaAtualizar=Update me to %1
en.JaAtualizarSub=Recommended. I only replace the program and keep your choices.
en.JaReparar=Repair me
en.JaRepararSub=I install %1 again, on top. Good for when I stumble.
en.JaAntiga=Go back to %1
en.JaAntigaSub=It is older than the current one: I will be younger and sillier.
en.JaDesinstalar=Uninstall me
en.JaDesinstalarSub=I understand… No hard feelings. Almost.
en.NotaDados=Your saves, backups and settings are never deleted. Not even if we end on bad terms.
en.FalhaDesinstalar=I could not open the uninstaller. I swear I am not being clingy. Use Windows Settings > Apps.
es.BemVindo=¿Puedo entrar, cazador?
es.BemVindo1=Soy Mission Rewind. Reinicio o retrocedo misiones solo en los mapas que elijas en theHunter: Call of the Wild.
es.BemVindo2=Instalarme lleva menos de un minuto. No pido contraseña de administrador y no toco tu partida durante la instalación.
es.BemVindo3=Antes de continuar: si ya estoy abierto, ciérrame. Verme doble marea.
es.Versao=versión %1
es.Instalado=instalado
es.BtInstalarBora=Vamos a instalar
es.BtInstalar=Instalarme
es.BtContinuar=Continuar
es.BtCacar=Vamos a cazar
es.BtFechar=Cerrar
es.BtVoltar=Atrás
es.BtDesisti=Mejor no
es.BtPasta=Elegir carpeta
es.PastaTitulo=¿Dónde voy a vivir?
es.PastaSub=Con una carpetita solo mía me basta.
es.PastaRotulo=Mi carpeta
es.AtalhosRotulo=¿Dónde quieres encontrarme después?
es.AtalhoArea=Acceso directo en el escritorio
es.AtalhoAreaSub=Ahí mismo, a la vista. Lo recomiendo.
es.AtalhoIniciar=Acceso directo en el menú Inicio
es.AtalhoIniciarSub=Para quien disfruta rastrear la presa.
es.AtalhosNota=Puedes marcar los dos. Sin ninguno, solo me encontrarás dentro de la carpeta.
es.InstalandoTitulo=Me estoy instalando
es.InstalandoSub=Aguanta la respiración. Como antes del disparo.
es.InstalandoTexto=Ordenando mis cosas en la carpeta nueva…
es.InstalandoNota=Tus partidas, copias y configuración están en otro lugar. No las toco.
es.Pronto=¡Listo, ya soy de la casa!
es.ProntoTexto=Ahora solo ábreme. Te explico cada paso, y nada cambia en tu partida sin que lo confirmes.
es.ProntoNota=Si Windows muestra una pantalla azul, haz clic en "Más información" y "Ejecutar de todas formas". Es que aún no me conoce.
es.AbrirAgora=Abrir Mission Rewind ahora
es.AtualizacaoConcluida=Actualización completada, ¡estoy como nuevo! Ábreme desde el acceso directo de siempre o desde mi carpeta.
es.ReparoConcluido=Terminé. Ábreme desde el acceso directo de siempre o desde mi carpeta.
es.JaTitulo=Ey, yo ya vivo aquí
es.JaSub=Encontré mi versión %1 en este equipo. ¿Y ahora?
es.JaAtualizar=Actualizarme a la %1
es.JaAtualizarSub=Recomendado. Solo cambio el programa y guardo tus elecciones.
es.JaReparar=Repararme
es.JaRepararSub=Instalo la %1 otra vez, encima. Bueno para cuando tropiezo.
es.JaAntiga=Volver a la %1
es.JaAntigaSub=Es más antigua que la actual: seré más joven y más tonto.
es.JaDesinstalar=Desinstalarme
es.JaDesinstalarSub=Lo entiendo… Sin rencores. Casi.
es.NotaDados=En ningún caso se borran tus partidas, copias ni configuración. Ni aunque terminemos mal.
es.FalhaDesinstalar=No pude abrir el desinstalador. Juro que no es apego. Usa Configuración de Windows > Aplicaciones.

[Code]
// Janela no visual do programa. Os botões nativos continuam embaixo dos desenhados: é deles que vêm o
// Enter, o Esc e a ordem das telas. Já instalado? Pergunta: atualizar / reparar / desinstalar.
const
  ChaveDesinstalar = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8C3E5B2A-4F1D-4B7E-9A61-5D2C7E0F3B19}_is1';
  FR_PRIVATE = $10;

var
  PaginaJa: TWizardPage;
  VersaoInstalada, Desinstalador, Fonte, Tema: String;
  Saindo: Boolean;
  Opcao, CorTexto, CorFraco, CorNoVerde, CorFundo: Integer;
  FaixaTitulo, FaixaSub, TxAvancar: TLabel;
  BtAvancar, BtVoltar: TBitmapButton;
  Cartoes: array[0..1] of TBitmapButton;
  Cheio: TBitmapImage;
  LarguraTrilho: Integer;
  BtDesisti: TBitmapButton;
  Caixas: array[0..2] of TBitmapButton;    // 0 Área de Trabalho, 1 Iniciar, 2 abrir agora
  Marcada: array[0..2] of Boolean;

function AddFontResourceEx(Nome: String; Tipo, Nada: Integer): Integer;
  external 'AddFontResourceExW@gdi32.dll stdcall delayload';

function RemoveFontResourceEx(Nome: String; Tipo, Nada: Integer): Integer;
  external 'RemoveFontResourceExW@gdi32.dll stdcall delayload';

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

// ---------------------------------------------------------------- peças
function Imagem(Nome: String): String;
begin
  Result := ExpandConstant('{tmp}\') + Nome + '.png';
  if not FileExists(Result) then
    ExtractTemporaryFile(Nome + '.png');
end;

function DoTema(Nome: String): String;
begin
  Result := Imagem(Nome + '_' + Tema);
end;

function DaEscala(Nome: String): String;
begin
  if ScaleX(100) > 115 then Result := Imagem(Nome + '_2') else Result := Imagem(Nome + '_1');
end;

procedure CarregarFonte;
var
  Arquivo: String;
begin
  if IsDarkInstallMode then Fonte := 'Manrope' else Fonte := 'Nunito';
  try
    ExtractTemporaryFile(Fonte + '.ttf');
    Arquivo := ExpandConstant('{tmp}\') + Fonte + '.ttf';
    if AddFontResourceEx(Arquivo, FR_PRIVATE, 0) = 0 then
      Fonte := WizardForm.Font.Name;
  except
    Fonte := WizardForm.Font.Name;
  end;
end;

function Figura(Pai: TWinControl; Arquivo: String; X, Y, W, H: Integer): TBitmapImage;
begin
  Result := TBitmapImage.Create(WizardForm);
  Result.Parent := Pai;
  Result.BackColor := clNone;
  Result.PngImage.LoadFromFile(Arquivo);
  Result.Stretch := True;
  Result.SetBounds(X, Y, W, H);
end;

function Texto(Pai: TWinControl; S: String; X, Y, W, H, Tam, Cor: Integer; Negrito: Boolean): TLabel;
begin
  Result := TLabel.Create(WizardForm);
  Result.Parent := Pai;
  Result.AutoSize := False;
  Result.WordWrap := True;
  Result.StyleElements := Result.StyleElements - [seFont];
  Result.Font.Name := Fonte;
  Result.Font.Size := Tam;
  Result.Font.Color := Cor;
  if Negrito then
    Result.Font.Style := [fsBold];
  Result.Caption := S;
  Result.SetBounds(X, Y, W, H);
end;

procedure Vestir(R: TNewStaticText; S: String; X, Y, W, H, Tam: Integer; Negrito: Boolean);
begin
  R.AutoSize := False;
  R.WordWrap := True;
  R.StyleElements := R.StyleElements - [seFont];
  R.Font.Name := Fonte;
  R.Font.Size := Tam;
  R.Font.Color := CorTexto;
  if Negrito then R.Font.Style := [fsBold] else R.Font.Style := [];
  R.Caption := S;
  R.SetBounds(X, Y, W, H);
end;

function Botao(Pai: TWinControl; Arquivo: String; X, Y, W, H: Integer; Clique: TNotifyEvent): TBitmapButton;
begin
  Result := TBitmapButton.Create(WizardForm);
  Result.Parent := Pai;
  Result.BackColor := CorFundo;
  Result.PngImage.LoadFromFile(Arquivo);
  Result.Center := False;
  Result.Stretch := True;
  Result.SetBounds(X, Y, W, H);
  Result.Cursor := crHand;
  Result.OnClick := Clique;
end;

function TextoDoBotao(B: TBitmapButton; S: String; Cor: Integer; Clique: TNotifyEvent): TLabel;
begin
  Result := Texto(B, S, ScaleX(4), (B.Height - ScaleY(19)) div 2, B.Width - ScaleX(8), ScaleY(19), 10, Cor, True);
  Result.WordWrap := False;
  Result.Alignment := taCenter;
  Result.Cursor := crHand;
  Result.OnClick := Clique;
  B.Caption := S;
end;

// ---------------------------------------------------------------- cliques
procedure ClicarAvancar(Sender: TObject);
begin
  if WizardForm.NextButton.Enabled then
    WizardForm.NextButton.OnClick(WizardForm.NextButton);
end;

procedure ClicarVoltar(Sender: TObject);
begin
  if WizardForm.BackButton.Enabled then
    WizardForm.BackButton.OnClick(WizardForm.BackButton);
end;

procedure Escolher(N: Integer);
var
  I: Integer;
begin
  Opcao := N;
  for I := 0 to 1 do
    if Cartoes[I] <> nil then
    begin
      if I = N then
        Cartoes[I].PngImage.LoadFromFile(DoTema('cartao_sel'))
      else
        Cartoes[I].PngImage.LoadFromFile(DoTema('cartao'));
      Cartoes[I].Invalidate;
    end;
end;

procedure EscolherPrimeira(Sender: TObject);
begin
  Escolher(0);
end;

procedure EscolherSegunda(Sender: TObject);
begin
  Escolher(1);
end;

procedure ClicarDesisti(Sender: TObject);
begin
  if WizardForm.CancelButton.Enabled then
    WizardForm.CancelButton.OnClick(WizardForm.CancelButton);
end;

procedure ClicarPasta(Sender: TObject);
begin
  WizardForm.DirBrowseButton.OnClick(WizardForm.DirBrowseButton);
end;

// caixinhas de marcar com as cores do programa
procedure Marcar(N: Integer; Valor: Boolean);
begin
  Marcada[N] := Valor;
  if Valor then
    Caixas[N].PngImage.LoadFromFile(DoTema('marcada'))
  else
    Caixas[N].PngImage.LoadFromFile(DoTema('caixa'));
  Caixas[N].Invalidate;
  if (N = 2) and (WizardForm.RunList.Items.Count > 0) then
    WizardForm.RunList.Checked[0] := Valor;
end;

procedure ClicarCaixa0(Sender: TObject);
begin
  Marcar(0, not Marcada[0]);
end;

procedure ClicarCaixa1(Sender: TObject);
begin
  Marcar(1, not Marcada[1]);
end;

procedure ClicarCaixa2(Sender: TObject);
begin
  Marcar(2, not Marcada[2]);
end;

procedure Caixa(N: Integer; Pai: TWinControl; S: String; X, Y, W: Integer; Clique: TNotifyEvent);
var
  R: TLabel;
begin
  Caixas[N] := Botao(Pai, DoTema('caixa'), X, Y, ScaleX(24), ScaleY(24), Clique);
  Caixas[N].Caption := S;
  R := Texto(Pai, S, X + ScaleX(32), Y + ScaleY(2), W - ScaleX(32), ScaleY(22), 11, CorTexto, False);
  R.Cursor := crHand;
  R.OnClick := Clique;
end;

procedure Cartao(N: Integer; Titulo, Sub: String; Clique: TNotifyEvent);
var
  R: TLabel;
  B: TBitmapButton;
begin
  B := Botao(PaginaJa.Surface, DoTema('cartao'), 0, ScaleY(6) + N * ScaleY(86), PaginaJa.SurfaceWidth, ScaleY(76), Clique);
  B.Caption := Titulo + '. ' + Sub;
  R := Texto(B, Titulo, ScaleX(20), ScaleY(15), B.Width - ScaleX(40), ScaleY(24), 12, CorTexto, True);
  R.Cursor := crHand;
  R.OnClick := Clique;
  R := Texto(B, Sub, ScaleX(20), ScaleY(41), B.Width - ScaleX(40), ScaleY(22), 10, CorFraco, False);
  R.Cursor := crHand;
  R.OnClick := Clique;
  Cartoes[N] := B;
end;

// ---------------------------------------------------------------- montagem
procedure MontarJaInstalado;
var
  Cmp: Integer;
begin
  PaginaJa := CreateCustomPage(wpWelcome, CustomMessage('JaTitulo'),
    FmtMessage(CustomMessage('JaSub'), [VersaoInstalada]));
  Cmp := CompararVersoes('{#Versao}', VersaoInstalada);
  if Cmp > 0 then
    Cartao(0, FmtMessage(CustomMessage('JaAtualizar'), ['{#Versao}']), CustomMessage('JaAtualizarSub'), @EscolherPrimeira)
  else if Cmp = 0 then
    Cartao(0, CustomMessage('JaReparar'), FmtMessage(CustomMessage('JaRepararSub'), ['{#Versao}']), @EscolherPrimeira)
  else
    Cartao(0, FmtMessage(CustomMessage('JaAntiga'), ['{#Versao}']), CustomMessage('JaAntigaSub'), @EscolherPrimeira);
  if Desinstalador <> '' then
    Cartao(1, CustomMessage('JaDesinstalar'), CustomMessage('JaDesinstalarSub'), @EscolherSegunda);
  Texto(PaginaJa.Surface, CustomMessage('NotaDados'), 0, ScaleY(184), PaginaJa.SurfaceWidth, ScaleY(40), 10, CorFraco, False);
  Escolher(0);
end;

procedure MontarPastaEAtalhos;
var
  P: TNewNotebookPage;
  W: Integer;
begin
  P := WizardForm.SelectDirPage;
  W := WizardForm.InnerNotebook.Width;
  WizardForm.SelectDirBitmapImage.Visible := False;
  WizardForm.SelectDirLabel.Visible := False;
  WizardForm.SelectDirBrowseLabel.Visible := False;
  WizardForm.DiskSpaceLabel.Visible := False;
  Texto(P, CustomMessage('PastaRotulo'), 0, 0, W, ScaleY(22), 11, CorTexto, True);
  WizardForm.DirEdit.Font.Name := Fonte;
  WizardForm.DirEdit.Font.Size := 10;
  WizardForm.DirEdit.SetBounds(0, ScaleY(30), W - ScaleX(164), WizardForm.DirEdit.Height);
  WizardForm.DirBrowseButton.Visible := False;
  TextoDoBotao(Botao(P, DoTema('bt_neutro'), W - ScaleX(154), ScaleY(23), ScaleX(154), ScaleY(38), @ClicarPasta),
    CustomMessage('BtPasta'), CorTexto, @ClicarPasta);
  Texto(P, CustomMessage('AtalhosRotulo'), 0, ScaleY(76), W, ScaleY(22), 11, CorTexto, True);
  Caixa(0, P, CustomMessage('AtalhoArea'), 0, ScaleY(104), W, @ClicarCaixa0);
  Texto(P, CustomMessage('AtalhoAreaSub'), ScaleX(32), ScaleY(128), W - ScaleX(32), ScaleY(20), 10, CorFraco, False);
  Caixa(1, P, CustomMessage('AtalhoIniciar'), 0, ScaleY(156), W, @ClicarCaixa1);
  Texto(P, CustomMessage('AtalhoIniciarSub'), ScaleX(32), ScaleY(180), W - ScaleX(32), ScaleY(20), 10, CorFraco, False);
  Texto(P, CustomMessage('AtalhosNota'), 0, ScaleY(210), W, ScaleY(36), 10, CorFraco, False);
  // quem já tem o programa fica com os atalhos que tem; quem instala agora escolhe
  if VersaoInstalada = '' then
  begin
    Marcar(0, True);
    Marcar(1, False);
  end
  else
  begin
    Marcar(0, FileExists(ExpandConstant('{autodesktop}\{#Titulo}.lnk')));
    Marcar(1, FileExists(ExpandConstant('{autoprograms}\{#Titulo}.lnk')));
  end;
end;

procedure MontarInstalando;
var
  P: TNewNotebookPage;
begin
  P := WizardForm.InstallingPage;
  LarguraTrilho := WizardForm.InnerNotebook.Width;
  WizardForm.StatusLabel.Visible := False;
  WizardForm.FilenameLabel.Visible := False;
  WizardForm.ProgressGauge.Visible := False;
  Texto(P, CustomMessage('InstalandoTexto'), 0, ScaleY(36), LarguraTrilho, ScaleY(22), 11, CorTexto, False);
  Figura(P, DoTema('trilho'), 0, ScaleY(68), LarguraTrilho, ScaleY(14));
  Cheio := Figura(P, DoTema('cheio'), 0, ScaleY(68), ScaleX(14), ScaleY(14));
  Texto(P, CustomMessage('InstalandoNota'), 0, ScaleY(100), LarguraTrilho, ScaleY(40), 10, CorFraco, False);
end;

procedure MontarBoasVindasEPronto;
var
  X, W, H: Integer;
  R: TLabel;
begin
  X := ScaleX(258);
  W := WizardForm.ClientWidth - X - ScaleX(38);
  H := WizardForm.ClientHeight - ScaleY(36);
  WizardForm.WizardBitmapImage.Visible := False;
  WizardForm.WizardBitmapImage2.Visible := False;
  Figura(WizardForm.WelcomePage, DaEscala('placa'), ScaleX(18), ScaleY(18), ScaleX(212), H);
  Figura(WizardForm.FinishedPage, DaEscala('placa'), ScaleX(18), ScaleY(18), ScaleX(212), H);
  R := Texto(WizardForm.WelcomePage, FmtMessage(CustomMessage('Versao'), ['{#Versao}']), ScaleX(24), H - ScaleY(70),
    ScaleX(200), ScaleY(22), 10, $A4D3E9, False);
  R.Alignment := taCenter;
  R := Texto(WizardForm.FinishedPage, CustomMessage('Instalado'), ScaleX(24), H - ScaleY(70),
    ScaleX(200), ScaleY(22), 10, $A4D3E9, False);
  R.Alignment := taCenter;
  Vestir(WizardForm.WelcomeLabel1, CustomMessage('BemVindo'), X, ScaleY(50), W, ScaleY(40), 18, True);
  Vestir(WizardForm.WelcomeLabel2, CustomMessage('BemVindo1') + #13#10#13#10 + CustomMessage('BemVindo2'),
    X, ScaleY(104), W, ScaleY(170), 11, False);
  Texto(WizardForm.WelcomePage, CustomMessage('BemVindo3'), X, ScaleY(284), W, ScaleY(48), 10, CorFraco, False);
end;

procedure InitializeWizard;
var
  W, H, Y: Integer;
begin
  PaginaJa := nil;
  Saindo := False;
  Opcao := 0;
  if not RegQueryStringValue(HKCU, ChaveDesinstalar, 'DisplayVersion', VersaoInstalada) then
    VersaoInstalada := '';
  if not RegQueryStringValue(HKCU, ChaveDesinstalar, 'UninstallString', Desinstalador) then
    Desinstalador := '';
  // cores do programa (em BGR)
  if IsDarkInstallMode then
  begin
    Tema := 'escuro';
    CorTexto := $E9ECE9;
    CorFraco := $ACB2AA;
    CorNoVerde := $131A0D;
    CorFundo := $131412;
  end
  else
  begin
    Tema := 'claro';
    CorTexto := $1E211F;
    CorFraco := $59615C;
    CorNoVerde := $FFFFFF;
    CorFundo := $F2F6F7;
  end;
  CarregarFonte;

  W := WizardForm.ClientWidth;
  H := WizardForm.ClientHeight;
  WizardForm.Bevel.Visible := False;
  WizardForm.Bevel1.Visible := False;
  WizardForm.BeveledLabel.Visible := False;
  WizardForm.MainPanel.Visible := False;
  WizardForm.OuterNotebook.SetBounds(0, 0, W, H);
  WizardForm.OuterNotebook.SendToBack;
  WizardForm.InnerNotebook.SetBounds(ScaleX(34), ScaleY(122), W - ScaleX(68), H - ScaleY(194));
  Figura(WizardForm.InnerPage, DaEscala('faixa'), ScaleX(18), ScaleY(18), W - ScaleX(36), ScaleY(88));
  FaixaTitulo := Texto(WizardForm.InnerPage, '', ScaleX(98), ScaleY(30), W - ScaleX(210), ScaleY(32), 16, $B5E7FB, True);
  FaixaSub := Texto(WizardForm.InnerPage, '', ScaleX(98), ScaleY(66), W - ScaleX(210), ScaleY(24), 10, $B4DFF2, False);

  // botões: os desenhados ficam exatamente em cima dos nativos
  Y := H - ScaleY(60);
  WizardForm.NextButton.SetBounds(W - ScaleX(184), Y, ScaleX(150), ScaleY(40));
  WizardForm.BackButton.SetBounds(W - ScaleX(294), Y, ScaleX(100), ScaleY(40));
  WizardForm.CancelButton.SetBounds(ScaleX(34), Y, ScaleX(100), ScaleY(40));
  WizardForm.NextButton.Font.Name := Fonte;
  WizardForm.BackButton.Font.Name := Fonte;
  WizardForm.CancelButton.Font.Name := Fonte;
  BtAvancar := Botao(WizardForm, DoTema('bt_verde'), W - ScaleX(184), Y, ScaleX(150), ScaleY(40), @ClicarAvancar);
  TxAvancar := TextoDoBotao(BtAvancar, CustomMessage('BtContinuar'), CorNoVerde, @ClicarAvancar);
  BtVoltar := Botao(WizardForm, DoTema('bt_neutro'), W - ScaleX(294), Y, ScaleX(100), ScaleY(40), @ClicarVoltar);
  TextoDoBotao(BtVoltar, CustomMessage('BtVoltar'), CorTexto, @ClicarVoltar);
  BtDesisti := Botao(WizardForm, DoTema('bt_neutro'), ScaleX(34), Y, ScaleX(100), ScaleY(40), @ClicarDesisti);
  TextoDoBotao(BtDesisti, CustomMessage('BtDesisti'), CorFraco, @ClicarDesisti);

  MontarBoasVindasEPronto;
  MontarPastaEAtalhos;
  MontarInstalando;
  if VersaoInstalada <> '' then
    MontarJaInstalado;
end;

// Com o desenhado à vista, o nativo fica com 1 ponto, escondido atrás dele (assim o Enter e o Esc
// continuam funcionando e ele nunca aparece por cima).
procedure Trocar(Nativo: TNewButton; Desenhado: TBitmapButton; Mostrar: Boolean);
begin
  Desenhado.Visible := Mostrar;
  Nativo.TabStop := not Mostrar;
  if Mostrar then
  begin
    Nativo.SetBounds(Desenhado.Left + ScaleX(10), Desenhado.Top + ScaleY(10), 1, 1);
    Desenhado.BringToFront;
  end
  else
    Nativo.SetBounds(Desenhado.Left, Desenhado.Top, Desenhado.Width, Desenhado.Height);
end;

// ---------------------------------------------------------------- andamento
function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = wpWelcome) and (PaginaJa <> nil);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Codigo: Integer;
begin
  Result := True;
  if (PaginaJa <> nil) and (CurPageID = PaginaJa.ID) and (Opcao = 1) then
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

function InstalacaoNova: Boolean;
begin
  Result := VersaoInstalada = '';
end;

function QuerAreaDeTrabalho: Boolean;
begin
  Result := Marcada[0];
end;

function QuerIniciar: Boolean;
begin
  Result := Marcada[1];
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
begin
  if MaxProgress > 0 then
    Cheio.Width := ScaleX(14) + Round((LarguraTrilho - ScaleX(14)) * (CurProgress * 1.0 / MaxProgress));
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Ja: Boolean;
  S: String;
  X, W: Integer;
begin
  Ja := (PaginaJa <> nil) and (CurPageID = PaginaJa.ID);
  // título na faixa de madeira
  if CurPageID = wpSelectDir then
  begin
    FaixaTitulo.Caption := CustomMessage('PastaTitulo');
    FaixaSub.Caption := CustomMessage('PastaSub');
  end
  else if CurPageID = wpInstalling then
  begin
    FaixaTitulo.Caption := CustomMessage('InstalandoTitulo');
    FaixaSub.Caption := CustomMessage('InstalandoSub');
  end
  else
  begin
    FaixaTitulo.Caption := WizardForm.PageNameLabel.Caption;
    FaixaSub.Caption := WizardForm.PageDescriptionLabel.Caption;
  end;
  // botões desenhados só nas telas conhecidas; nas outras (ex.: programa aberto) valem os nativos
  S := '';
  if CurPageID = wpWelcome then S := CustomMessage('BtInstalarBora')
  else if CurPageID = wpSelectDir then S := CustomMessage('BtInstalar')
  else if Ja then S := CustomMessage('BtContinuar')
  else if CurPageID = wpFinished then
  begin
    if InstalacaoNova then S := CustomMessage('BtCacar') else S := CustomMessage('BtFechar');
  end;
  if S <> '' then
  begin
    TxAvancar.Caption := S;
    BtAvancar.Caption := S;
  end;
  // "Desisti" vai para o lado do texto na tela com a placa
  if CurPageID = wpWelcome then
    BtDesisti.Left := ScaleX(258)
  else
    BtDesisti.Left := ScaleX(34);
  Trocar(WizardForm.NextButton, BtAvancar, S <> '');
  Trocar(WizardForm.BackButton, BtVoltar, (CurPageID = wpSelectDir) and WizardForm.BackButton.Visible);
  Trocar(WizardForm.CancelButton, BtDesisti, (CurPageID <> wpFinished) and WizardForm.CancelButton.Visible);
  if S <> '' then
    WizardForm.ActiveControl := BtAvancar;
  if CurPageID = wpFinished then
  begin
    X := ScaleX(258);
    W := WizardForm.ClientWidth - X - ScaleX(38);
    Vestir(WizardForm.FinishedHeadingLabel, CustomMessage('Pronto'), X, ScaleY(50), W, ScaleY(40), 18, True);
    if InstalacaoNova then S := CustomMessage('ProntoTexto')
    else if CompararVersoes('{#Versao}', VersaoInstalada) > 0 then S := CustomMessage('AtualizacaoConcluida')
    else S := CustomMessage('ReparoConcluido');
    Vestir(WizardForm.FinishedLabel, S, X, ScaleY(104), W, ScaleY(72), 11, False);
    if InstalacaoNova then
    begin
      WizardForm.RunList.Visible := False;
      Caixa(2, WizardForm.FinishedPage, CustomMessage('AbrirAgora'), X, ScaleY(184), W, @ClicarCaixa2);
      Marcar(2, True);
      Texto(WizardForm.FinishedPage, CustomMessage('ProntoNota'), X, ScaleY(224), W, ScaleY(66), 10, CorFraco, False);
    end;
  end;
end;

procedure CancelButtonClick(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  if Saindo then
    Confirm := False;
end;

procedure DeinitializeSetup;
begin
  // solta a fonte para a pasta temporária poder ser apagada
  if (Fonte = 'Nunito') or (Fonte = 'Manrope') then
  try
    RemoveFontResourceEx(ExpandConstant('{tmp}\') + Fonte + '.ttf', FR_PRIVATE, 0);
  except
  end;
end;
