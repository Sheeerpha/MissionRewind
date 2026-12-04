"""Consulta de vers?es e download verificado do instalador oficial."""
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
from pathlib import Path
from shutil import rmtree

import idiomas

REPOSITORIO = 'Sheeerpha/MissionRewind'
REPOSITORIOS_ACEITOS = (REPOSITORIO, 'Sheeerpha/ResetMissionsCOTW')   # nome antigo (o GitHub redireciona)
URL_API = f'https://api.github.com/repos/{REPOSITORIO}/releases/latest'
PAGINA = f'https://github.com/{REPOSITORIO}/releases/latest'
DOWNLOADS = f'https://github.com/{REPOSITORIO}/releases/download/'
ARG_DEPOIS = '--depois-de-atualizar'
SUFIXO_ANTIGO = '.antigo'
SUFIXO_NOVO = '.novo'
LIMITE_INSTALADOR = 200 * 1024 * 1024
CHAVE_INSTALACAO = (r'Software\Microsoft\Windows\CurrentVersion\Uninstall'
                    r'\{8C3E5B2A-4F1D-4B7E-9A61-5D2C7E0F3B19}_is1')

Novidade = collections.namedtuple('Novidade', 'tag link notas instalador tamanho sha256')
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


def nome_instalador(tag):
    if re.fullmatch(r'v[0-9]+[.][0-9]+[.][0-9]+', tag):
        return f'MissionRewind_Instalador_{tag}.exe'
    return ''


def de_dados(dados):
    tag = str(dados.get('tag_name') or '')
    nova = Novidade(tag, str(dados.get('html_url') or ''), str(dados.get('body') or '').strip())
    nome = nome_instalador(tag)
    if not nome:
        return nova
    assets = [asset for asset in dados.get('assets') or [] if asset.get('name') == nome]
    if len(assets) != 1:
        return nova
    asset = assets[0]
    digest = str(asset.get('digest') or '')
    tamanho = asset.get('size')
    return nova._replace(instalador=str(asset.get('browser_download_url') or ''),
                         tamanho=tamanho if type(tamanho) is int else 0,
                         sha256=digest[7:].lower() if digest.startswith('sha256:') else '')


def link_seguro(link):
    """Limita a navegação à página de releases do projeto."""
    for repo in REPOSITORIOS_ACEITOS:
        base = f'https://github.com/{repo}/releases/'
        if link in (base[:-1], base + 'latest') or re.fullmatch(re.escape(base) + r'tag/[A-Za-z0-9._-]+', link):
            return link
    return PAGINA


def instalador_verificavel(novidade):
    nome = nome_instalador(novidade.tag)
    return bool(nome and novidade.instalador == f'{DOWNLOADS}{novidade.tag}/{nome}'
                and 0 < novidade.tamanho <= LIMITE_INSTALADOR
                and re.fullmatch(r'[0-9a-f]{64}', novidade.sha256))


def verificar(versao_local, hoje=None):
    """Devolve a Novidade se houver versão mais nova; senão None. Consulta o GitHub TODA vez que o
    programa abre (desde a 0.9.9)."""
    try:
        nova = procurar(versao_local, hoje)
    except Exception:
        return None          # sem internet, GitHub fora do ar etc.: tenta na próxima vez
    if nova is not None and idiomas.ler_config().get('atualizacao_ignorada') == nova.tag:
        return None
    return nova


def procurar(versao_local, hoje=None):
    """Como verificar, mas o erro de internet aparece e a versão ignorada também conta."""
    hoje = (hoje or datetime.date.today()).isoformat()
    nova = consultar()
    if not isinstance(nova, Novidade):
        nova = Novidade(*nova)
    idiomas.salvar_config(atualizacao_consultada_em=hoje, atualizacao_tag=nova.tag, atualizacao_link=nova.link)
    if not mais_nova(nova.tag, versao_local):
        return None
    nova = nova._replace(link=link_seguro(nova.link))
    return nova if instalador_verificavel(nova) else nova._replace(instalador='', tamanho=0, sha256='')


def ignorar(tag):
    idiomas.salvar_config(atualizacao_ignorada=tag)


def programa_atual():
    return os.path.abspath(sys.executable)


def copia_instalada():
    """Confirma que o processo atual executa o arquivo registrado pelo Inno Setup."""
    if not getattr(sys, 'frozen', False):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_INSTALACAO) as chave:
            pasta, tipo = winreg.QueryValueEx(chave, 'InstallLocation')
        return (tipo == winreg.REG_SZ and os.path.isabs(pasta)
                and os.path.samefile(programa_atual(), os.path.join(pasta, 'MissionRewind.exe')))
    except (ImportError, OSError, TypeError, ValueError):
        return False


def pode_atualizar_sozinho(novidade):
    return bool(novidade and instalador_verificavel(novidade) and copia_instalada())


class ErroAtualizacao(Exception):
    pass


def baixar(novidade, pasta, progresso=None, tempo_limite=30):
    """Baixa somente o instalador que possui tamanho e SHA-256 v?lidos na release."""
    if not instalador_verificavel(novidade):
        raise ErroAtualizacao(idiomas.t('texto_atualizacao_152'))
    destino = Path(pasta) / nome_instalador(novidade.tag)
    soma = hashlib.sha256()
    feito = 0
    saida = destino.open('xb')
    try:
        with saida as f, urllib.request.urlopen(_pedido(novidade.instalador), timeout=tempo_limite) as resposta:
            while bloco := resposta.read(256 * 1024):
                feito += len(bloco)
                if feito > novidade.tamanho:
                    raise ErroAtualizacao(idiomas.t('texto_atualizacao_162'))
                soma.update(bloco)
                f.write(bloco)
                if progresso:
                    progresso(feito, novidade.tamanho)
        if feito != novidade.tamanho or soma.hexdigest() != novidade.sha256:
            raise ErroAtualizacao(idiomas.t('texto_atualizacao_168'))
        return destino
    except Exception:
        destino.unlink(missing_ok=True)
        raise


def pasta_dos_instaladores():
    return Path(idiomas.pasta_config()) / 'instaladores'


def preparar(novidade, progresso=None):
    cache = pasta_dos_instaladores()
    cache.mkdir(parents=True, exist_ok=True)
    pasta = tempfile.mkdtemp(prefix='atualizacao-', dir=cache)
    try:
        return baixar(novidade, pasta, progresso)
    except Exception:
        rmtree(pasta, ignore_errors=True)
        raise


def abrir_instalador(caminho, novidade):
    """Confere novamente o arquivo e abre o assistente de instalação visível."""
    with Path(caminho).open('rb') as arquivo:
        if hashlib.file_digest(arquivo, 'sha256').hexdigest() != novidade.sha256:
            raise ErroAtualizacao(idiomas.t('texto_atualizacao_194'))
    subprocess.Popen([os.fspath(caminho)], close_fds=True)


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


def limpar_instaladores_antigos():
    """Descarta downloads tempor?rios antigos, sem bloquear a abertura do app."""
    try:
        pastas = list(pasta_dos_instaladores().glob('atualizacao-*'))
        limite = time.time() - 86400
        for pasta in pastas:
            if pasta.stat().st_mtime < limite:
                rmtree(pasta, ignore_errors=True)
    except OSError:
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


class ConsultaManual:
    """O botão "Verificar atualização": .resultado (Novidade ou None) e .erro (sem internet)."""

    def __init__(self, versao_local):
        self.pronto, self.resultado, self.erro = False, None, None
        threading.Thread(target=self._rodar, args=(versao_local,), daemon=True).start()

    def _rodar(self, versao_local):
        try:
            self.resultado = procurar(versao_local)
        except Exception as e:
            self.erro = e
        self.pronto = True


class Atualizando:
    """Baixa e verifica o instalador numa thread. A janela olha .feito, .total, .pronto, .erro e .programa."""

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
