"""Log do programa: um arquivo por vez que o programa é aberto.

- Fica em %LOCALAPPDATA%\\MissionRewind\\logs (fora de Documentos, para o Acesso
  Controlado a Pastas e o OneDrive não atrapalharem o próprio log).
- São guardados os MAXIMO mais recentes; o mais antigo é apagado ao abrir o programa.
- Dados pessoais são mascarados antes de gravar (a pessoa vai ENVIAR este arquivo):
  a pasta do usuário vira %USERPROFILE%, o nome de usuário e o nome do PC somem e o
  número da conta Steam aparece só pelo final (7656…4881).
- O log nunca derruba o programa: se não der para gravar, ele simplesmente desliga.
- (1.1.1) Cada abertura termina com "=== FECHADO: <motivo> ===". A abertura seguinte confere:
  sem essa linha, o programa não terminou direito (crash, travou, Gerenciador de Tarefas, PC
  desligou) e isso é anotado nos dois logs. Um vigia anota TRAVAMENTO (com o ponto do código)
  quando a janela fica 5 s sem responder. "Enviar sugestão" manda os últimos 5 logs (ultimos()).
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
    global _arquivo, PASTA, _fechado, _aberto_em, _motivo
    if base:
        PASTA = base
    _fechado, _motivo, _aberto_em = False, None, time.monotonic()
    try:
        os.makedirs(PASTA, exist_ok=True)
        existentes = _logs_existentes(PASTA)
        _conferir_anterior(existentes)   # a abertura anterior terminou direito?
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
            if _resumo_anterior:
                f.write(mascarar(_resumo_anterior) + '\n')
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


# ---------------------------------------------------------------- 1.1.1: diário mais completo
# Cada abertura termina com uma linha "=== FECHADO ...". Se a abertura seguinte não acha essa
# linha no log anterior, o programa não terminou direito (fechado à força pelo Gerenciador de
# Tarefas, travou, crash, PC desligou). Um vigia separado anota quando a janela para de responder.

FIM = '=== FECHADO'
SEM_FIM = '=== NÃO FECHOU NORMALMENTE'
TRAVOU = 'TRAVAMENTO'
LIMITE_TRAVA = 5          # segundos sem responder para contar como travamento
AINDA_TRAVADO = 30        # depois disso, anota de novo (e de novo a cada 30 s)
VIVO_A_CADA = 600         # uma linha "ainda aberto" a cada 10 min (mostra até quando o programa viveu)

_motivo = None
_aberto_em = None
_fechado = False
_ultima_batida = None
_falhas = None            # arquivo aberto para o faulthandler (crash do próprio Python)
_resumo_anterior = ''


def motivo_fechar(texto):
    """Diz por que o programa vai fechar (anotado no fim do log)."""
    global _motivo
    _motivo = texto


def memoria_mb():
    """Memória usada pelo programa, em MB (0 se não der para saber)."""
    try:
        import ctypes
        from ctypes import wintypes

        class Contadores(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD),
                        ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t),
                        ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                        ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t)]
        c = Contadores()
        c.cb = ctypes.sizeof(c)
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        if k32.K32GetProcessMemoryInfo(wintypes.HANDLE(k32.GetCurrentProcess()), ctypes.byref(c), c.cb):
            return round(c.WorkingSetSize / 1048576)
    except Exception:
        pass
    return 0


def _duracao(segundos):
    segundos = int(segundos)
    h, resto = divmod(segundos, 3600)
    m, s = divmod(resto, 60)
    return f'{h} h {m:02d} min' if h else (f'{m} min {s:02d} s' if m else f'{s} s')


def analisar(texto):
    """Como uma abertura terminou, pelo texto do log: (situação, explicação).
    situação: 'normal', 'crash', 'travado', 'interrompido' ou 'sem_registro'."""
    if FIM in texto:
        return 'normal', texto[texto.rfind(FIM):].splitlines()[0]
    linhas = [l for l in texto.splitlines() if l.strip()]
    ultima = linhas[-1][:120] if linhas else ''
    if 'Fatal Python error' in texto or 'Windows fatal exception' in texto:
        return 'crash', f'o programa quebrou (crash). Última linha: {ultima}'
    trava = texto.rfind(TRAVOU)
    if trava >= 0 and texto.rfind('Voltou a responder') < trava:
        return 'travado', ('a janela estava TRAVADA (sem responder) quando o programa acabou: '
                           f'provavelmente foi fechado à força. Última linha: {ultima}')
    if not linhas:
        return 'sem_registro', 'log vazio'
    return 'interrompido', ('o programa acabou sem fechar a janela (Gerenciador de Tarefas, '
                            f'PC desligado/reiniciado ou sem energia). Último registro: {ultima}')


def _conferir_anterior(existentes):
    """Olha o log da abertura anterior; se ela não terminou direito, anota nos dois logs."""
    global _resumo_anterior
    _resumo_anterior = ''
    if not existentes:
        return
    anterior = existentes[-1]
    try:
        with open(anterior, encoding='utf-8', errors='replace') as f:
            texto = f.read()
    except OSError:
        return
    if SEM_FIM in texto:           # já foi conferido antes
        return
    situacao, explicacao = analisar(texto)
    nome = os.path.basename(anterior)
    if situacao == 'normal':
        _resumo_anterior = f'Abertura anterior ({nome}): fechou normalmente.'
        return
    _resumo_anterior = f'ATENÇÃO: a abertura anterior ({nome}) NÃO fechou normalmente: {explicacao}'
    try:
        with open(anterior, 'a', encoding='utf-8') as f:
            f.write(f'{SEM_FIM} (visto ao abrir de novo em {datetime.datetime.now():%Y-%m-%d %H:%M:%S}): '
                    f'{mascarar(explicacao)} ===\n')
    except OSError:
        pass


def resumo_anterior():
    return _resumo_anterior


def ligar_vigias():
    """Anota no log crashes do Python, erros sem tratamento (também em threads)."""
    global _falhas
    if not _arquivo:
        return
    try:
        import faulthandler
        _falhas = open(_arquivo, 'a', encoding='utf-8')
        faulthandler.enable(file=_falhas, all_threads=True)
    except Exception:
        _falhas = None
    antigo = sys.excepthook

    def sem_tratamento(tipo, erro, tb):
        log_erro('Erro sem tratamento', erro)
        try:
            antigo(tipo, erro, tb)
        except Exception:
            pass
    sys.excepthook = sem_tratamento
    try:
        import threading

        def em_thread(args):
            log_erro(f'Erro sem tratamento na tarefa {getattr(args.thread, "name", "?")}', args.exc_value)
        threading.excepthook = em_thread
    except Exception:
        pass
    import atexit
    atexit.register(lambda: fechar(_motivo or 'o programa terminou sem fechar a janela'))


def vigiar_travamentos(janela):
    """Batida a cada segundo no laço da janela + vigia numa thread: se a batida parar por mais de
    LIMITE_TRAVA s, anota TRAVAMENTO com o ponto do código onde a janela está parada."""
    global _ultima_batida, _aberto_em
    import threading
    if _aberto_em is None:
        _aberto_em = time.monotonic()
    principal = threading.main_thread().ident
    _ultima_batida = time.monotonic()

    def bater():
        global _ultima_batida
        _ultima_batida = time.monotonic()
        try:
            janela.after(1000, bater)
        except Exception:
            pass
    bater()

    def vigia():
        travado_desde = None
        avisado = 0
        anterior = time.monotonic()
        ultimo_vivo = anterior
        while not _fechado:
            time.sleep(1)
            agora = time.monotonic()
            if agora - anterior > 3:            # o próprio vigia atrasou: o PC dormiu ou hibernou
                anterior = agora
                _bater_agora()
                continue
            anterior = agora
            parado = agora - _ultima_batida
            if parado >= LIMITE_TRAVA:
                if travado_desde is None:
                    travado_desde = _ultima_batida
                    avisado = LIMITE_TRAVA
                    pilha = ''
                    quadro = sys._current_frames().get(principal)
                    if quadro is not None:
                        pilha = ''.join(traceback.format_stack(quadro)[-8:]).rstrip()
                    log(f'{TRAVOU}: a janela não responde há {int(parado)} s. Parada em:\n{pilha}', 'ERRO')
                elif parado >= avisado + AINDA_TRAVADO:
                    avisado += AINDA_TRAVADO
                    log(f'{TRAVOU}: continua sem responder ({int(parado)} s)', 'ERRO')
            elif travado_desde is not None:
                log(f'Voltou a responder depois de {agora - travado_desde:.1f} s travada', 'AVISO')
                travado_desde = None
            if agora - ultimo_vivo >= VIVO_A_CADA:
                ultimo_vivo = agora
                log(f'Ainda aberto ({_duracao(agora - _aberto_em)}, memória {memoria_mb()} MB)')
    threading.Thread(target=vigia, name='vigia de travamentos', daemon=True).start()


def _bater_agora():
    global _ultima_batida
    _ultima_batida = time.monotonic()


def fechar(motivo=None):
    """Última linha do log: como e por que o programa fechou (só a primeira chamada vale)."""
    global _fechado, _falhas
    if _fechado or not _arquivo:
        return
    _fechado = True
    tempo = _duracao(time.monotonic() - _aberto_em) if _aberto_em is not None else '?'
    try:
        with open(_arquivo, 'a', encoding='utf-8') as f:
            f.write(f'{datetime.datetime.now():%H:%M:%S} {FIM}: {mascarar(motivo or _motivo or "janela fechada")} '
                    f'(aberto por {tempo}, memória {memoria_mb()} MB) ===\n')
    except OSError:
        pass
    if _falhas is not None:
        try:
            import faulthandler
            faulthandler.disable()
            _falhas.close()
        except Exception:
            pass
        _falhas = None


def _cortar(texto, limite):
    """Mantém o começo (versão, Windows) e o fim (o que aconteceu por último)."""
    if len(texto) <= limite:
        return texto
    cabeca = min(800, limite // 4)
    return texto[:cabeca] + '\n… (parte do meio cortada) …\n' + texto[-(limite - cabeca - 40):]


def ultimos(n=MAXIMO, limite=45000):
    """Os n logs mais recentes num texto só (do mais novo para o mais antigo), mascarados.
    O espaço que um log pequeno não usa passa para os seguintes."""
    arquivos = list(reversed(_logs_existentes(PASTA)))[:n]
    if not arquivos:
        return ''
    partes = []
    sobra = limite
    for i, caminho in enumerate(arquivos):
        try:
            with open(caminho, encoding='utf-8', errors='replace') as f:
                texto = mascarar(f.read())
        except OSError:
            continue
        nome = os.path.basename(caminho)
        if caminho == _arquivo:
            nome += ' (esta abertura)'
        else:
            situacao, _ = analisar(texto)
            nome += {'normal': ' (fechou normalmente)', 'crash': ' (CRASH)', 'travado': ' (TRAVOU)',
                     'interrompido': ' (NÃO fechou normalmente)'}.get(situacao, '')
        cabecalho = f'===== {i + 1}/{len(arquivos)}: {nome} =====\n'
        cota = max(1500, sobra // (len(arquivos) - i)) - len(cabecalho)
        trecho = _cortar(texto, cota)
        partes.append(cabecalho + trecho.rstrip() + '\n')
        sobra -= len(partes[-1])
    return '\n'.join(partes)[:limite]
