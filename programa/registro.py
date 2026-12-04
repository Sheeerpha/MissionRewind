"""Log do programa: um arquivo por vez que o programa é aberto.

- Fica em %LOCALAPPDATA%\\MissionRewind\\logs (fora de Documentos, para o Acesso
  Controlado a Pastas e o OneDrive não atrapalharem o próprio log).
- São guardados os MAXIMO mais recentes; o mais antigo é apagado ao abrir o programa.
- Dados pessoais são mascarados antes de gravar (a pessoa vai ENVIAR este arquivo):
  a pasta do usuário vira %USERPROFILE%, o nome de usuário e o nome do PC somem e o
  número da conta Steam aparece só pelo final (7656…4881).
- O log nunca derruba o programa: se não der para gravar, ele simplesmente desliga.
"""

from idiomas import t
import datetime
import functools
import os
import platform
import re
import sys
import time
import traceback

PASTA = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'MissionRewind', 'logs')
MAXIMO = 5
PREFIXO = 'MissionRewind_'
PREFIXOS_ANTIGOS = ('ResetMissionsCOTW_',)   # logs de antes da 1.0: entram na conta e são apagados primeiro

_arquivo = None


def pasta():
    return PASTA


def arquivo_atual():
    return _arquivo


def _nome_curto(caminho):
    """Forma curta (8.3) do caminho, ex.: C:\\Users\\RUNNER~1 (o Windows às vezes usa essa forma)."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(caminho, buf, 1024):
            return buf.value
    except Exception:
        pass
    return ''


def mascarar(texto):
    texto = str(texto)
    perfil = os.environ.get('USERPROFILE', '')
    for p in sorted({perfil, _nome_curto(perfil)} - {''}, key=len, reverse=True):
        texto = re.sub(re.escape(p), '%USERPROFILE%', texto, flags=re.IGNORECASE)
        texto = re.sub(re.escape(p.replace('\\', '/')), '%USERPROFILE%', texto, flags=re.IGNORECASE)
    usuario = os.environ.get('USERNAME', '')
    curto = os.path.basename(_nome_curto(perfil)) if perfil else ''
    for u in {usuario, curto} - {''}:
        if len(u) >= 3:
            texto = re.sub(r'(?<=[\\/])' + re.escape(u) + r'(?=[\\/])', '<usuario>', texto, flags=re.IGNORECASE)
    pc = os.environ.get('COMPUTERNAME', '')
    if len(pc) >= 3:
        texto = re.sub(re.escape(pc), '<pc>', texto, flags=re.IGNORECASE)
    # contas Epic (32 letras e números) e e-mails
    texto = re.sub(r'(?<![0-9a-fA-F])([0-9a-fA-F]{4})[0-9a-fA-F]{24}([0-9a-fA-F]{4})(?![0-9a-fA-F])', r'\1…\2', texto)
    texto = re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '<e-mail>', texto)
    # contas Steam (76561...): mostra só o final
    texto = re.sub(r'7656119\d{10}', lambda m: '7656…' + m.group(0)[-4:], texto)
    return texto


def _logs_existentes(base):
    try:
        nomes = [n for n in os.listdir(base)
                 if n.endswith('.log') and any(n.startswith(p) for p in (PREFIXO,) + PREFIXOS_ANTIGOS)]
    except OSError:
        return []
    # do mais antigo para o mais novo pela data no nome (nomes antigos e novos misturados)
    def data(n):
        for p in (PREFIXO,) + PREFIXOS_ANTIGOS:
            if n.startswith(p):
                return n[len(p):]
        return n
    try:
        return [os.path.join(base, n) for n in sorted(nomes, key=data)]
    except OSError:
        return []


def iniciar(versao, base=None):
    """Começa o log desta abertura do programa (e apaga os mais antigos)."""
    global _arquivo, PASTA
    if base:
        PASTA = base
    try:
        os.makedirs(PASTA, exist_ok=True)
        existentes = _logs_existentes(PASTA)
        while len(existentes) >= MAXIMO:            # deixa espaço para o novo
            try:
                os.remove(existentes.pop(0))
            except OSError:
                break
        agora = datetime.datetime.now()
        nome = os.path.join(PASTA, f'{PREFIXO}{agora:%Y-%m-%d_%H-%M-%S}.log')
        n = 2
        while os.path.exists(nome):
            nome = os.path.join(PASTA, f'{PREFIXO}{agora:%Y-%m-%d_%H-%M-%S}_{n}.log')
            n += 1
        _arquivo = nome
        with open(_arquivo, 'w', encoding='utf-8') as f:
            f.write(f'Mission Rewind {versao}\n')
            f.write(f'Aberto em: {agora:%Y-%m-%d %H:%M:%S}\n')
            f.write(f'Windows: {platform.platform()}\n')
            f.write(f'Python: {sys.version.split()[0]}  |  .exe: {getattr(sys, "frozen", False)}\n')
            f.write('-' * 70 + '\n')
    except OSError:
        _arquivo = None
    return _arquivo


def log(mensagem, nivel='INFO'):
    if not _arquivo:
        return
    try:
        with open(_arquivo, 'a', encoding='utf-8') as f:
            f.write(f'{datetime.datetime.now():%H:%M:%S} [{nivel}] {mascarar(mensagem)}\n')
    except OSError:
        pass


def clique(texto):
    """Botão ou link clicado (só o nome dele)."""
    texto = ' '.join(str(texto or '').split())
    if texto:
        log(f'Clique: {texto[:80]}')


def medir(nome):
    """Decorador: anota o começo, o resultado e a duração de uma operação."""
    def por_volta(funcao):
        @functools.wraps(funcao)
        def rodar(*args, **kwargs):
            inicio = time.perf_counter()
            log(f'Início: {nome}')
            try:
                resultado = funcao(*args, **kwargs)
            except Exception as erro:
                log(f'Falhou: {nome} em {time.perf_counter() - inicio:.2f} s ({type(erro).__name__})', 'ERRO')
                raise
            log(f'Concluído: {nome} em {time.perf_counter() - inicio:.2f} s')
            return resultado
        return rodar
    return por_volta


def log_erro(mensagem, erro):
    log(f'{mensagem}: {erro!r}', 'ERRO')
    if _arquivo and isinstance(erro, BaseException):
        detalhes = ''.join(traceback.format_exception(type(erro), erro, erro.__traceback__))
        log(t('texto_registro_128') + detalhes.rstrip(), 'ERRO')


def conteudo_atual(limite=20000):
    """Texto do log desta abertura (o final, se for muito grande), para "Copiar detalhes"."""
    if not _arquivo:
        return ''
    try:
        with open(_arquivo, encoding='utf-8') as f:
            texto = f.read()
        return texto if len(texto) <= limite else '…\n' + texto[-limite:]
    except OSError:
        return ''
