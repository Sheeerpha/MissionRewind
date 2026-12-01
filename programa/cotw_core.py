"""Núcleo do "Reset de Missões por Mapa" para theHunter: Call of the Wild.

Tudo o que mexe no arquivo fica aqui; a janela (cotw_app.py) só chama estas
funções. O método é o mesmo do protótipo validado no jogo em 18/11/2026:
remover a entrada do mapa da tabela hash "Campaigns".
"""
import ctypes
import datetime
import errno
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
import time
import zlib
from dataclasses import dataclass, field

import idiomas
import registro
from idiomas import t

NOME_ARQUIVO = 'missions_missiondata_adf'
PASTA_PROGRAMA = 'BKP_Saves_COTW_Mission_Rewind'  # oculta, dentro de Documentos (desde a 1.0)
PASTA_ANTIGA_4 = 'BKP_ResetMissions_Saves_COTW'   # testes da 1.0 (antes do nome Mission Rewind)
PASTA_ANTIGA_3 = '.BKP_ResetMissions_Saves_COTW'  # usada da 0.9.5 à 0.9.9 (com ponto no começo)
PASTAS_SO_RENOMEAR = (PASTA_ANTIGA_4, PASTA_ANTIGA_3)   # mesma estrutura: só troca o nome
PASTA_ANTIGA = 'COTW Reset Missoes - Backups'     # usada nas versões 1.0 e 1.1
PASTA_ANTIGA_2 = 'COTW Reset Missoes'             # usada nas versões 1.2 a 1.5
BACKUPS_MISSOES = 'Backups_MISSIONS'              # backups do arquivo de missões
BACKUPS_SAVE = 'Backups_SAVE'                     # backups da pasta do save inteira
PASTA_ARQUIVOS_SAVE = 'save'                      # dentro de cada backup completo: a cópia da pasta do save
LIMITE_MISSOES = 50   # backups de missões guardados por save (o mais antigo nunca é apagado)
LIMITE_SAVE = 5       # backups do save completo guardados por save
DIAS_PROTECAO_SAVE = 2   # o backup completo protegido (🔒) tem no máximo 2 dias: depois passa para o próximo
DIAS_BACKUP_VELHO = 2    # backup completo com mais de 2 dias: o passo 3 sugere fazer outro

B = 5             # o ADF começa no byte 5 do conteúdo descomprimido
INST = B + 0x68   # instância raiz (MissionManager_1)
ENTRY = 104       # tamanho de cada entrada da tabela Campaigns
NODE = 96         # tamanho de um MissionSaveData_1
CONCLUIDA = 4     # CompletionState de missão concluída
EM_ANDAMENTO = 2  # CompletionState de missão ativa / em andamento
VAZIO = 0xFFFF

MAPAS = {
    0: 'Hirschfelden Hunting Reserve',
    1: 'Layton Lake District',
    2: 'Medved-Taiga National Park',
    3: 'Vurhonga Savanna',
    4: 'Parque Fernando',
    6: 'Yukon Valley',
    8: 'Cuatro Colinas Game Reserve',
    9: 'Silver Ridge Peaks',
    10: 'Te Awaroa National Park',
    11: 'Rancho del Arroyo',
    12: 'Mississippi Acres Preserve',
    13: 'Revontuli Coast',
    14: 'New England Mountains',
    15: 'Layton Lakes Trophy Lodge',
    16: 'Emerald Coast',
    17: 'Sundarpatan Nepal',
    18: 'Salzwiesen Park',
    19: 'Askiy Ridge',
    20: 'Tòrr nan Sithean',
    21: 'Intisuyu',
}

PROCESSOS_DO_JOGO = ('thehuntercotw_f.exe',)


class ErroSave(Exception):
    """Erro com mensagem já pronta para mostrar ao usuário.

    'original' e 'caminho' (opcionais) guardam o erro do Windows e o arquivo/pasta
    envolvidos, para o programa tentar descobrir a causa (somente leitura, em uso...)."""

    def __init__(self, mensagem, original=None, caminho=None):
        super().__init__(mensagem)
        self.original = original
        self.caminho = caminho


def nome_do_mapa(chave):
    if chave in MAPAS:
        return MAPAS[chave]
    return t('mapa_desconhecido', chave=chave)


# ---------------------------------------------------------------------------
# Leitura e escrita do formato
# ---------------------------------------------------------------------------

@dataclass
class InfoMapa:
    chave: int
    nome: str
    total: int
    concluidas: int
    em_andamento: int
    resetado: bool = False  # missões apagadas; o jogo recria ao entrar no mapa


class Tabela:
    """Tabela hash 'Campaigns' (chave int32 = id do mapa -> MissionSaveData)."""

    def __init__(self, raw):
        self.raw = raw
        try:
            self.idx_off = INST + struct.unpack_from('<I', raw, INST + 8)[0]
            self.chain_off = INST + struct.unpack_from('<I', raw, INST + 16)[0]
            self.F = INST + 24
            (self.length, self.first_free, self.pool,
             self.free_cnt, self.size) = struct.unpack_from('<5H', raw, self.F)
        except struct.error:
            raise ErroSave(t('erro_incompleto'))
        # Save que nunca entrou num mapa: tabela vazia (pool 0, size 0). O jogo grava
        # assim; não é corrupção, só não há missões ainda.
        if self.length == 0 or (self.pool == 0 and self.size != 0):
            raise ErroSave(t('erro_tabela', codigo='T1'))
        if (self.idx_off + self.length * 2 > len(raw)
                or self.chain_off + self.pool * ENTRY > len(raw)):
            raise ErroSave(t('erro_tabela', codigo='T2'))

    def key(self, c): return struct.unpack_from('<i', self.raw, self.chain_off + c * ENTRY)[0]
    def nxt(self, c): return struct.unpack_from('<H', self.raw, self.chain_off + c * ENTRY + 4)[0]
    def set_nxt(self, c, v): struct.pack_into('<H', self.raw, self.chain_off + c * ENTRY + 4, v)
    def bucket(self, k): return struct.unpack_from('<H', self.raw, self.idx_off + (k % self.length) * 2)[0]
    def set_bucket(self, k, v): struct.pack_into('<H', self.raw, self.idx_off + (k % self.length) * 2, v)
    def valor(self, c): return self.chain_off + c * ENTRY + 8

    def entradas(self):
        """Lista (chave, índice) de todas as entradas, conferindo a estrutura."""
        out, vistos = [], set()
        for b in range(self.length):
            c = struct.unpack_from('<H', self.raw, self.idx_off + b * 2)[0]
            while c != VAZIO:
                if c >= self.pool or c in vistos:
                    raise ErroSave(t('erro_tabela', codigo='T3'))
                vistos.add(c)
                k = self.key(c)
                if k % self.length != b:
                    raise ErroSave(t('erro_tabela', codigo='T4'))
                out.append((k, c))
                c = self.nxt(c)
        if len(out) != self.size:
            raise ErroSave(t('erro_tabela', codigo='T5'))
        return sorted(out)

    def remover(self, k):
        c = self.bucket(k)
        prev = None
        while c != VAZIO and self.key(c) != k:
            prev, c = c, self.nxt(c)
        if c == VAZIO:
            raise ErroSave(t('erro_mapa_ausente', mapa=nome_do_mapa(k)))
        nx = self.nxt(c)
        if prev is None:
            self.set_bucket(k, nx)
        else:
            self.set_nxt(prev, nx)
        self.set_nxt(c, self.first_free)  # entrada vai para a lista de livres
        self.first_free = c
        self.free_cnt += 1
        self.size -= 1
        struct.pack_into('<5H', self.raw, self.F, self.length, self.first_free,
                         self.pool, self.free_cnt, self.size)

    def posicoes_permitidas(self):
        """Bytes que uma remoção pode alterar (para conferir o resultado)."""
        pos = set(range(self.F, self.F + 10))
        pos.update(range(self.idx_off, self.idx_off + self.length * 2))
        for c in range(self.pool):
            o = self.chain_off + c * ENTRY + 4
            pos.update((o, o + 1))
        return pos


class Save:
    """Um missions_missiondata_adf aberto na memória."""

    def __init__(self, dados):
        self.dados = bytes(dados)
        d = self.dados
        if len(d) < 34 or d[:4] != b'SAVE' or d[16:20] != b'COMP':
            raise ErroSave(t('erro_nao_e_save'))
        try:
            self.raw = bytearray(zlib.decompress(d[32:]))
        except zlib.error:
            raise ErroSave(t('erro_descompactar'))
        t1 = struct.unpack_from('<Q', d, 8)[0]
        t2 = struct.unpack_from('<Q', d, 24)[0]
        if t1 != len(self.raw) or t2 != len(self.raw):
            raise ErroSave(t('erro_tamanho'))
        if self.raw[:5] != b'\x01\x01\x00\x00\x00' or self.raw[5:9] != b' FDA':
            raise ErroSave(t('erro_formato'))
        self.cabecalho = d[:32]
        self.tabela = Tabela(self.raw)
        self.chaves = [k for k, _ in self.tabela.entradas()]

    @classmethod
    def abrir(cls, caminho):
        with open(caminho, 'rb') as f:
            return cls(f.read())

    def mapas(self):
        out = []
        t = self.tabela
        for k, c in t.entradas():
            v = t.valor(c)
            ch_off = struct.unpack_from('<I', self.raw, v + 80)[0]
            n = struct.unpack_from('<Q', self.raw, v + 88)[0]
            concl = andam = 0
            if INST + ch_off + n * NODE <= len(self.raw):
                for i in range(n):
                    estado = self.raw[INST + ch_off + i * NODE + 9]
                    concl += estado == CONCLUIDA
                    andam += estado == EM_ANDAMENTO
            out.append(InfoMapa(k, nome_do_mapa(k), n, concl, andam))
        return out

    def sem_mapas(self, chaves):
        """Devolve (bytes_do_novo_arquivo, raw_esperado) sem os mapas pedidos."""
        raw = bytearray(self.raw)
        t = Tabela(raw)
        for k in chaves:
            t.remover(k)
        return montar_arquivo(self.cabecalho, raw), bytes(raw)


def montar_arquivo(cabecalho, raw):
    cab = bytearray(cabecalho)
    struct.pack_into('<Q', cab, 8, len(raw))
    struct.pack_into('<Q', cab, 24, len(raw))
    return bytes(cab) + zlib.compress(bytes(raw), 1)


def conferir_resultado(original, novo_bytes, raw_esperado, chaves_removidas):
    """Reabre o arquivo gerado e confere tudo. Levanta ErroSave se algo falhar."""
    novo = Save(novo_bytes)
    if bytes(novo.raw) != raw_esperado:
        raise ErroSave(t('erro_conferencia', codigo='C1'))
    esperadas = [k for k in original.chaves if k not in chaves_removidas]
    if novo.chaves != esperadas:
        raise ErroSave(t('erro_conferencia', codigo='C2'))
    if len(novo.raw) != len(original.raw):
        raise ErroSave(t('erro_conferencia', codigo='C3'))
    permitidas = original.tabela.posicoes_permitidas()
    for i, (a, b) in enumerate(zip(original.raw, novo.raw)):
        if a != b and i not in permitidas:
            raise ErroSave(t('erro_conferencia', codigo='C4'))
    if novo.cabecalho[:8] != original.cabecalho[:8] or novo.cabecalho[16:24] != original.cabecalho[16:24]:
        raise ErroSave(t('erro_conferencia', codigo='C5'))
    return novo


# ---------------------------------------------------------------------------
# Pastas: encontrar saves e backups
# ---------------------------------------------------------------------------

@dataclass
class PastaSave:
    pasta: str
    plataforma: str      # 'Steam', 'Epic' ou 'Desconhecida'
    steam_cloud: bool
    ultimo_jogo: datetime.datetime = None  # quando o jogo gravou algo nesse save pela última vez
    origem: str = 'auto'      # 'auto' (achado pelo programa) ou 'manual' (pasta escolhida pela pessoa)

    @property
    def arquivo(self):
        return os.path.join(self.pasta, NOME_ARQUIVO)

    @property
    def id(self):
        return os.path.basename(os.path.normpath(self.pasta))

    def quando_jogado(self):
        if self.ultimo_jogo is None:
            return t('data_desconhecida')
        return t('jogado_em', quando=idiomas.data_hora(self.ultimo_jogo))

    def descricao(self):
        return t('save_descricao', id=self.id, quando=self.quando_jogado(), pasta=self.pasta)

    def nome_curto(self):
        plat = self.plataforma if self.plataforma in ('Steam', 'Epic') else t('plat_outra')
        return t('save_nome_curto', plat=plat, id=self.id, quando=self.quando_jogado())


def _ultimo_jogo(pasta):
    """Data mais recente entre os arquivos do save (sem olhar dentro de 'slots').

    O arquivo de missões fica de fora, porque o próprio reset muda a data dele."""
    try:
        arquivos = [e for e in os.scandir(pasta) if e.is_file()]
        outros = [e for e in arquivos if not e.name.startswith(NOME_ARQUIVO)]
        datas = [e.stat().st_mtime for e in (outros or arquivos)]
        return datetime.datetime.fromtimestamp(max(datas)) if datas else None
    except OSError:
        return None


def _documentos_do_windows():
    """Pasta Documentos de verdade (respeita redirecionamento para o OneDrive)."""
    try:
        class GUID(ctypes.Structure):
            _fields_ = [('a', ctypes.c_uint32), ('b', ctypes.c_uint16),
                        ('c', ctypes.c_uint16), ('d', ctypes.c_ubyte * 8)]
        # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
        g = GUID(0xFDD39AD0, 0x238F, 0x46AF,
                 (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
            valor = p.value
            ctypes.windll.ole32.CoTaskMemFree(p)
            return valor
    except Exception:
        pass
    return None


def pastas_documentos():
    candidatos = [_documentos_do_windows()]
    perfil = os.environ.get('USERPROFILE', os.path.expanduser('~'))
    candidatos += [os.path.join(perfil, 'Documents'), os.path.join(perfil, 'Documentos')]
    for var in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'):
        base = os.environ.get(var)
        if base:
            candidatos += [os.path.join(base, 'Documents'), os.path.join(base, 'Documentos')]
    vistos, out = set(), []
    for c in candidatos:
        if c and os.path.isdir(c):
            chave = os.path.normcase(os.path.realpath(c))
            if chave not in vistos:
                vistos.add(chave)
                out.append(c)
    return out


def descrever_pasta(pasta):
    pid = os.path.basename(os.path.normpath(pasta))
    caminho = pasta.lower()
    steam_cloud = os.path.exists(os.path.join(pasta, 'steam_autocloud.vdf'))
    if steam_cloud or (pid.isdigit() and pid.startswith('7656') and len(pid) == 17):
        plat = 'Steam'
    elif 'epic' in caminho or (len(pid) == 32 and all(ch in '0123456789abcdef' for ch in pid.lower())):
        plat = 'Epic'
    else:
        plat = 'Desconhecida'
    return PastaSave(pasta, plat, steam_cloud, _ultimo_jogo(pasta))


def encontrar_saves(documentos=None):
    """Procura missions_missiondata_adf dentro de Documentos\\Avalanche Studios.

    Ignora as pastas 'slots' (cópias de segurança feitas pelo próprio jogo).
    Devolve do save jogado mais recentemente para o mais antigo."""
    achados, vistos = [], set()
    for doc in (documentos if documentos is not None else pastas_documentos()):
        raiz = os.path.join(doc, 'Avalanche Studios')
        if not os.path.isdir(raiz):
            continue
        for pasta, subpastas, arquivos in os.walk(raiz):
            subpastas[:] = [s for s in subpastas if s.lower() != 'slots'
                            and not any(suf in s for suf in ('.restaurando_tmp', '.anterior_tmp'))]
            if NOME_ARQUIVO in arquivos:
                chave = os.path.normcase(os.path.realpath(pasta))
                if chave not in vistos:
                    vistos.add(chave)
                    achados.append(descrever_pasta(pasta))
    antigo = datetime.datetime.min
    return sorted(achados, key=lambda s: s.ultimo_jogo or antigo, reverse=True)


def procurar_saves_dentro(pasta, profundidade=7, limite_pastas=20000):
    """Saves dentro de uma pasta escolhida pela pessoa (ex.: 'Avalanche Studios' ou Documentos).

    Ignora 'slots' e as sobras temporárias; para de procurar fundo demais ou em pastas enormes."""
    achados, vistas = [], 0
    base = os.path.normpath(pasta)
    nivel_base = base.count(os.sep)
    for atual, subpastas, arquivos in os.walk(base):
        vistas += 1
        if vistas > limite_pastas:
            break
        subpastas[:] = [s for s in subpastas if s.lower() != 'slots' and not s.startswith('$')
                        and not any(suf in s for suf in ('.restaurando_tmp', '.anterior_tmp'))
                        and PASTA_PROGRAMA not in s and 'BKP_ResetMissions_Saves_COTW' not in s
                        and 'COTW Reset Missoes' not in s]
        if atual.count(os.sep) - nivel_base >= profundidade:
            subpastas[:] = []
        if NOME_ARQUIVO in arquivos and os.path.basename(atual).lower() != 'slots':
            achados.append(descrever_pasta(atual))
    antigo = datetime.datetime.min
    return sorted(achados, key=lambda s: s.ultimo_jogo or antigo, reverse=True)


# ---------------------------------------------------------------------------
# Pasta do programa (oculta) e backups
#
#   Documentos\BKP_Saves_COTW_Mission_Rewind\   (oculta; antes BKP_ResetMissions_Saves_COTW, com ponto até a 0.9.9)
#     LEIA-ME.txt  (ou README.txt / LEEME.txt, no idioma de quem criou a pasta)
#     Steam - 76561190000000000\              (número da conta, só de exemplo)
#       Backups_MISSIONS\                      (até 50; o mais antigo é protegido)
#         2026-11-18 21-34-36 - Antes de resetar Intisuyu\
#           missions_missiondata_adf
#           info.json
#       Backups_SAVE\                          (até 5; o mais antigo é protegido)
#         COMO RESTAURAR MANUALMENTE.txt
#         2026-11-19 10-00-00 - Backup feito por você\
#           save\                              (cópia da pasta inteira do save)
#           info.json
#       mapas_resetados.json
# ---------------------------------------------------------------------------

NOMES_LEIA_ME = ('LEIA-ME.txt', 'README.txt', 'LEEME.txt')


def pasta_do_programa_padrao():
    docs = pastas_documentos()
    base = docs[0] if docs else os.path.expanduser('~')
    return os.path.join(base, PASTA_PROGRAMA)


def _ocultar(pasta):
    try:
        FILE_ATTRIBUTE_HIDDEN = 0x2
        atual = ctypes.windll.kernel32.GetFileAttributesW(pasta)
        if atual != -1 and atual != 0xFFFFFFFF and not atual & FILE_ATTRIBUTE_HIDDEN:
            ctypes.windll.kernel32.SetFileAttributesW(pasta, atual | FILE_ATTRIBUTE_HIDDEN)
    except Exception:
        pass


def preparar_pasta_do_programa(raiz):
    """Cria a pasta (oculta) com o LEIA-ME. Levanta OSError se o Windows bloquear."""
    os.makedirs(raiz, exist_ok=True)
    _ocultar(raiz)
    if not any(os.path.exists(os.path.join(raiz, n)) for n in NOMES_LEIA_ME):
        with open(os.path.join(raiz, t('nome_leia_me')), 'w', encoding='utf-8') as f:
            f.write(t('leia_me_pasta'))


def testar_gravacao(raiz):
    """Testa se o programa consegue gravar na pasta Documentos.

    Devolve None se der certo, ou o erro (OSError) se o Windows bloquear."""
    teste = os.path.join(raiz, '.teste_de_gravacao')
    try:
        preparar_pasta_do_programa(raiz)
        with open(teste, 'wb') as f:
            f.write(b'ok')
        os.remove(teste)
        return None
    except OSError as e:
        return e


def pasta_do_save_no_programa(save, raiz):
    """Pasta deste save dentro da pasta do programa (ex.: 'Steam - 7656...')."""
    if os.path.isdir(raiz):
        for nome in os.listdir(raiz):
            if (nome == save.id or nome.endswith(' - ' + save.id)) and os.path.isdir(os.path.join(raiz, nome)):
                return os.path.join(raiz, nome)
    return os.path.join(raiz, f'{save.plataforma} - {save.id}')


def pasta_backups_do_save(save, raiz):
    """Backups do arquivo de missões."""
    return os.path.join(pasta_do_save_no_programa(save, raiz), BACKUPS_MISSOES)


_pasta_backups_do_save = pasta_backups_do_save


def pasta_backups_save_completo(save, raiz):
    """Backups da pasta inteira do save."""
    return os.path.join(pasta_do_save_no_programa(save, raiz), BACKUPS_SAVE)


# ---------------------------------------------------------------------------
# Operações de arquivo "resistentes"
#
# No Windows, apagar ou renomear pode falhar com "Acesso negado" (WinError 5) por
# dois motivos comuns: (1) arquivo ou pasta marcado como SOMENTE LEITURA (a cópia
# copia essa marcação); (2) outro programa (OneDrive, Steam, antivírus, Explorer)
# segurando o arquivo por alguns instantes. Por isso: tirar o somente leitura e
# tentar de novo algumas vezes antes de desistir.
# ---------------------------------------------------------------------------

TENTATIVAS = 5        # quantas vezes tentar de novo em caso de "Acesso negado"
ESPERA = 1.0          # segundos entre as tentativas (~5 s no total)


class FalhasNaLimpeza(list):
    """Lista de (pasta, erro) que não puderam ser apagadas."""


def tirar_somente_leitura(caminho):
    """Tira a marcação "somente leitura" de um arquivo ou pasta (o conteúdo não muda)."""
    try:
        atual = os.stat(caminho, follow_symlinks=False).st_mode
        os.chmod(caminho, atual | stat.S_IWRITE)
        return True
    except OSError:
        return False


def tirar_somente_leitura_de_tudo(pasta):
    """Tira o somente leitura da pasta e de tudo o que há dentro dela. Devolve quantos itens mudaram."""
    mudou = 0
    if not os.path.exists(pasta):
        return 0
    for atual, subpastas, arquivos in os.walk(pasta):
        for nome in [atual] + [os.path.join(atual, a) for a in arquivos + subpastas]:
            if eh_somente_leitura(nome) and tirar_somente_leitura(nome):
                mudou += 1
    return mudou


def eh_somente_leitura(caminho):
    try:
        st = os.stat(caminho, follow_symlinks=False)
    except OSError:
        return False
    atributos = getattr(st, 'st_file_attributes', 0)
    if atributos:
        return bool(atributos & stat.FILE_ATTRIBUTE_READONLY)
    return not st.st_mode & stat.S_IWRITE


def _eh_acesso_negado(erro):
    # WinError 5 (acesso negado) e 32 (arquivo em uso) viram PermissionError no Python
    return isinstance(erro, PermissionError) or getattr(erro, 'winerror', None) in (5, 32)


def com_tentativas(funcao, *args, **kwargs):
    """Executa 'funcao'; em "Acesso negado", espera um pouco e tenta de novo (TENTATIVAS vezes)."""
    for n in range(TENTATIVAS):
        try:
            return funcao(*args, **kwargs)
        except OSError as e:
            if not _eh_acesso_negado(e) or n == TENTATIVAS - 1:
                raise
            registro.log(f'Acesso negado em {funcao.__name__} (tentativa {n + 1}/{TENTATIVAS}): {e}', 'AVISO')
            time.sleep(ESPERA)


def _ao_falhar_remocao(funcao, caminho, erro):
    """Usado pelo shutil.rmtree: se não deu para apagar, tira o somente leitura
    (do item e da pasta onde ele está) e tenta de novo."""
    if isinstance(erro, tuple):           # formato do 'onerror' (Python antigo)
        erro = erro[1]
    if not _eh_acesso_negado(erro):
        raise erro
    tirar_somente_leitura(caminho)
    tirar_somente_leitura(os.path.dirname(caminho))
    funcao(caminho)


def _rmtree(pasta):
    if sys.version_info >= (3, 12):
        shutil.rmtree(pasta, onexc=_ao_falhar_remocao)
    else:
        shutil.rmtree(pasta, onerror=_ao_falhar_remocao)


def apagar_pasta(pasta):
    """Apaga uma pasta inteira, mesmo com itens somente leitura, tentando de novo se algo a segurar."""
    if not os.path.exists(pasta):
        return
    tirar_somente_leitura_de_tudo(pasta)
    com_tentativas(_rmtree, pasta)


def renomear(origem, destino):
    """Renomeia (ou move, no mesmo disco), tentando de novo se algo estiver segurando."""
    com_tentativas(os.rename, origem, destino)


def _limpar_backups(lista, limite, manter=()):
    """Apaga os backups mais antigos além do limite. O mais antigo de todos nunca é
    apagado (é o único com o estado de antes de tudo). 'manter': pastas que não podem sair.

    Devolve as falhas (pasta, erro): elas são registradas no log e o programa avisa,
    em vez de falhar em silêncio."""
    falhas = FalhasNaLimpeza()
    if len(lista) <= limite:
        return falhas
    do_mais_antigo = sorted(lista, key=lambda b: b.quando)
    candidatos = [b for b in do_mais_antigo[1:] if b.pasta not in manter]
    sobra = len(lista)
    while sobra > limite and candidatos:
        b = candidatos.pop(0)
        try:
            apagar_pasta(b.pasta)
            registro.log(f'Backup antigo apagado (limite {limite}): {b.pasta}')
            sobra -= 1
        except OSError as e:
            falhas.append((b.pasta, e))
            registro.log(f'Não foi possível apagar o backup antigo {b.pasta}: {e!r}', 'ERRO')
    return falhas


def _nome_de_pasta_seguro(texto, limite=70):
    # O Windows não aceita pontos/espaços no fim do nome; por isso '…' e não '...'.
    texto = ''.join('-' if ch in '<>:"/\\|?*' else ch for ch in texto).strip(' .')
    return texto if len(texto) <= limite else texto[:limite - 1].rstrip(' .,') + '…'


def titulo_do_backup(tipo, chaves=(), origem=None, n=None):
    """Motivo do backup, no idioma atual."""
    if tipo == 'reset':
        return t('titulo_reset', nomes=', '.join(nome_do_mapa(k) for k in chaves))
    if tipo == 'voltar' and chaves:
        if n == 0:
            return t('titulo_recomecar', mapa=nome_do_mapa(chaves[0]))
        return t('titulo_voltar', mapa=nome_do_mapa(chaves[0]), n=n or '?')
    if tipo == 'avancar' and chaves:
        return t('titulo_avancar', mapa=nome_do_mapa(chaves[0]), n=n or '?')
    if tipo == 'restauracao' and origem is not None:
        return t('titulo_restauracao', quando=idiomas.data_hora(origem))
    return t('titulo_backup')


@dataclass
class Backup:
    pasta: str
    quando: datetime.datetime
    titulo_salvo: str         # texto gravado no info.json (usado para backups antigos)
    mapas: list               # resumo dos mapas no momento do backup (pode estar vazio)
    tipo: str = None          # 'reset' ou 'restauracao' (backups da v1.4 em diante)
    chaves: tuple = field(default_factory=tuple)
    origem: datetime.datetime = None  # para 'restauracao': de quando era o backup restaurado
    protegido: bool = False           # o mais antigo: nunca é apagado pela limpeza automática
    falhas_limpeza: list = field(default_factory=list)  # backups antigos que não puderam ser apagados
    n: int = None                     # para 'voltar': quantas missões da história foram voltadas

    @property
    def titulo(self):
        """Motivo no idioma atual (backups antigos mostram o texto que foi gravado)."""
        if self.tipo in ('reset', 'restauracao', 'voltar', 'avancar'):
            return titulo_do_backup(self.tipo, self.chaves, self.origem, self.n)
        return self.titulo_salvo

    @property
    def arquivo(self):
        return os.path.join(self.pasta, NOME_ARQUIVO)

    def descricao(self):
        return f'{idiomas.data_hora(self.quando, segundos=True)} - {self.titulo}'


def fazer_backup(save, raiz, tipo, chaves=(), origem=None, manter=(), n=None):
    preparar_pasta_do_programa(raiz)
    destino_base = _pasta_backups_do_save(save, raiz)
    agora = datetime.datetime.now()
    titulo = titulo_do_backup(tipo, chaves, origem, n)
    nome = _nome_de_pasta_seguro(f'{agora:%Y-%m-%d %H-%M-%S} - {titulo}')
    destino = os.path.join(destino_base, nome)
    repetido = 2  # contador de nome repetido (não confundir com o parâmetro n)
    while os.path.exists(destino):
        destino = os.path.join(destino_base, f'{nome} ({repetido})')
        repetido += 1
    os.makedirs(destino)
    with open(save.arquivo, 'rb') as f:
        original = f.read()
    shutil.copy2(save.arquivo, os.path.join(destino, NOME_ARQUIVO))
    tirar_somente_leitura(os.path.join(destino, NOME_ARQUIVO))  # a cópia herda a marcação
    with open(os.path.join(destino, NOME_ARQUIVO), 'rb') as f:
        if f.read() != original:
            raise ErroSave(t('erro_backup_diferente'))
    try:
        mapas = [vars(m) for m in Save(original).mapas()]
    except ErroSave:
        mapas = []
    info = {'criado_em': agora.isoformat(timespec='seconds'), 'titulo': titulo, 'tipo': tipo,
            'chaves': list(chaves), 'origem': origem.isoformat(timespec='seconds') if origem else None,
            'pasta_do_save': save.pasta, 'mapas': mapas, 'n': n}
    with open(os.path.join(destino, 'info.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    registro.log(f'Backup de missões criado: {destino}')
    falhas = _limpar_backups(listar_backups(save, raiz), LIMITE_MISSOES, manter=manter)
    return Backup(destino, agora, titulo, mapas, tipo, tuple(chaves), origem, falhas_limpeza=falhas, n=n)


def listar_backups(save, raiz):
    base = _pasta_backups_do_save(save, raiz)
    out = []
    if not os.path.isdir(base):
        return out
    for nome in os.listdir(base):
        pasta = os.path.join(base, nome)
        if not os.path.isfile(os.path.join(pasta, NOME_ARQUIVO)):
            continue
        quando, titulo, mapas, tipo, chaves, origem, n = None, t('titulo_backup'), [], None, (), None, None
        try:
            with open(os.path.join(pasta, 'info.json'), encoding='utf-8') as f:
                info = json.load(f)
            quando = datetime.datetime.fromisoformat(info['criado_em'])
            titulo = info.get('titulo') or info.get('motivo', titulo)
            titulo = titulo[:1].upper() + titulo[1:]
            mapas = info.get('mapas') or []
            tipo = info.get('tipo')
            chaves = tuple(int(k) for k in info.get('chaves') or ())
            if info.get('origem'):
                origem = datetime.datetime.fromisoformat(info['origem'])
            n = info.get('n')
            if tipo is None:
                tipo, chaves, origem = _entender_titulo_antigo(titulo)
        except Exception:
            pass
        if quando is None:
            quando = datetime.datetime.fromtimestamp(os.path.getmtime(pasta))
        out.append(Backup(pasta, quando, titulo, mapas, tipo, chaves, origem, n=n))
    out.sort(key=lambda b: b.quando, reverse=True)
    if out:
        out[-1].protegido = True
    return out


def _entender_titulo_antigo(titulo):
    """Backups das versões até a 1.3 só gravaram o texto em português. Tenta descobrir
    o tipo a partir dele, para que o motivo também apareça traduzido."""
    if titulo.startswith('Antes de resetar '):
        por_nome = {v: k for k, v in MAPAS.items()}
        nomes = titulo[len('Antes de resetar '):].split(', ')
        if all(n in por_nome for n in nomes):
            return 'reset', tuple(por_nome[n] for n in nomes), None
    if titulo.startswith('Antes de restaurar o backup de '):
        resto = titulo[len('Antes de restaurar o backup de '):]
        for formato in ('%d-%m-%Y %H-%M', '%d/%m/%Y %H:%M:%S'):
            try:
                return 'restauracao', (), datetime.datetime.strptime(resto, formato)
            except ValueError:
                pass
    return None, (), None


def mapas_do_backup(backup):
    """Lê o próprio arquivo do backup e devolve os mapas (InfoMapa)."""
    return Save.abrir(backup.arquivo).mapas()


def _modernizar_backup_antigo(pasta, nome):
    """Arruma o info.json de um backup da v1.0/1.1 e devolve o nome novo da pasta."""
    import re
    arq = os.path.join(pasta, 'info.json')
    try:
        with open(arq, encoding='utf-8') as f:
            info = json.load(f)
        if 'titulo' in info:
            return nome
        titulo = re.sub(r' \(provável, chave \d+\)', '', info.get('motivo', 'Backup'))
        titulo = titulo.replace('antes de resetar: ', 'antes de resetar ')
        titulo = titulo[:1].upper() + titulo[1:]
        quando = datetime.datetime.fromisoformat(info['criado_em'])
        info['titulo'] = titulo
        with open(arq, 'w', encoding='utf-8') as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
        return _nome_de_pasta_seguro(f'{quando:%Y-%m-%d %H-%M-%S} - {titulo}')
    except Exception:
        return nome


def _mover_conteudo(origem, destino):
    """Move o que está em 'origem' para 'destino' (sem sobrescrever nada) e apaga 'origem' se esvaziar."""
    os.makedirs(destino, exist_ok=True)
    for item in os.listdir(origem):
        d = os.path.join(destino, item)
        if not os.path.exists(d):
            shutil.move(os.path.join(origem, item), d)
    if not os.listdir(origem):
        os.rmdir(origem)


def _juntar_pastas(origem, destino):
    """Junta 'origem' dentro de 'destino', descendo nas subpastas, sem sobrescrever nenhum arquivo.

    Arquivo repetido fica só no destino (o da origem é apagado só se for um texto de instruções,
    que o programa recria). Pastas que esvaziam são apagadas."""
    os.makedirs(destino, exist_ok=True)
    for item in os.listdir(origem):
        o, d = os.path.join(origem, item), os.path.join(destino, item)
        if not os.path.exists(d):
            shutil.move(o, d)
        elif os.path.isdir(o) and os.path.isdir(d):
            _juntar_pastas(o, d)
        elif item in NOMES_LEIA_ME or item in NOMES_INSTRUCOES:
            tirar_somente_leitura(o)
            os.remove(o)
    if not os.listdir(origem):
        os.rmdir(origem)


def migrar_pasta_antiga(raiz, documentos=None):
    """Traz os backups das versões antigas para a pasta atual. Erros são ignorados
    (os backups antigos continuam onde estão e a migração tenta de novo na próxima vez).

    v1.0/1.1: Documentos\\COTW Reset Missoes - Backups\\<id>\\<backup>
    v1.2-1.5: Documentos\\COTW Reset Missoes\\<Plataforma - id>\\Backups\\<backup>
    0.9.5-0.9.9: Documentos\\.BKP_ResetMissions_Saves_COTW\\...   (mesma estrutura, nome com ponto)
    testes 1.0:  Documentos\\BKP_ResetMissions_Saves_COTW\\...    (mesma estrutura)
    atual:    Documentos\\BKP_Saves_COTW_Mission_Rewind\\<Plataforma - id>\\Backups_MISSIONS\\<backup>"""
    for doc in (documentos if documentos is not None else pastas_documentos()):
        for nome_antigo in PASTAS_SO_RENOMEAR:
            antiga3 = os.path.join(doc, nome_antigo)
            if not os.path.isdir(antiga3) or os.path.normcase(antiga3) == os.path.normcase(raiz):
                continue
            try:
                if not os.path.exists(raiz):
                    os.rename(antiga3, raiz)        # caso comum: só troca o nome (continua oculta)
                    _ocultar(raiz)
                else:
                    _juntar_pastas(antiga3, raiz)   # as duas existem: junta sem sobrescrever nada
                registro.log(f'Pasta de backups renomeada: {antiga3} -> {raiz}')
            except OSError as e:
                registro.log_erro('Não consegui renomear a pasta de backups antiga (tento de novo depois)', e)

        antiga = os.path.join(doc, PASTA_ANTIGA)
        if os.path.isdir(antiga):
            try:
                preparar_pasta_do_programa(raiz)
                for sid in os.listdir(antiga):
                    origem = os.path.join(antiga, sid)
                    if not os.path.isdir(origem):
                        continue
                    falso = descrever_pasta(os.path.join(doc, sid))  # só para nome/plataforma
                    destino_save = pasta_do_save_no_programa(falso, raiz)
                    destino_bk = os.path.join(destino_save, BACKUPS_MISSOES)
                    os.makedirs(destino_bk, exist_ok=True)
                    for item in os.listdir(origem):
                        o = os.path.join(origem, item)
                        if item == 'mapas_resetados.json':
                            d = os.path.join(destino_save, item)
                        else:
                            d = os.path.join(destino_bk, _modernizar_backup_antigo(o, item))
                        if not os.path.exists(d):
                            shutil.move(o, d)
                    if not os.listdir(origem):
                        os.rmdir(origem)
                if not os.listdir(antiga):
                    os.rmdir(antiga)
            except OSError:
                pass

        antiga2 = os.path.join(doc, PASTA_ANTIGA_2)
        if os.path.isdir(antiga2) and os.path.normcase(antiga2) != os.path.normcase(raiz):
            try:
                preparar_pasta_do_programa(raiz)
                for nome in os.listdir(antiga2):
                    o = os.path.join(antiga2, nome)
                    if nome in NOMES_LEIA_ME:
                        os.remove(o)  # a pasta nova já tem o seu
                        continue
                    if not os.path.isdir(o):
                        continue
                    destino_save = os.path.join(raiz, nome)
                    velhos = os.path.join(o, 'Backups')
                    if os.path.isdir(velhos):
                        _mover_conteudo(velhos, os.path.join(destino_save, BACKUPS_MISSOES))
                    _mover_conteudo(o, destino_save)
                if not os.listdir(antiga2):
                    os.rmdir(antiga2)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Backup do save completo (a pasta inteira do save, com os 'slots')
# ---------------------------------------------------------------------------

NOMES_INSTRUCOES = ('COMO RESTAURAR MANUALMENTE.txt', 'HOW TO RESTORE MANUALLY.txt',
                    'CÓMO RESTAURAR MANUALMENTE.txt')


def titulo_do_backup_save(tipo, origem=None):
    if tipo == 'antes_restaurar' and origem is not None:
        return t('titulo_save_antes_restaurar', quando=idiomas.data_hora(origem))
    if tipo == 'sobra':
        return t('titulo_save_sobra')
    return t('titulo_save_manual')


@dataclass
class BackupSave:
    pasta: str
    quando: datetime.datetime
    tipo: str = 'manual'              # 'manual' (botão), 'antes_restaurar' ou 'sobra'
    origem: datetime.datetime = None  # para 'antes_restaurar': de quando era o backup restaurado
    tamanho: int = 0                  # bytes
    arquivos: int = 0
    protegido: bool = False
    falhas_limpeza: list = field(default_factory=list)  # backups antigos que não puderam ser apagados
    sobra_nao_apagada: str = None     # pasta temporária que ficou para trás (é guardada na próxima vez)

    apelido: str = ''                 # nome opcional dado pelo usuário (ex.: "antes do DLC")

    @property
    def titulo(self):
        base = titulo_do_backup_save(self.tipo, self.origem)
        return f'{base}  —  "{self.apelido}"' if self.apelido else base

    @property
    def pasta_arquivos(self):
        return os.path.join(self.pasta, PASTA_ARQUIVOS_SAVE)


def _arquivos_da_pasta(pasta):
    """{caminho relativo: caminho completo} de todos os arquivos (inclui subpastas como 'slots')."""
    out = {}
    for atual, _, arquivos in os.walk(pasta):
        for a in arquivos:
            if a.endswith('.tmp_reset_missoes'):
                continue
            completo = os.path.join(atual, a)
            out[os.path.relpath(completo, pasta)] = completo
    return out


def _conferir_copia(origem, destino):
    """Confere, arquivo por arquivo e byte a byte, que 'destino' é igual a 'origem'."""
    a, b = _arquivos_da_pasta(origem), _arquivos_da_pasta(destino)
    if set(a) != set(b):
        raise ErroSave(t('erro_copia_save'))
    for rel, caminho in a.items():
        with open(caminho, 'rb') as f1, open(b[rel], 'rb') as f2:
            if f1.read() != f2.read():
                raise ErroSave(t('erro_copia_save'))


def _copiar_pasta(origem, destino):
    shutil.copytree(origem, destino, ignore=shutil.ignore_patterns('*.tmp_reset_missoes'))
    # a cópia herda o "somente leitura"; sem tirar, essa pasta não poderia ser apagada depois
    tirar_somente_leitura_de_tudo(destino)
    _conferir_copia(origem, destino)


def _apagar_sem_erro(pasta):
    """Tenta apagar; se não der, só registra no log (usado em limpezas que não podem atrapalhar)."""
    try:
        apagar_pasta(pasta)
        return True
    except OSError as e:
        registro.log(f'Não foi possível apagar {pasta}: {e!r}', 'AVISO')
        return False


def _escrever_instrucoes(base, save):
    if not any(os.path.exists(os.path.join(base, n)) for n in NOMES_INSTRUCOES):
        with open(os.path.join(base, t('nome_instrucoes_save')), 'w', encoding='utf-8') as f:
            f.write(t('instrucoes_save', pasta_jogo=save.pasta, subpasta=PASTA_ARQUIVOS_SAVE))


def fazer_backup_save_completo(save, raiz, tipo='manual', origem=None, manter=(), apelido=''):
    """Copia a pasta inteira do save (com os 'slots') para Backups_SAVE e confere a cópia."""
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    preparar_pasta_do_programa(raiz)
    base = pasta_backups_save_completo(save, raiz)
    os.makedirs(base, exist_ok=True)
    _escrever_instrucoes(base, save)
    agora = datetime.datetime.now()
    nome = _nome_de_pasta_seguro(f'{agora:%Y-%m-%d %H-%M-%S} - {titulo_do_backup_save(tipo, origem)}')
    destino = os.path.join(base, nome)
    n = 2
    while os.path.exists(destino):
        destino = os.path.join(base, f'{nome} ({n})')
        n += 1
    os.makedirs(destino)
    try:
        _copiar_pasta(save.pasta, os.path.join(destino, PASTA_ARQUIVOS_SAVE))
    except Exception as e:
        registro.log_erro(f'Falha ao copiar o save para o backup {destino}', e)
        _apagar_sem_erro(destino)  # não deixa backup pela metade
        raise
    arquivos = _arquivos_da_pasta(os.path.join(destino, PASTA_ARQUIVOS_SAVE))
    tamanho = sum(os.path.getsize(c) for c in arquivos.values())
    info = {'criado_em': agora.isoformat(timespec='seconds'), 'tipo': tipo,
            'origem': origem.isoformat(timespec='seconds') if origem else None,
            'pasta_do_save': save.pasta, 'tamanho': tamanho, 'arquivos': len(arquivos),
            'apelido': (apelido or '').strip()[:60]}
    with open(os.path.join(destino, 'info.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    registro.log(f'Backup do save completo criado: {destino} ({len(arquivos)} arquivos)')
    if tipo == 'manual':
        registrar_historico(save, raiz, 'backup_save')
    falhas = _renovar_protegido_save(listar_backups_save(save, raiz), manter=manter)
    falhas += _limpar_backups(listar_backups_save(save, raiz), LIMITE_SAVE, manter=manter)
    return BackupSave(destino, agora, tipo, origem, tamanho, len(arquivos), falhas_limpeza=falhas,
                      apelido=info['apelido'])


def _renovar_protegido_save(lista, manter=(), agora=None):
    """Backups do save completo: o mais antigo (🔒) pode ter no máximo DIAS_PROTECAO_SAVE dias.
    Passou disso, ele é apagado e a proteção passa para o próximo mais antigo.
    Segurança: o backup mais novo nunca é apagado (nunca fica sem nenhum backup completo),
    nem um que está em 'manter' (por exemplo, o que está sendo restaurado)."""
    falhas = FalhasNaLimpeza()
    agora = agora or datetime.datetime.now()
    limite = agora - datetime.timedelta(days=DIAS_PROTECAO_SAVE)
    ordem = sorted(lista, key=lambda b: b.quando)
    while len(ordem) > 1 and ordem[0].quando < limite and ordem[0].pasta not in manter:
        b = ordem.pop(0)
        try:
            apagar_pasta(b.pasta)
            registro.log(f'Backup completo com mais de {DIAS_PROTECAO_SAVE} dias apagado '
                         f'(a proteção passou para o próximo): {b.pasta}')
        except OSError as e:
            falhas.append((b.pasta, e))
            registro.log(f'Não foi possível apagar o backup completo antigo {b.pasta}: {e!r}', 'ERRO')
            break
    return falhas

def listar_backups_save(save, raiz):
    base = pasta_backups_save_completo(save, raiz)
    out = []
    if not os.path.isdir(base):
        return out
    for nome in os.listdir(base):
        pasta = os.path.join(base, nome)
        if not os.path.isdir(os.path.join(pasta, PASTA_ARQUIVOS_SAVE)):
            continue
        b = BackupSave(pasta, None)
        try:
            with open(os.path.join(pasta, 'info.json'), encoding='utf-8') as f:
                info = json.load(f)
            b.quando = datetime.datetime.fromisoformat(info['criado_em'])
            b.tipo = info.get('tipo') or 'manual'
            if info.get('origem'):
                b.origem = datetime.datetime.fromisoformat(info['origem'])
            b.tamanho = int(info.get('tamanho') or 0)
            b.arquivos = int(info.get('arquivos') or 0)
            b.apelido = str(info.get('apelido') or '')
        except Exception:
            pass
        if b.quando is None:
            b.quando = datetime.datetime.fromtimestamp(os.path.getmtime(pasta))
        out.append(b)
    out.sort(key=lambda x: x.quando, reverse=True)
    if out:
        out[-1].protegido = True
    return out


def tem_backup_save(save, raiz):
    return bool(listar_backups_save(save, raiz))


SUFIXOS_TMP = ('.restaurando_tmp', '.anterior_tmp')


def sobras_de_restauracao(save):
    """Pastas temporárias de restaurações anteriores que ficaram ao lado do save
    (ex.: '7656...anterior_tmp' ou '7656...anterior_tmp_20261120-153012')."""
    alvo = os.path.normpath(save.pasta)
    pai, nome = os.path.dirname(alvo), os.path.basename(alvo)
    try:
        itens = os.listdir(pai)
    except OSError:
        return []
    return sorted(os.path.join(pai, n) for n in itens
                  if any(n.startswith(nome + suf) for suf in SUFIXOS_TMP) and os.path.isdir(os.path.join(pai, n)))


def _guardar_sobra_como_backup(save, raiz, sobra):
    """Uma sobra '.anterior_tmp' pode ser o único lugar com o save antigo do usuário:
    em vez de apagar, ela vira um backup completo em Backups_SAVE."""
    base = pasta_backups_save_completo(save, raiz)
    os.makedirs(base, exist_ok=True)
    quando = datetime.datetime.fromtimestamp(os.path.getmtime(sobra))
    nome = _nome_de_pasta_seguro(f'{quando:%Y-%m-%d %H-%M-%S} - {titulo_do_backup_save("sobra")}')
    destino = os.path.join(base, nome)
    n = 2
    while os.path.exists(destino):
        destino = os.path.join(base, f'{nome} ({n})')
        n += 1
    os.makedirs(destino)
    copiada_sem_apagar = False
    try:
        renomear(sobra, os.path.join(destino, PASTA_ARQUIVOS_SAVE))   # mesmo disco: só muda de lugar
    except OSError as e:
        registro.log(f'Não deu para mover a sobra {sobra} ({e!r}); copiando.', 'AVISO')
        try:
            _copiar_pasta(sobra, os.path.join(destino, PASTA_ARQUIVOS_SAVE))
        except Exception:
            _apagar_sem_erro(destino)
            raise
        copiada_sem_apagar = not _apagar_sem_erro(sobra)
    arquivos = _arquivos_da_pasta(os.path.join(destino, PASTA_ARQUIVOS_SAVE))
    info = {'criado_em': quando.isoformat(timespec='seconds'), 'tipo': 'sobra', 'origem': None,
            'pasta_do_save': save.pasta, 'sobra_original': sobra,
            'tamanho': sum(os.path.getsize(c) for c in arquivos.values()), 'arquivos': len(arquivos)}
    with open(os.path.join(destino, 'info.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    return destino, copiada_sem_apagar


@dataclass
class ResultadoSobra:
    caminho: str
    situacao: str          # 'guardada' (virou backup), 'apagada', 'copiada' (guardada, mas não apagada), 'falhou'
    detalhe: object = None


def recolher_sobras(save, raiz):
    """Resolve as sobras de restaurações anteriores sem nunca perder dados:
    - '.restaurando_tmp': é só uma cópia de um backup que continua existindo -> pode apagar;
    - '.anterior_tmp': pode conter o save antigo -> é guardada como backup em Backups_SAVE.
    Nada aqui bloqueia o programa: o que não der certo vira aviso e fica no log."""
    resultados = []
    for sobra in sobras_de_restauracao(save):
        try:
            if '.restaurando_tmp' in os.path.basename(sobra):
                apagar_pasta(sobra)
                resultados.append(ResultadoSobra(sobra, 'apagada'))
            else:
                destino, copiada = _guardar_sobra_como_backup(save, raiz, sobra)
                resultados.append(ResultadoSobra(sobra, 'copiada' if copiada else 'guardada', destino))
        except Exception as e:
            resultados.append(ResultadoSobra(sobra, 'falhou', e))
        r = resultados[-1]
        detalhe = repr(r.detalhe) if r.detalhe else ''
        registro.log(f'Sobra de restauração {r.caminho}: {r.situacao} {detalhe}',
                     'ERRO' if r.situacao == 'falhou' else 'INFO')
    return resultados


def limpar_excesso_de_backups(save, raiz):
    """Aplica os limites de backups (útil ao abrir o programa). Devolve as falhas."""
    falhas = FalhasNaLimpeza()
    falhas += _limpar_backups(listar_backups(save, raiz), LIMITE_MISSOES)
    falhas += _renovar_protegido_save(listar_backups_save(save, raiz))
    falhas += _limpar_backups(listar_backups_save(save, raiz), LIMITE_SAVE)
    return falhas


def tamanho_dos_backups(save, raiz):
    """Espaço usado por todos os backups deste save (missões + save completo), em bytes."""
    total = 0
    for atual, _, arquivos in os.walk(pasta_do_save_no_programa(save, raiz)):
        for a in arquivos:
            try:
                total += os.path.getsize(os.path.join(atual, a))
            except OSError:
                pass
    return total


def restaurar_save_completo(save, backup, raiz):
    """Devolve a pasta inteira do save a partir de um backup completo.

    Antes, guarda o save atual num backup completo novo. A troca é feita assim:
    1) copia o backup para uma pasta temporária ao lado do save e confere;
    2) renomeia o save atual para '.anterior_tmp_<data>' e a cópia para o nome do save;
    3) confere de novo e só então apaga o '.anterior_tmp_<data>'.
    Se algo falhar no meio, o save volta exatamente como estava.
    Os nomes temporários são únicos (data e hora), para que uma sobra nunca trave a próxima vez."""
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    if not os.path.isdir(backup.pasta_arquivos):
        raise ErroSave(t('erro_backup_save_invalido'))
    arquivo_missoes = os.path.join(backup.pasta_arquivos, NOME_ARQUIVO)
    if os.path.isfile(arquivo_missoes):
        Save.abrir(arquivo_missoes)  # garante que o arquivo de missões do backup é válido
    registro.log(f'Restaurar save completo: {save.pasta} <- {backup.pasta}')
    recolher_sobras(save, raiz)      # não bloqueia: só arruma o que der
    antes = fazer_backup_save_completo(save, raiz, 'antes_restaurar', origem=backup.quando,
                                       manter=(backup.pasta,))
    alvo = os.path.normpath(save.pasta)
    marca = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    novo = f'{alvo}.restaurando_tmp_{marca}'
    anterior = f'{alvo}.anterior_tmp_{marca}'
    try:
        _copiar_pasta(backup.pasta_arquivos, novo)
    except Exception:
        _apagar_sem_erro(novo)
        raise
    try:
        renomear(alvo, anterior)
    except OSError as e:
        _apagar_sem_erro(novo)
        registro.log_erro(f'Não foi possível renomear o save {alvo}', e)
        raise ErroSave(t('erro_pasta_em_uso', erro=e), original=e, caminho=alvo)
    try:
        renomear(novo, alvo)
        _conferir_copia(backup.pasta_arquivos, alvo)
    except Exception as e:
        registro.log_erro('Falha no meio da restauração; desfazendo', e)
        try:
            if os.path.exists(alvo):
                renomear(alvo, novo)      # tira a cópia do lugar (sem apagar nada)
            renomear(anterior, alvo)      # e devolve o save original
        except OSError as e2:
            registro.log_erro(f'NÃO FOI POSSÍVEL DESFAZER. O save original está em {anterior}', e2)
            raise ErroSave(t('erro_desfazer_falhou', pasta=anterior, erro=e2), original=e2, caminho=anterior)
        _apagar_sem_erro(novo)
        registro.log('Restauração desfeita: o save voltou a ficar como estava.')
        if isinstance(e, ErroSave):
            raise
        raise ErroSave(t('erro_pasta_em_uso', erro=e), original=e, caminho=alvo)
    if not _apagar_sem_erro(anterior):
        antes.sobra_nao_apagada = anterior   # fica guardada como backup na próxima vez
    registro.log('Save completo restaurado com sucesso.')
    registrar_historico(save, raiz, 'restaurar_save', origem=backup.quando)
    return antes


def _gravar_com_seguranca(destino, conteudo, conferir):
    """Grava num temporário, confere, e só então troca pelo arquivo real."""
    tmp = destino + '.tmp_reset_missoes'
    try:
        with open(tmp, 'wb') as f:
            f.write(conteudo)
            f.flush()
            os.fsync(f.fileno())
        with open(tmp, 'rb') as f:
            if f.read() != conteudo:
                raise ErroSave(t('erro_conferencia', codigo='G1'))
        conferir(conteudo)
        if eh_somente_leitura(destino):
            registro.log(f'O arquivo {destino} estava marcado como somente leitura; marcação retirada.', 'AVISO')
            tirar_somente_leitura(destino)
        com_tentativas(os.replace, tmp, destino)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError as e:
                registro.log(f'Não foi possível apagar o temporário {tmp}: {e!r}', 'AVISO')
    with open(destino, 'rb') as f:
        if f.read() != conteudo:
            raise ErroSave(t('erro_pos_gravacao'))


def resetar_mapas(save, chaves, raiz_backups):
    """Faz backup, gera o novo arquivo, confere e substitui. Devolve o Backup."""
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    original = Save.abrir(save.arquivo)
    for k in chaves:
        if k not in original.chaves:
            raise ErroSave(t('erro_mapa_ausente', mapa=nome_do_mapa(k)))
    novo_bytes, raw_esperado = original.sem_mapas(chaves)
    conferir_resultado(original, novo_bytes, raw_esperado, chaves)
    backup = fazer_backup(save, raiz_backups, 'reset', chaves=chaves)
    _gravar_com_seguranca(save.arquivo, novo_bytes,
                          lambda c: conferir_resultado(original, c, raw_esperado, chaves))
    registrar_historico(save, raiz_backups, 'reset', chaves=chaves)
    totais = {m.chave: m.total for m in original.mapas()}
    try:
        reg = _ler_registro(save, raiz_backups)
        for k in chaves:
            reg[str(k)] = {'total': totais[k], 'quando': datetime.datetime.now().isoformat(timespec='seconds')}
        _gravar_registro(save, raiz_backups, reg)
    except (OSError, ValueError):
        pass  # a anotação é só para a lista; o reset já deu certo
    return backup


# ---------------------------------------------------------------------------
# Anotação dos mapas resetados
#
# Depois do reset, o mapa some de dentro do save até o jogador entrar nele de
# novo. Para continuar mostrando o mapa na lista ("Missões resetadas"), o
# programa anota os mapas resetados num arquivo junto dos backups.
# ---------------------------------------------------------------------------

def _arquivo_registro(save, raiz_backups):
    return os.path.join(pasta_do_save_no_programa(save, raiz_backups), 'mapas_resetados.json')


def _ler_registro(save, raiz_backups):
    try:
        with open(_arquivo_registro(save, raiz_backups), encoding='utf-8') as f:
            reg = json.load(f)
        return reg if isinstance(reg, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar_registro(save, raiz_backups, reg):
    caminho = _arquivo_registro(save, raiz_backups)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, 'w', encoding='utf-8') as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)


def mapas_para_mostrar(save, raiz_backups):
    """Mapas do save + mapas resetados (que sumiram do save até o jogador voltar)."""
    dados = Save.abrir(save.arquivo)
    mapas = dados.mapas()
    reg = _ler_registro(save, raiz_backups)
    presentes = set(dados.chaves)
    limpo = {}
    for chave_txt, info in reg.items():
        try:
            k = int(chave_txt)
            total = int(info.get('total', 0))
        except (ValueError, AttributeError, TypeError):
            continue
        if k in presentes:
            continue  # o jogador já entrou no mapa (ou restaurou um backup)
        limpo[chave_txt] = info
        mapas.append(InfoMapa(k, nome_do_mapa(k), total, 0, 0, resetado=True))
    if limpo != reg:
        try:
            _gravar_registro(save, raiz_backups, limpo)
        except OSError:
            pass
    return sorted(mapas, key=lambda m: m.chave)


# ---------------------------------------------------------------------------
# Histórico do que o programa fez em cada save (historico.json, junto dos backups)
#
# Cada item: {'quando': 'AAAA-MM-DDTHH:MM:SS', 'acao': ..., 'chaves': [...], 'n': ..., 'origem': ...}
#   acao = 'reset' | 'voltar' | 'restaurar_missoes' | 'backup_save' | 'restaurar_save'
# Saves mexidos antes da 1.0 não têm o arquivo: na primeira leitura ele é montado com os
# backups que ainda existem (cada mudança sempre fez um backup antes).
# ---------------------------------------------------------------------------

LIMITE_HISTORICO = 500


def _arquivo_historico(save, raiz):
    return os.path.join(pasta_do_save_no_programa(save, raiz), 'historico.json')


def _historico_dos_backups(save, raiz):
    itens = []
    acoes = {'reset': 'reset', 'voltar': 'voltar', 'avancar': 'avancar', 'restauracao': 'restaurar_missoes'}
    try:
        for b in listar_backups(save, raiz):
            if b.tipo in acoes:
                itens.append({'quando': b.quando.isoformat(timespec='seconds'), 'acao': acoes[b.tipo],
                              'chaves': list(b.chaves), 'n': b.n,
                              'origem': b.origem.isoformat(timespec='seconds') if b.origem else None})
        for b in listar_backups_save(save, raiz):
            if b.tipo == 'manual':
                itens.append({'quando': b.quando.isoformat(timespec='seconds'), 'acao': 'backup_save'})
            elif b.tipo == 'antes_restaurar':
                itens.append({'quando': b.quando.isoformat(timespec='seconds'), 'acao': 'restaurar_save',
                              'origem': b.origem.isoformat(timespec='seconds') if b.origem else None})
    except OSError:
        pass
    itens.sort(key=lambda i: i['quando'])
    return itens


def _tem_coisa_antiga(itens, minutos=10):
    """Há algo feito antes desta versão (mais de alguns minutos atrás)? Só então vale o aviso
    de que o histórico foi montado pelos backups."""
    limite = (datetime.datetime.now() - datetime.timedelta(minutes=minutos)).isoformat(timespec='seconds')
    return any(i.get('quando', '') < limite for i in itens)


def ler_historico(save, raiz):
    """Lista do histórico, do mais novo para o mais antigo. Devolve (itens, montado_dos_backups)."""
    try:
        with open(_arquivo_historico(save, raiz), encoding='utf-8') as f:
            dados = json.load(f)
        itens = [i for i in dados.get('itens', []) if isinstance(i, dict) and i.get('acao') and i.get('quando')]
        return list(reversed(itens)), bool(dados.get('dos_backups'))
    except (OSError, ValueError, AttributeError):
        itens = _historico_dos_backups(save, raiz)
        return list(reversed(itens)), _tem_coisa_antiga(itens)


def registrar_historico(save, raiz, acao, chaves=(), n=None, origem=None):
    """Anota uma mudança feita no save. Nunca atrapalha a operação: um erro aqui só vai para o log."""
    try:
        caminho = _arquivo_historico(save, raiz)
        try:
            with open(caminho, encoding='utf-8') as f:
                dados = json.load(f)
            if not isinstance(dados.get('itens'), list):
                raise ValueError
        except (OSError, ValueError, AttributeError):
            antigos = _historico_dos_backups(save, raiz)
            dados = {'itens': antigos, 'dos_backups': _tem_coisa_antiga(antigos)}
        item = {'quando': datetime.datetime.now().isoformat(timespec='seconds'), 'acao': acao,
                'chaves': [int(k) for k in chaves], 'n': n,
                'origem': origem.isoformat(timespec='seconds') if origem else None}
        # o backup de antes já pode ter entrado (montado agora dos backups): não repete
        if not any(i.get('acao') == acao and i.get('quando', '')[:16] == item['quando'][:16]
                   and i.get('chaves', []) == item['chaves'] for i in dados['itens'][-3:]):
            dados['itens'].append(item)
        dados['itens'] = dados['itens'][-LIMITE_HISTORICO:]
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, 'w', encoding='utf-8') as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
    except Exception as e:
        registro.log_erro('Não foi possível anotar o histórico', e)


def texto_do_historico(item):
    """Frase do item do histórico, no idioma atual."""
    acao = item.get('acao')
    chaves = [int(k) for k in item.get('chaves') or ()]
    nomes = ', '.join(nome_do_mapa(k) for k in chaves)
    origem = None
    if item.get('origem'):
        try:
            origem = idiomas.data_hora(datetime.datetime.fromisoformat(item['origem']))
        except ValueError:
            pass
    if acao == 'reset':
        return t('hist_reset', n=len(chaves), mapas=nomes)
    if acao == 'voltar':
        n = item.get('n')
        mapa = nome_do_mapa(chaves[0]) if chaves else '?'
        return t('hist_recomecar', mapa=mapa) if n == 0 else t('hist_voltar', n=n if n is not None else '?', mapa=mapa)
    if acao == 'avancar':
        return t('hist_avancar', n=item.get('n') or '?', mapa=nome_do_mapa(chaves[0]) if chaves else '?')
    if acao == 'restaurar_missoes':
        return t('hist_restaurar_missoes', quando=origem or '?')
    if acao == 'backup_save':
        return t('hist_backup_save')
    if acao == 'restaurar_save':
        return t('hist_restaurar_save', quando=origem or '?')
    return acao


def restaurar_backup(save, backup, raiz_backups):
    """Devolve o arquivo do backup. Antes, guarda o arquivo atual num backup novo."""
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    with open(backup.arquivo, 'rb') as f:
        conteudo = f.read()
    Save(conteudo)  # garante que o backup é um save válido
    novo_backup = None
    if os.path.exists(save.arquivo):
        novo_backup = fazer_backup(save, raiz_backups, 'restauracao', origem=backup.quando,
                                   manter=(backup.pasta,))

    def conferir(c):
        if c != conteudo:
            raise ErroSave(t('erro_conferencia', codigo='R1'))
        Save(c)
    _gravar_com_seguranca(save.arquivo, conteudo, conferir)
    registrar_historico(save, raiz_backups, 'restaurar_missoes', origem=backup.quando)
    return novo_backup


def mensagem_acesso_controlado(exe):
    """Passo a passo para liberar o programa, no idioma atual."""
    return t('msg_acesso_controlado', exe=exe)


def acesso_controlado_ligado():
    """Lê no registro se o Acesso Controlado a Pastas está ligado.

    Devolve True, False, ou None se não der para saber."""
    try:
        import winreg
        chave = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r'SOFTWARE\Microsoft\Windows Defender\Windows Defender Exploit Guard\Controlled Folder Access')
        with chave:
            valor, _ = winreg.QueryValueEx(chave, 'EnableControlledFolderAccess')
        return valor in (1, 3, 4)  # 1 = bloquear; 3/4 = bloquear modificação de disco; 0/2 = desligado/só auditar
    except OSError:
        return None


def parece_bloqueio_do_windows(erro):
    """O Acesso Controlado a Pastas aparece como 'arquivo/caminho não encontrado'
    ou 'acesso negado' ao gravar dentro de uma pasta protegida. Dependendo da
    função que falhou, o código vem em 'winerror' (pastas) ou só em 'errno'
    (arquivos abertos com open())."""
    if not isinstance(erro, OSError):
        return False
    if getattr(erro, 'winerror', None) in (2, 3, 5):
        return True
    if getattr(erro, 'winerror', None) is None and erro.errno in (errno.ENOENT, errno.EACCES):
        return True
    return acesso_controlado_ligado() is True


def texto_do_erro(erro, exe):
    if isinstance(erro, ErroSave):
        return str(erro)
    if parece_bloqueio_do_windows(erro):
        return (mensagem_acesso_controlado(exe) + '\n\n' + t('nada_alterado')
                + '\n\n(' + t('detalhe_tecnico', erro=erro) + ')')
    return t('erro_ao_gravar', erro=erro)


# ---------------------------------------------------------------------------
# Jogo aberto?
# ---------------------------------------------------------------------------

def jogo_aberto():
    try:
        saida = subprocess.run(
            ['tasklist', '/fo', 'csv', '/nh'], capture_output=True, encoding='oem', errors='replace',
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), timeout=15,
        ).stdout or ''
    except Exception:
        return False
    for linha in saida.splitlines():
        nome = linha.split(',')[0].strip('"').lower()
        if nome in PROCESSOS_DO_JOGO or nome.startswith('thehuntercotw'):
            return True
    return False


jogo_aberto._real = True     # (os testes trocam esta função; a de verdade tem esta marca)


def jogo_aberto_em(abertos):
    """O jogo está na lista de processos já lida ({nome em minúsculas: pids})?"""
    return any(n in PROCESSOS_DO_JOGO or n.startswith('thehuntercotw') for n in abertos)
