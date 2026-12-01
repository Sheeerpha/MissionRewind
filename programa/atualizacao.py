"""Versão nova: aviso, notas e atualização automática (etapa 8 da 1.0).

Ao abrir, o programa pergunta à página pública de Releases do GitHub qual é a última
versão publicada (toda vez que abre). Se for mais nova que esta, a janela mostra as notas
e oferece "Atualizar agora" ou "Manter esta versão".

Atualizar agora (só no .exe; rodando pelo Python, abre a página para baixar):
1. baixa o .zip da Release, SÓ do endereço de downloads do próprio projeto;
2. confere o tamanho e, quando o GitHub informa, o SHA-256;
3. tira o .exe de dentro do .zip e confere que é um programa do Windows ("MZ");
4. troca no MESMO lugar: o atual vira "<nome>.exe.antigo" (o Windows deixa renomear um
   programa aberto) e o novo assume o nome; se algo falhar, desfaz;
5. abre o novo com --depois-de-atualizar (ele espera este fechar) e este fecha.
O "<nome>.exe.antigo" é apagado na abertura seguinte.

- Não envia nenhum dado pessoal: é só uma consulta à página pública do projeto.
- Sem internet ou com qualquer erro, simplesmente não mostra nada (ou avisa que não deu).
- "Manter esta versão" esconde o aviso só nesta abertura (avisa de novo na próxima).
"""
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

import idiomas

REPOSITORIO = 'Sheeerpha/MissionRewind'
REPOSITORIOS_ACEITOS = (REPOSITORIO, 'Sheeerpha/ResetMissionsCOTW')   # nome antigo (o GitHub redireciona)
URL_API = f'https://api.github.com/repos/{REPOSITORIO}/releases/latest'
PAGINA = f'https://github.com/{REPOSITORIO}/releases/latest'
DOWNLOADS = f'https://github.com/{REPOSITORIO}/releases/download/'
ARG_DEPOIS = '--depois-de-atualizar'
SUFIXO_ANTIGO = '.antigo'
SUFIXO_NOVO = '.novo'
LIMITE_ZIP = 200 * 1024 * 1024      # nenhum .zip do programa chega perto disso

Novidade = collections.namedtuple('Novidade', 'tag link notas zip tamanho sha256')
Novidade.__new__.__defaults__ = ('', '', 0, '')


def numero(texto):
    """'v0.9.7-beta' -> (0, 9, 7); '0.9.7 (Beta)' -> (0, 9, 7); sem número -> ()."""
    m = re.search(r'(\d+(?:\.\d+)*)', texto or '')
    return tuple(int(x) for x in m.group(1).split('.')) if m else ()


def mais_nova(remota, local):
    """'v1.0.1' > '1.0'; '1.0' == 'v1.0.0' (zeros no fim não contam)."""
    a, b = numero(remota), numero(local)
    if not a:
        return False
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def _pedido(url):
    return urllib.request.Request(url, headers={'User-Agent': 'MissionRewind',
                                                'Accept': 'application/vnd.github+json'})


def consultar(tempo_limite=6):
    """Dados da última Release publicada no GitHub (Novidade)."""
    with urllib.request.urlopen(_pedido(URL_API), timeout=tempo_limite) as resposta:
        dados = json.load(resposta)
    return de_dados(dados)


def de_dados(dados):
    """Monta a Novidade a partir da resposta do GitHub (escolhe o .zip do programa)."""
    zip_url, tamanho, sha = '', 0, ''
    for a in dados.get('assets') or []:
        nome = str(a.get('name') or '')
        if nome.lower().endswith('.zip'):
            zip_url = str(a.get('browser_download_url') or '')
            tamanho = int(a.get('size') or 0)
            digest = str(a.get('digest') or '')
            sha = digest[7:].lower() if digest.startswith('sha256:') else ''
            break
    return Novidade(str(dados.get('tag_name') or ''), str(dados.get('html_url') or ''),
                    str(dados.get('body') or '').strip(), zip_url, tamanho, sha)


def link_seguro(link):
    """Só abre links da página do próprio projeto."""
    return link if any(link.startswith(f'https://github.com/{r}/') for r in REPOSITORIOS_ACEITOS) else PAGINA


def zip_seguro(url):
    return bool(url) and url.lower().endswith('.zip') and any(
        url.startswith(f'https://github.com/{r}/releases/download/') for r in REPOSITORIOS_ACEITOS)


def verificar(versao_local, hoje=None):
    """Devolve a Novidade se houver versão mais nova; senão None. Consulta o GitHub TODA vez que o
    programa abre (desde a 0.9.9)."""
    cfg = idiomas.ler_config()
    hoje = (hoje or datetime.date.today()).isoformat()
    try:
        nova = consultar()
        if not isinstance(nova, Novidade):
            nova = Novidade(*nova)
    except Exception:
        return None          # sem internet, GitHub fora do ar etc.: tenta na próxima vez
    idiomas.salvar_config(atualizacao_consultada_em=hoje, atualizacao_tag=nova.tag, atualizacao_link=nova.link)
    if not mais_nova(nova.tag, versao_local) or cfg.get('atualizacao_ignorada') == nova.tag:
        return None
    return nova._replace(link=link_seguro(nova.link), zip=nova.zip if zip_seguro(nova.zip) else '')


def ignorar(tag):
    idiomas.salvar_config(atualizacao_ignorada=tag)


def pode_atualizar_sozinho(novidade):
    """Só o .exe se troca sozinho (rodando pelo Python, quem atualiza é o Git/a pessoa)."""
    return bool(getattr(sys, 'frozen', False) and novidade and zip_seguro(novidade.zip))


def programa_atual():
    return os.path.abspath(sys.executable)


class ErroAtualizacao(Exception):
    pass


def baixar(novidade, pasta, progresso=None, tempo_limite=30):
    """Baixa o .zip para `pasta` (conferindo tamanho e SHA-256) e devolve o caminho."""
    if not zip_seguro(novidade.zip):
        raise ErroAtualizacao('endereço de download fora do projeto')
    destino = os.path.join(pasta, 'atualizacao.zip')
    soma = hashlib.sha256()
    feito = 0
    with urllib.request.urlopen(_pedido(novidade.zip), timeout=tempo_limite) as resp, open(destino, 'wb') as f:
        total = int(resp.headers.get('Content-Length') or novidade.tamanho or 0)
        while True:
            bloco = resp.read(256 * 1024)
            if not bloco:
                break
            feito += len(bloco)
            if feito > LIMITE_ZIP:
                raise ErroAtualizacao('arquivo grande demais')
            soma.update(bloco)
            f.write(bloco)
            if progresso:
                progresso(feito, total)
    if novidade.tamanho and feito != novidade.tamanho:
        raise ErroAtualizacao(f'tamanho diferente ({feito} de {novidade.tamanho} bytes)')
    if novidade.sha256 and soma.hexdigest() != novidade.sha256:
        raise ErroAtualizacao('o arquivo baixado não confere (SHA-256)')
    return destino


def extrair_exe(zip_path, destino):
    """Tira o (único) .exe de dentro do .zip e grava em `destino`."""
    with zipfile.ZipFile(zip_path) as z:
        exes = [i for i in z.infolist() if i.filename.lower().endswith('.exe') and not i.is_dir()]
        if len(exes) != 1:
            raise ErroAtualizacao(f'esperava 1 programa dentro do .zip, achei {len(exes)}')
        with z.open(exes[0]) as origem, open(destino, 'wb') as f:
            inicio = origem.read(2)
            if inicio != b'MZ':
                raise ErroAtualizacao('o arquivo dentro do .zip não é um programa do Windows')
            f.write(inicio)
            while True:
                bloco = origem.read(1024 * 1024)
                if not bloco:
                    break
                f.write(bloco)
    return destino


def trocar(atual, novo):
    """Põe `novo` no lugar de `atual` (o atual vira .antigo). Se falhar, desfaz."""
    antigo = atual + SUFIXO_ANTIGO
    if os.path.exists(antigo):
        os.remove(antigo)          # sobra de uma atualização anterior
    os.replace(atual, antigo)
    try:
        os.replace(novo, atual)
    except Exception:
        os.replace(antigo, atual)
        raise


def preparar(novidade, progresso=None, atual=None):
    """Baixa, confere e troca. Devolve o caminho do programa (já novo). Levanta erro se não deu."""
    atual = atual or programa_atual()
    novo = atual + SUFIXO_NOVO
    with tempfile.TemporaryDirectory(prefix='rmc_atualizacao_') as tmp:
        zip_path = baixar(novidade, tmp, progresso)
        try:
            extrair_exe(zip_path, novo)
            trocar(atual, novo)
        finally:
            if os.path.exists(novo):
                try:
                    os.remove(novo)
                except OSError:
                    pass
    _anotar_versao_no_windows(novidade.tag)
    return atual


def ambiente_limpo():
    """Variáveis de ambiente para abrir o programa de novo como uma abertura NOVA.
    O .exe (PyInstaller --onefile) se descompacta numa pasta temporária e guarda o endereço dela em
    variáveis _MEI/_PYI. Sem limpar, o programa novo herda esse endereço, usa a pasta do antigo e,
    quando o antigo fecha e apaga a pasta, quebra ("No such file ... base_library.zip")."""
    amb = {k: v for k, v in os.environ.items() if not k.upper().startswith(('_MEI', '_PYI'))}
    amb['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return amb


def abrir_de_novo(comando):
    """Abre o programa (comando = lista) separado deste, já avisando para esperar este fechar."""
    subprocess.Popen(list(comando) + [ARG_DEPOIS, str(os.getpid())], close_fds=True, env=ambiente_limpo(),
                     creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))


def reabrir(programa):
    """Abre a versão nova (ela espera esta fechar antes de aparecer)."""
    abrir_de_novo([programa])


def esperar_a_anterior(argv=None, limite=20.0):
    """Na versão nova: espera a anterior (pid no argumento) fechar, para não cair no "uma janela só"."""
    argv = sys.argv if argv is None else argv
    if ARG_DEPOIS not in argv:
        return False
    try:
        pid = int(argv[argv.index(ARG_DEPOIS) + 1])
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x00100000, False, pid)     # SYNCHRONIZE
        if h:
            k32.WaitForSingleObject(h, int(limite * 1000))
            k32.CloseHandle(h)
    except Exception:
        time.sleep(2)
    return True


def limpar_sobras(atual=None):
    """Apaga o "<programa>.antigo" e o ".novo" que sobraram de uma atualização (com algumas tentativas)."""
    atual = atual or programa_atual()
    for sobra in (atual + SUFIXO_ANTIGO, atual + SUFIXO_NOVO):
        for _ in range(5):
            if not os.path.exists(sobra):
                break
            try:
                os.remove(sobra)
            except OSError:
                time.sleep(0.5)


def _anotar_versao_no_windows(tag):
    """Se foi instalado pelo instalador, atualiza a versão que aparece em "Aplicativos instalados"."""
    try:
        import winreg
        chave = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8C3E5B2A-4F1D-4B7E-9A61-5D2C7E0F3B19}_is1'
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chave, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, 'DisplayVersion', 0, winreg.REG_SZ, tag.lstrip('v'))
    except Exception:
        pass


class Consulta:
    """Faz a consulta sem travar a janela. A janela olha .pronto e .resultado de tempos em tempos."""

    def __init__(self, versao_local):
        self.pronto = False
        self.resultado = None
        threading.Thread(target=self._rodar, args=(versao_local,), daemon=True).start()

    def _rodar(self, versao_local):
        try:
            self.resultado = verificar(versao_local)
        except Exception:
            self.resultado = None
        self.pronto = True


class Atualizando:
    """Baixa e troca numa thread. A janela olha .feito, .total, .pronto, .erro e .programa."""

    def __init__(self, novidade):
        self.feito = self.total = 0
        self.pronto = False
        self.erro = None
        self.programa = None
        threading.Thread(target=self._rodar, args=(novidade,), daemon=True).start()

    def _progresso(self, feito, total):
        self.feito, self.total = feito, total

    def _rodar(self, novidade):
        try:
            self.programa = preparar(novidade, self._progresso)
        except Exception as e:
            self.erro = e
        self.pronto = True
