# Gera o programa no seu PC e monta a pasta para enviar (sem passar pelo GitHub):
#   <projeto>\MissionRewind_v<versão>\       (pasta com o .exe e os LEIA-ME)
#   <projeto>\MissionRewind_v<versão>.zip    (a mesma pasta compactada)
# Uso: clique com o botão direito neste arquivo > "Executar com o PowerShell"
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$projeto = Split-Path $PSScriptRoot -Parent

# Versão lida do próprio programa (VERSAO = '0.9.5 (Beta)' -> v0.9.5-beta)
$linha = Select-String -Path cotw_app.py -Pattern "^VERSAO = '([0-9.]+)(.*)'" | Select-Object -First 1
$numeros = $linha.Matches[0].Groups[1].Value
while (($numeros -split '\.').Count -lt 3) { $numeros += '.0' }   # 1.0 -> 1.0.0
$versao = 'v' + $numeros
if ($linha.Matches[0].Groups[2].Value -match 'Beta') { $versao += '-beta' }
$nome = "MissionRewind_$versao"

if (-not (Test-Path .venv)) {
    py -3 -m venv .venv
    .venv\Scripts\python.exe -m pip install pyinstaller pillow
}
.venv\Scripts\python.exe -c "import PIL" 2>$null
if ($LASTEXITCODE -ne 0) { .venv\Scripts\python.exe -m pip install pillow }
.venv\Scripts\python.exe -X utf8 testes.py
if ($LASTEXITCODE -ne 0) { Write-Host 'Os testes falharam; o .exe NÃO foi gerado.'; exit 1 }

# Nome, autor e versão que aparecem nas propriedades do .exe
$versaoExe = Join-Path ([IO.Path]::GetTempPath()) 'missionrewind_dados_exe.txt'
.venv\Scripts\python.exe -X utf8 dados_exe.py $versaoExe
if ($LASTEXITCODE -ne 0) { Write-Host 'Falha ao preparar os dados do .exe.'; exit 1 }
# Portátil: um .exe só (a versão 1.0 se atualiza por ele, então o .zip precisa continuar assim)
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name MissionRewind --icon icone.ico --version-file "$versaoExe" --add-data "icone.ico;." --add-data "mapas;mapas" --add-data "fontes;fontes" cotw_app.py
if ($LASTEXITCODE -ne 0) { Write-Host 'Falha ao gerar o .exe.'; exit 1 }
# Instalado: arquivos separados, abre mais rápido (dist\MissionRewind\)
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --contents-directory arquivos_do_app --windowed --name MissionRewind --icon icone.ico --version-file "$versaoExe" --add-data "icone.ico;." --add-data "mapas;mapas" --add-data "fontes;fontes" cotw_app.py
if ($LASTEXITCODE -ne 0) { Write-Host 'Falha ao gerar o .exe.'; exit 1 }

$pasta = Join-Path $projeto $nome
$zip = Join-Path $projeto "$nome.zip"
if (Test-Path $pasta) { Remove-Item $pasta -Recurse -Force }
if (Test-Path $zip) { Remove-Item $zip -Force }
New-Item -ItemType Directory $pasta | Out-Null
Copy-Item 'dist\MissionRewind.exe' $pasta
Copy-Item 'LEIA-ME (distribuicao).txt' (Join-Path $pasta 'LEIA-ME_PRIMEIRO.txt')
Copy-Item 'README (distribuicao).txt' (Join-Path $pasta 'README_FIRST.txt')
Copy-Item 'LEEME (distribuicao).txt' (Join-Path $pasta 'LEEME_PRIMERO.txt')
Compress-Archive -Path $pasta -DestinationPath $zip

# Instalador (só se o Inno Setup 6 estiver instalado neste PC)
$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
    $numero = $linha.Matches[0].Groups[1].Value
    & $iscc /Q "/DVersao=$numero" "/DTag=$versao" /DOrigem=dist\MissionRewind "/O$projeto" instalador.iss
    if ($LASTEXITCODE -ne 0) { Write-Host 'Falha ao gerar o instalador.'; exit 1 }
    Write-Host "Instalador: $(Join-Path $projeto "MissionRewind_Instalador_$versao.exe")"
} else {
    Write-Host 'Inno Setup 6 não encontrado: o instalador não foi gerado (o .zip foi).'
}

Write-Host ''
Write-Host "Pronto! Para enviar: $zip"
