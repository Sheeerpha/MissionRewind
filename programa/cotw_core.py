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
import re
import shutil
import hashlib
import sqlite3
from pathlib import Path
import tempfile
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
BACKUPS_SAVE = 'Backups_FULL'                     # backups da pasta do save inteira
PASTA_ARQUIVOS_SAVE = 'save'                      # dentro de cada backup completo: a cópia da pasta do save
LIMITE_MISSOES = 100   # backups de missões guardados por save (o mais antigo nunca é apagado)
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
    22: 'Goodnight Ranch',      # chegou em 08/12/2026 (reserve_22, "texas")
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


@dataclass
class MapaEmBreve:
    """Mapa anunciado que ainda não chegou ao jogo: só aparece na lista, sem nada para fazer."""
    id: str            # nome dos arquivos em mapas\ (mapa_<id>.jpg, brasao_<id>.png)
    nome: str
    chega: datetime.date


# A chave do mapa no save só se sabe quando ele sair: por isso não tem número aqui.
# Ex.: MapaEmBreve('goodnight', 'Goodnight Ranch', datetime.date(2026, 12, 8)) — já chegou (chave 22).
EM_BREVE = ()


def mapas_em_breve(hoje=None):
    """Os anunciados que ainda não chegaram. No dia da chegada a tarja some sozinha."""
    hoje = hoje or datetime.date.today()
    return [m for m in EM_BREVE if hoje < m.chega]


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


def _missoes_do_jogo(chave):
    import voltar   # aqui dentro porque voltar.py também usa este módulo
    return voltar.dados().get(str(chave), {}).get('missoes', ())


def _missoes_internas(chave):
    """Ids das missões que o jogo usa por dentro e não mostra (gatilhos, epílogo, ajuda)."""
    return {m[0] for m in _missoes_do_jogo(chave) if not m[2]}


def _total_visivel(chave):
    return sum(1 for m in _missoes_do_jogo(chave) if m[2])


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

    def reativar(self, chave, indice):
        """Religa a entrada original de uma reserva resetada, se ela ainda estiver livre."""
        atual, anterior, vistos = self.first_free, None, set()
        while atual != VAZIO:
            if atual >= self.pool or atual in vistos:
                raise ErroSave(t('erro_tabela', codigo='R2'))
            vistos.add(atual)
            if atual == indice:
                break
            anterior, atual = atual, self.nxt(atual)
        if atual == VAZIO or not self.free_cnt or self.key(indice) != chave:
            raise ErroSave(t('rest_reserva_incompativel'))
        seguinte = self.nxt(indice)
        if anterior is None:
            self.first_free = seguinte
        else:
            self.set_nxt(anterior, seguinte)
        self.set_nxt(indice, self.bucket(chave))
        self.set_bucket(chave, indice)
        self.free_cnt -= 1
        self.size += 1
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
            concl = andam = total = 0
            internas = _missoes_internas(k)
            if INST + ch_off + n * NODE <= len(self.raw):
                for i in range(n):
                    no = INST + ch_off + i * NODE
                    if struct.unpack_from('<i', self.raw, no)[0] in internas:
                        continue   # o jogo não mostra esta missão
                    total += 1
                    estado = self.raw[no + 9]
                    concl += estado == CONCLUIDA
                    andam += estado == EM_ANDAMENTO
            out.append(InfoMapa(k, nome_do_mapa(k), total, concl, andam))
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
        plat = self.plataforma if self.plataforma in ('Steam', 'Epic', 'Microsoft Store') else t('plat_outra')
        return t('save_nome_curto', plat=plat, id=registro.mascarar(self.id) if self.plataforma == 'Steam' else
                 f'{self.id[:4]}…{self.id[-4:]}' if len(self.id) >= 12 else self.id, quando=self.quando_jogado())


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
    if 'microsoft store' in os.path.normcase(caminho).split(os.sep):
        plat = 'Microsoft Store'
    elif steam_cloud or (pid.isdigit() and pid.startswith('7656') and len(pid) == 17):
        plat = 'Steam'
    elif 'epic' in caminho or (len(pid) == 32 and all(ch in '0123456789abcdef' for ch in pid.lower())):
        plat = 'Epic'
    else:
        plat = 'Desconhecida'
    return PastaSave(pasta, plat, steam_cloud, _ultimo_jogo(pasta))


_MARCA_RESTAURACAO = re.compile(r'(.+)\.anterior_tmp_([0-9]{8}-[0-9]{6}-[0-9]{6})')


def copias_da_restauracao(alvo):
    """Lista cópias anteriores da pasta que está ausente, sem seguir links."""
    pai, nome = os.path.split(os.path.normpath(alvo))
    try:
        nomes = os.listdir(pai)
    except OSError:
        return []
    return sorted((os.path.join(pai, n) for n in nomes
                   if (m := _MARCA_RESTAURACAO.fullmatch(n)) and os.path.normcase(m[1]) == os.path.normcase(nome)
                   and os.path.isdir(os.path.join(pai, n)) and not os.path.islink(os.path.join(pai, n))
                   and not os.path.isjunction(os.path.join(pai, n))), reverse=True)


def recuperar_copia_anterior(alvo, copia):
    """Recoloca a pasta anterior somente se o jogo estiver fechado e o destino continuar ausente."""
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    normalizar = lambda p: os.path.normcase(os.path.abspath(p))
    candidatas = {normalizar(p) for p in copias_da_restauracao(alvo)}
    if os.path.lexists(alvo) or normalizar(copia) not in candidatas:
        raise ErroSave(t('rest_reserva_alterada'))
    arquivo = os.path.join(copia, NOME_ARQUIVO)
    if not os.path.isfile(arquivo) or os.path.islink(arquivo):
        raise ErroSave(t('erro_backup_save_invalido'))
    Save.abrir(arquivo)
    renomear(copia, alvo)


def recuperar_restauracoes_interrompidas(documentos, manuais=(), *, ignorar=()):
    """Devolve o save anterior se a troca foi interrompida entre as duas renomeações."""
    candidatas = {}

    def registrar(pai, nome):
        m = _MARCA_RESTAURACAO.fullmatch(nome)
        if m:
            alvo = os.path.normcase(os.path.abspath(os.path.join(pai, m[1])))
            if not os.path.lexists(alvo) and normalizar_alvo(alvo) not in ignorar:
                principais = candidatas.setdefault(alvo, set())
                principais.add((os.path.normcase(os.path.join(pai, nome)), f'{alvo}.restaurando_tmp_{m[2]}'))

    for doc in documentos:
        raiz = os.path.join(doc, 'Avalanche Studios')
        for pai, pastas, _ in os.walk(raiz):
            for nome in pastas:
                registrar(pai, nome)
            pastas[:] = [nome for nome in pastas
                         if nome.lower() != 'slots' and not any(x in nome for x in SUFIXOS_TMP)
                         and not os.path.islink(os.path.join(pai, nome))
                         and not os.path.isjunction(os.path.join(pai, nome))]
    for salva in manuais:
        pai, nome = os.path.split(os.path.normpath(salva))
        try:
            sobras = [n for n in os.listdir(pai) if n.startswith(nome + '.anterior_tmp_')]
        except OSError:
            continue
        for sobra in sobras:
            registrar(pai, sobra)

    recuperadas, pendentes = [], []
    for alvo, pares in candidatas.items():
        pendentes.append(alvo)
        if len(pares) != 1 or jogo_aberto():
            continue
        anterior, preparado = next(iter(pares))
        if any(not os.path.isdir(p) or os.path.islink(p) or os.path.isjunction(p)
               for p in (anterior, preparado)):
            continue
        try:
            recuperar_copia_anterior(alvo, anterior)
        except (OSError, ErroSave) as erro:
            registro.log_erro(t('texto_cotw_core_459'), erro)
            continue
        recuperadas.append(alvo)
        pendentes.pop()
    return recuperadas, pendentes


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
        with open(os.path.join(raiz, 'README.txt'), 'w', encoding='utf-8') as f:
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
    plataforma = 'Other' if save.plataforma == 'Desconhecida' else save.plataforma
    destino = os.path.join(raiz, plataforma, save.id)
    legado = os.path.join(raiz, f'{save.plataforma} - {save.id}')
    if os.path.isdir(legado) and not os.path.lexists(destino):
        try:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            os.rename(legado, destino)
        except OSError as erro:
            registro.log_erro(t('texto_cotw_core_582'), erro)
            return legado
    return destino


def _pastas_legadas_save(save, raiz):
    return [os.path.join(raiz, f'{save.plataforma} - {save.id}')]


def pasta_backups_do_save(save, raiz):
    """Backups do arquivo de missões."""
    return os.path.join(pasta_do_save_no_programa(save, raiz), BACKUPS_MISSOES)


_pasta_backups_do_save = pasta_backups_do_save


def pasta_backups_save_completo(save, raiz):
    """Backups da pasta inteira do save."""
    pasta = pasta_do_save_no_programa(save, raiz)
    destino = os.path.join(pasta, BACKUPS_SAVE)
    legado = os.path.join(pasta, 'Backups_SAVE')
    if os.path.isdir(legado) and not os.path.lexists(destino):
        try:
            os.rename(legado, destino)
        except OSError as erro:
            registro.log_erro(t('texto_cotw_core_608'), erro)
            return legado
    return destino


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
    """Apaga os backups comuns mais antigos além do limite. As cópias protegidas e as
    pastas em 'manter' são preservadas.

    Devolve as falhas (pasta, erro): elas são registradas no log e o programa avisa,
    em vez de falhar em silêncio."""
    falhas = FalhasNaLimpeza()
    if len(lista) <= limite:
        return falhas
    do_mais_antigo = sorted(lista, key=lambda b: b.quando)
    protegidas = {normalizar_alvo(p) for p in manter}
    candidatos = [b for b in do_mais_antigo if not b.protegido and normalizar_alvo(b.pasta) not in protegidas]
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
    texto = ''.join('-' if ch in '<>:"/\\|?*' else ch for ch in texto).strip(' .')
    return texto[:limite].rstrip(' .,')


def _destino_backup(base, agora, titulo, filho):
    """Reserva espaço para o conteúdo do backup no limite de caminhos do Windows."""
    marca = agora.strftime('%Y-%m-%d %H-%M-%S')
    limite = 70
    unidades = lambda s: len(s.encode('utf-16-le', errors='surrogatepass')) // 2
    if os.name == 'nt':
        base_len = unidades(os.path.abspath(base) + os.sep)
        limite = min(limite, 247 - base_len - unidades(filho + os.sep))
        if limite < len(marca):
            raise ErroSave(t('erro_caminho_backup_longo'))
    numero = 1
    while True:
        sufixo = '' if numero == 1 else f' ({numero})'
        disponivel = limite - len(sufixo)
        if disponivel < len(marca):
            raise ErroSave(t('erro_caminho_backup_longo'))
        espaco = disponivel - len(marca) - 3
        if espaco > 0 and len(titulo) > espaco and ', ' in titulo:
            nomes = titulo.split(', ')
            if espaco >= len(nomes) + 1:
                largura = max(1, (espaco - 1) // len(nomes))
                titulo_curto = '+'.join(n[:max(1, largura - 1)] for n in nomes)
                if len(titulo_curto) > espaco:
                    titulo_curto = ''.join(n[0] for n in nomes)
            else:
                titulo_curto = f'{len(nomes)} Reserves'
        else:
            titulo_curto = titulo
        nome = marca if espaco <= 0 else _nome_de_pasta_seguro(f'{marca} - {titulo_curto}', disponivel)
        if os.name == 'nt':
            while unidades(nome + sufixo) > limite:
                nome = nome[:-1].rstrip(' .')
        destino = os.path.join(base, nome + sufixo)
        if not os.path.lexists(destino):
            return destino
        numero += 1


def titulo_do_backup(tipo, chaves=(), origem=None, n=None):
    """Motivo do backup, no idioma atual."""
    if tipo == 'reset':
        return t('titulo_reset', nomes=', '.join(nome_do_mapa(k) for k in chaves))
    if tipo == 'voltar' and chaves:
        if n == 0:
            return t('titulo_recomecar', mapa=nome_do_mapa(chaves[0]))
        if n is None:          # vários mapas de uma vez (modo dev)
            return t('titulo_voltar_lote', mapas=', '.join(nome_do_mapa(k) for k in chaves))
        return t('titulo_voltar', mapa=nome_do_mapa(chaves[0]), n=n)
    if tipo == 'secundarias' and chaves:
        return t('titulo_secundarias', nomes=', '.join(nome_do_mapa(k) for k in chaves))
    if tipo == 'avancar' and chaves:
        if n is None:
            return t('titulo_avancar_lote', mapas=', '.join(nome_do_mapa(k) for k in chaves))
        return t('titulo_avancar', mapa=nome_do_mapa(chaves[0]), n=n)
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
        if self.tipo in ('reset', 'restauracao', 'voltar', 'avancar', 'secundarias'):
            return titulo_do_backup(self.tipo, self.chaves, self.origem, self.n)
        return self.titulo_salvo

    @property
    def arquivo(self):
        return os.path.join(self.pasta, NOME_ARQUIVO)

    def descricao(self):
        return f'{idiomas.data_hora(self.quando, segundos=True)} - {self.titulo}'


def _instrucoes_backup(destino, save, operacao, chaves=()):
    nome = os.path.basename(destino) + '.txt'
    texto = t('backup_txt', save=save.nome_curto(), operacao=operacao,
              mapas=', '.join(nome_do_mapa(k) for k in chaves) or '—')
    caminho = os.path.abspath(os.path.join(destino, nome))
    if os.name == 'nt' and len(caminho) >= 248:
        if caminho.startswith('\\\\'):
            caminho = '\\\\?\\UNC\\' + caminho[2:]
        else:
            caminho = '\\\\?\\' + caminho
    try:
        with open(caminho, 'x', encoding='utf-8') as arquivo:
            arquivo.write(texto)
    except FileExistsError:
        pass
    except OSError as erro:
        registro.log_erro(t('texto_cotw_core_829'), erro)


def _rotulo_pasta_missoes(chaves, tipo):
    if len(chaves) == 1:
        return nome_do_mapa(chaves[0])
    if chaves:
        return ', '.join(nome_do_mapa(k).split()[0] for k in chaves)
    return {'reset': 'Mission Reset', 'restauracao': 'Before Restore', 'voltar': 'Before Rewind',
            'avancar': 'Before Advance', 'secundarias': 'Side Reset'}.get(tipo, 'Mission Backup')


@registro.medir('backup das missões')
def fazer_backup(save, raiz, tipo, chaves=(), origem=None, manter=(), n=None):
    preparar_pasta_do_programa(raiz)
    destino_base = os.path.join(_pasta_backups_do_save(save, raiz),
                                'Single_Reserve' if len(chaves) == 1 else 'Multi_Reserve')
    agora = datetime.datetime.now()
    titulo = titulo_do_backup(tipo, chaves, origem, n)
    nomes = _rotulo_pasta_missoes(chaves, tipo)
    destino = _destino_backup(destino_base, agora, nomes, NOME_ARQUIVO)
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
    _instrucoes_backup(destino, save, titulo, chaves)
    registro.log(f'Backup de missões criado: {destino}')
    falhas = _limpar_backups(listar_backups(save, raiz), LIMITE_MISSOES, manter=(*manter, *_copias_em_uso(raiz)))
    return Backup(destino, agora, titulo, mapas, tipo, tuple(chaves), origem, falhas_limpeza=falhas, n=n)


def listar_backups(save, raiz):
    base = _pasta_backups_do_save(save, raiz)
    out = []
    try:
        protegidas = _copias_em_uso(raiz)
    except ErroSave:
        protegidas = None
    raizes = {base, *(os.path.join(p, BACKUPS_MISSOES) for p in _pastas_legadas_save(save, raiz))}
    bases = [p for raiz_missoes in sorted(raizes) for p in
             (raiz_missoes, os.path.join(raiz_missoes, 'Single_Reserve'), os.path.join(raiz_missoes, 'Multi_Reserve'))]
    pastas = [os.path.join(pasta, nome) for pasta in bases if os.path.isdir(pasta)
              for nome in os.listdir(pasta)]
    for pasta in pastas:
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
        nome_fisico = os.path.basename(pasta)
        legado = os.path.dirname(pasta) == base or '…' in nome_fisico or nome_fisico.endswith(' - Missions')
        if legado and tipo is not None and protegidas is not None and normalizar_alvo(pasta) not in protegidas:
            categoria = 'Single_Reserve' if len(chaves) == 1 else 'Multi_Reserve'
            rotulo = _rotulo_pasta_missoes(chaves, tipo)
            try:
                novo = _destino_backup(os.path.join(base, categoria), quando, rotulo, NOME_ARQUIVO)
                os.makedirs(os.path.dirname(novo), exist_ok=True)
                os.rename(pasta, novo)
                pasta = novo
                _instrucoes_backup(pasta, save, titulo, chaves)
            except (OSError, ErroSave) as erro:
                registro.log_erro(t('texto_cotw_core_907'), erro)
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
                registro.log_erro(t('texto_cotw_core_1011'), e)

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
    def motivo_curto(self):
        """Motivo em poucas palavras, para a lista da janela."""
        base = t({'antes_restaurar': 'motivo_antes_restaurar', 'sobra': 'motivo_sobra',
                  'emergencia': 'motivo_emergencia'}.get(self.tipo, 'motivo_manual'))
        return f'{base} · "{self.apelido}"' if self.apelido else base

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
        with open(os.path.join(base, 'HOW TO RESTORE MANUALLY.txt'), 'w', encoding='utf-8') as f:
            f.write(t('instrucoes_save', pasta_jogo=save.pasta, subpasta=PASTA_ARQUIVOS_SAVE))


@registro.medir('backup do save completo')
def fazer_backup_save_completo(save, raiz, tipo='manual', origem=None, manter=(), apelido='', renovar_protegido=False):
    """Copia a pasta inteira do save (com os 'slots') para Backups_SAVE e confere a cópia."""
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    preparar_pasta_do_programa(raiz)
    base = pasta_backups_save_completo(save, raiz)
    os.makedirs(base, exist_ok=True)
    _escrever_instrucoes(base, save)
    agora = datetime.datetime.now()
    relativo = max(_arquivos_da_pasta(save.pasta), key=len, default=NOME_ARQUIVO)
    destino = _destino_backup(base, agora, 'Full Save',
                              os.path.join(PASTA_ARQUIVOS_SAVE, relativo))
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
    _instrucoes_backup(destino, save, titulo_do_backup_save(tipo, origem))
    if renovar_protegido:
        marcador = os.path.join(base, 'protected.json')
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=base, delete=False) as temporario:
            json.dump(os.path.basename(destino), temporario)
        try:
            os.replace(temporario.name, marcador)
        finally:
            if os.path.exists(temporario.name):
                os.unlink(temporario.name)
    registro.log(f'Backup do save completo criado: {destino} ({len(arquivos)} arquivos)')
    if tipo == 'manual':
        registrar_historico(save, raiz, 'backup_save')
    falhas = _limpar_backups(listar_backups_save(save, raiz), LIMITE_SAVE, manter=(*manter, *_copias_em_uso(raiz)))
    return BackupSave(destino, agora, tipo, origem, tamanho, len(arquivos), falhas_limpeza=falhas,
                      apelido=info['apelido'])


def listar_backups_save(save, raiz):
    base = pasta_backups_save_completo(save, raiz)
    out = []
    principal = pasta_do_save_no_programa(save, raiz)
    raizes = {base, os.path.join(principal, 'Backups_SAVE')}
    raizes.update(os.path.join(p, n) for p in _pastas_legadas_save(save, raiz) for n in (BACKUPS_SAVE, 'Backups_SAVE'))
    for pasta in (os.path.join(p, n) for p in sorted(raizes) if os.path.isdir(p) for n in os.listdir(p)):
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
        elif os.path.dirname(pasta) == base and not os.path.exists(os.path.join(base, 'protected.json')):
            nome = os.path.basename(pasta)
            marca = b.quando.strftime('%Y-%m-%d %H-%M-%S')
            if nome.startswith(marca + ' - ') and not nome.startswith(marca + ' - Full'):
                try:
                    arquivos = _arquivos_da_pasta(b.pasta_arquivos)
                    filho = os.path.join(PASTA_ARQUIVOS_SAVE, max(arquivos, key=len, default=NOME_ARQUIVO))
                    novo = _destino_backup(base, b.quando, 'Full Save', filho)
                    os.rename(pasta, novo)
                    b.pasta = novo
                    _instrucoes_backup(novo, save, b.titulo)
                except (OSError, ErroSave) as erro:
                    registro.log_erro(t('texto_cotw_core_1229'), erro)
        out.append(b)
    out.sort(key=lambda x: x.quando, reverse=True)
    if out:
        protegido = out[-1]
        try:
            with open(os.path.join(base, 'protected.json'), encoding='utf-8') as arquivo:
                nome = json.load(arquivo)
            protegido = next((b for b in out if b.pasta == os.path.join(base, nome)), protegido)
        except (OSError, ValueError):
            pass
        protegido.protegido = True
    return out


def estado_backup_save(save, raiz):
    backups = listar_backups_save(save, raiz)
    if not backups:
        return 'missing', None
    protegido = next(b for b in backups if b.protegido)
    limite = protegido.quando + datetime.timedelta(days=DIAS_PROTECAO_SAVE)
    if save.ultimo_jogo and save.ultimo_jogo >= limite:
        return 'due', backups[0].quando
    return 'current', backups[0].quando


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
    manter = _copias_em_uso(raiz)
    falhas += _limpar_backups(listar_backups(save, raiz), LIMITE_MISSOES, manter=manter)
    falhas += _limpar_backups(listar_backups_save(save, raiz), LIMITE_SAVE, manter=manter)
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


def normalizar_alvo(pasta):
    return os.path.normcase(os.path.abspath(pasta))


def _sha256(arquivo):
    with open(arquivo, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def _impressao(pasta, completo):
    if not os.path.isdir(pasta):
        return None
    if not completo:
        arquivo = os.path.join(pasta, NOME_ARQUIVO)
        return _sha256(arquivo) if os.path.isfile(arquivo) else None
    arquivos = _arquivos_da_pasta(pasta)
    return {nome: _sha256(arquivo) for nome, arquivo in sorted(arquivos.items())}


def _diario(raiz):
    caminho = os.path.join(raiz, 'Operations.sqlite3')
    db = sqlite3.connect(caminho, timeout=3)
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS operations (target TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    return db


def listar_operacoes(raiz):
    if not os.path.isfile(os.path.join(raiz, 'Operations.sqlite3')):
        return []
    from contextlib import closing
    with closing(_diario(raiz)) as db:
        return [json.loads(linha[0]) for linha in db.execute('SELECT payload FROM operations ORDER BY rowid')]


def _copias_em_uso(raiz):
    try:
        return {normalizar_alvo(os.path.dirname(p)) for item in listar_operacoes(raiz)
                for p in (item['copia'], item['preparo'])}
    except (OSError, ValueError, sqlite3.Error) as erro:
        raise ErroSave(t('interrupcao_bloqueio')) from erro


def _iniciar_operacao(save, raiz, completo, antes, depois, copia, preparo, acao, *, resetados=None):
    from contextlib import closing
    alvo = normalizar_alvo(save.pasta)
    item = {'alvo': alvo, 'completo': completo, 'acao': acao, 'antes': antes, 'depois': depois,
            'copia': os.path.abspath(copia), 'preparo': os.path.abspath(preparo),
            'data': datetime.datetime.now().isoformat(timespec='seconds'), 'resetados': resetados or {}}
    try:
        with closing(_diario(raiz)) as db, db:
            db.execute('INSERT INTO operations VALUES (?, ?)', (alvo, json.dumps(item)))
    except sqlite3.Error as erro:
        raise ErroSave(t('interrupcao_bloqueio')) from erro
    return item


def _concluir_operacao(raiz, item):
    from contextlib import closing
    with closing(_diario(raiz)) as db, db:
        db.execute('DELETE FROM operations WHERE target=? AND payload=?',
                   (item['alvo'], json.dumps(item)))
    preparo = item['preparo']
    if not item['completo'] and os.path.isfile(preparo):
        try:
            os.unlink(preparo)
        except OSError as erro:
            registro.log_erro('Remoção do arquivo de recuperação pendente', erro)


def estado_operacao(item):
    atual = _impressao(item['alvo'], item['completo'])
    if atual == item['depois']:
        return 'verificada', atual
    if atual == item['antes']:
        return 'sem_alterar', atual
    return ('pendente' if atual is None else 'mudou'), atual


def confirmar_operacao(raiz, item):
    if estado_operacao(item)[0] != 'verificada':
        raise ErroSave(t('rest_reserva_alterada'))
    if resetados := item.get('resetados'):
        save = descrever_pasta(item['alvo'])
        registro_mapas = _ler_registro(save, raiz)
        for chave, total in resetados.items():
            registro_mapas[chave] = {'total': total, 'quando': item['data']}
        _gravar_registro(save, raiz, registro_mapas)
    try:
        _concluir_operacao(raiz, item)
    except sqlite3.Error as erro:
        raise ErroSave(t('interrupcao_bloqueio')) from erro


def _encerrar_se_inalterada(raiz, item):
    try:
        if estado_operacao(item)[0] == 'sem_alterar':
            _concluir_operacao(raiz, item)
    except (OSError, sqlite3.Error) as erro:
        registro.log_erro('Diário mantido para verificar a operação na próxima abertura', erro)


def _desistir_antes_de_gravar(raiz, item):
    """Cancelou antes de tocar no save (o jogo abriu ou mexeu nele): apaga a anotação da operação."""
    try:
        _concluir_operacao(raiz, item)
    except (OSError, sqlite3.Error) as erro:
        registro.log_erro('Não foi possível encerrar a operação cancelada', erro)


def limpar_restos_de_operacoes(raiz):
    """Apaga os arquivos '.prepared' e 'Recovery-*.adf' que nenhuma operação pendente usa mais."""
    try:
        usados = {normalizar_alvo(p) for item in listar_operacoes(raiz) for p in (item['copia'], item['preparo'])}
        nomes = os.listdir(raiz)
    except (OSError, ValueError, sqlite3.Error):
        return 0
    apagados = 0
    for nome in nomes:
        if not ((nome.startswith('Missions-') and nome.endswith('.prepared'))
                or (nome.startswith('Recovery-') and nome.endswith('.adf'))):
            continue
        caminho = os.path.join(raiz, nome)
        try:
            # a cópia 'Recovery' é o save que estava em uso na hora da recuperação: fica 30 dias
            dias = 30 if nome.startswith('Recovery-') else 1
            velho = time.time() - os.path.getmtime(caminho) > dias * 24 * 3600
            if velho and os.path.isfile(caminho) and normalizar_alvo(caminho) not in usados:
                os.unlink(caminho)
                apagados += 1
        except OSError as erro:
            registro.log_erro(f'Não foi possível apagar a sobra {nome}', erro)
    return apagados


def gravar_missoes(save, conteudo, conferir, raiz, backup, acao, *, original=None):
    """Registra o antes e o resultado conferível antes de trocar o arquivo de missões."""
    conferir(conteudo)
    anterior = _sha256(backup.arquivo)
    Save.abrir(backup.arquivo)
    if original is not None and hashlib.sha256(original.dados).hexdigest() != anterior:
        raise ErroSave(t('rest_reserva_alterada'))
    esperado = hashlib.sha256(conteudo).hexdigest()
    with tempfile.NamedTemporaryFile(dir=raiz, prefix='Missions-', suffix='.prepared', delete=False) as f:
        f.write(conteudo)
        f.flush()
        os.fsync(f.fileno())
        preparo = f.name
    try:
        resetados = ({str(m['chave']): m['total'] for m in backup.mapas if m['chave'] in backup.chaves}
                     if acao == 'reset' else None)
        item = _iniciar_operacao(save, raiz, False, anterior, esperado, backup.arquivo, preparo, acao,
                                 resetados=resetados)
    except (OSError, ErroSave, sqlite3.Error):
        os.unlink(preparo)
        raise
    if jogo_aberto() or _impressao(item['alvo'], False) != anterior:
        _desistir_antes_de_gravar(raiz, item)     # nada foi gravado: não deixa pendência
        raise ErroSave(t('rest_reserva_alterada'))
    try:
        _gravar_com_seguranca(save.arquivo, conteudo, conferir)
    except (OSError, ErroSave):
        _encerrar_se_inalterada(raiz, item)
        raise
    confirmar_operacao(raiz, item)


@registro.medir('recuperar operação interrompida')
def resolver_operacao(raiz, item, estado_exibido, *, retomar=False):
    if item not in listar_operacoes(raiz) or jogo_aberto():
        raise ErroSave(t('rest_reserva_alterada'))
    estado, atual = estado_operacao(item)
    if atual != estado_exibido or (retomar and estado != 'sem_alterar'):
        raise ErroSave(t('rest_reserva_alterada'))
    alvo, completo = item['alvo'], item['completo']
    origem = item['preparo'] if retomar else item['copia']
    esperado = item['depois'] if retomar else item['antes']
    preservar_atual = not retomar and estado == 'mudou'
    if completo:
        if _impressao(origem, True) != esperado:
            raise ErroSave(t('erro_backup_save_invalido'))
        Save.abrir(os.path.join(origem, NOME_ARQUIVO))
        marca = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        preparado = f'{alvo}.restaurando_tmp_{marca}'
        anterior = f'{alvo}.anterior_tmp_{marca}'
        _copiar_pasta(origem, preparado)
        if jogo_aberto() or _impressao(alvo, True) != atual:
            raise ErroSave(t('rest_reserva_alterada'))
        if os.path.lexists(alvo):
            renomear(alvo, anterior)
        try:
            renomear(preparado, alvo)
            if _impressao(alvo, True) != esperado:
                raise ErroSave(t('erro_pos_gravacao'))
        except (OSError, ErroSave):
            if not os.path.lexists(alvo) and os.path.isdir(anterior):
                renomear(anterior, alvo)
            raise
        if not preservar_atual:
            _apagar_sem_erro(anterior)
    else:
        if _sha256(origem) != esperado:
            raise ErroSave(t('erro_backup_save_invalido'))
        conteudo = Path(origem).read_bytes()
        Save(conteudo)
        arquivo = os.path.join(alvo, NOME_ARQUIVO)
        if preservar_atual:
            with tempfile.NamedTemporaryFile(dir=raiz, prefix='Recovery-', suffix='.adf', delete=False) as f:
                with open(arquivo, 'rb') as atual_file:
                    shutil.copyfileobj(atual_file, f)
                f.flush()
                os.fsync(f.fileno())
        if jogo_aberto() or _impressao(alvo, False) != atual:
            raise ErroSave(t('rest_reserva_alterada'))
        _gravar_com_seguranca(arquivo, conteudo, Save)
        if _impressao(alvo, False) != esperado:
            raise ErroSave(t('erro_pos_gravacao'))
    if retomar:
        confirmar_operacao(raiz, item)
    else:
        _concluir_operacao(raiz, item)


@registro.medir('restaurar save completo')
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
    if not os.path.isfile(arquivo_missoes):
        raise ErroSave(t('erro_backup_save_invalido'))
    Save.abrir(arquivo_missoes)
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
    estado_anterior = _impressao(antes.pasta_arquivos, True)
    estado_novo = _impressao(novo, True)
    item = _iniciar_operacao(save, raiz, True, estado_anterior, estado_novo, antes.pasta_arquivos,
                             backup.pasta_arquivos, 'save')
    if jogo_aberto() or _impressao(alvo, True) != estado_anterior:
        _apagar_sem_erro(novo)
        _desistir_antes_de_gravar(raiz, item)     # o save não foi tocado: não deixa pendência
        raise ErroSave(t('rest_reserva_alterada'))
    try:
        renomear(alvo, anterior)
    except OSError as e:
        _apagar_sem_erro(novo)
        _encerrar_se_inalterada(raiz, item)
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
        _encerrar_se_inalterada(raiz, item)
        registro.log(t('texto_cotw_core_1406'))
        if isinstance(e, ErroSave):
            raise
        raise ErroSave(t('erro_pasta_em_uso', erro=e), original=e, caminho=alvo)
    if not _apagar_sem_erro(anterior):
        antes.sobra_nao_apagada = anterior   # fica guardada como backup na próxima vez
    confirmar_operacao(raiz, item)
    registro.log(t('texto_cotw_core_1412'))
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


@registro.medir('resetar mapas')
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
    gravar_missoes(save, novo_bytes, lambda c: conferir_resultado(original, c, raw_esperado, chaves),
                   raiz_backups, backup, 'reset', original=original)
    registrar_historico(save, raiz_backups, 'reset', chaves=chaves)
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
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=os.path.dirname(caminho), delete=False) as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
        temporario = f.name
    try:
        os.replace(temporario, caminho)
    finally:
        if os.path.exists(temporario):
            os.unlink(temporario)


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
            visiveis = _total_visivel(k)
            if visiveis:
                total = min(total, visiveis)   # anotações antigas contavam também as missões internas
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
#   acao = 'reset' | 'secundarias' | 'voltar' | 'restaurar_missoes' | 'backup_save' | 'restaurar_save'
# Saves mexidos antes da 1.0 não têm o arquivo: na primeira leitura ele é montado com os
# backups que ainda existem (cada mudança sempre fez um backup antes).
# ---------------------------------------------------------------------------

LIMITE_HISTORICO = 500


def _arquivo_historico(save, raiz):
    return os.path.join(pasta_do_save_no_programa(save, raiz), 'historico.json')


def _historico_dos_backups(save, raiz):
    itens = []
    acoes = {'reset': 'reset', 'voltar': 'voltar', 'avancar': 'avancar', 'restauracao': 'restaurar_missoes',
             'secundarias': 'secundarias'}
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
        igual = [i for i in dados['itens'][-3:] if i.get('acao') == acao and i.get('quando', '')[:16] == item['quando'][:16]
                 and i.get('chaves', []) == item['chaves']]
        if not igual:
            dados['itens'].append(item)
        elif n is not None:
            igual[-1]['n'] = n          # o item montado do backup não sabia quantas
        dados['itens'] = dados['itens'][-LIMITE_HISTORICO:]
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, 'w', encoding='utf-8') as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
    except Exception as e:
        registro.log_erro(t('texto_cotw_core_1602'), e)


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
    if acao == 'secundarias':
        n = item.get('n')
        return t('hist_secundarias', mapas=nomes) if n is None else t('hist_secundarias_algumas', n=n, mapas=nomes)
    if acao == 'voltar':
        n = item.get('n')
        mapa = nome_do_mapa(chaves[0]) if chaves else '?'
        return t('hist_recomecar', mapa=mapa) if n == 0 else (t('hist_voltar_lote', mapas=nomes) if n is None
                                                                     else t('hist_voltar', n=n, mapa=mapa))
    if acao == 'avancar_secundarias':
        return t('hist_avancar_secundarias', n=item.get('n') or '?', mapa=nomes or '?')
    if acao == 'avancar':
        if item.get('n') is None:
            return t('hist_avancar_lote', mapas=nomes)
        return t('hist_avancar', n=item['n'], mapa=nome_do_mapa(chaves[0]) if chaves else '?')
    if acao == 'restaurar_reserva':
        return t('hist_restaurar_reserva', mapa=nomes, quando=origem or '?')
    if acao == 'restaurar_missoes':
        return t('hist_restaurar_missoes', quando=origem or '?')
    if acao == 'backup_save':
        return t('hist_backup_save')
    if acao == 'restaurar_save':
        return t('hist_restaurar_save', quando=origem or '?')
    return acao


# --- restauração de uma reserva num arquivo que o jogo já reorganizou ---

def _recusar(ok):
    if not ok:
        raise ErroSave(t('rest_reserva_incompativel'))


def _ler_tabela(raw, p, tamanho_da_entrada):
    """(buckets, nº de buckets, entradas, capacidade) de uma tabela; confere a memória dela."""
    buckets, entradas = struct.unpack_from('<I4xI', raw, p)
    largura, _, capacidade, _, _ = struct.unpack_from('<5H', raw, p + 16)
    mem_b, mem_bn, mem_e, mem_en = struct.unpack_from('<I4xQI4xQ', raw, p + 32)
    _recusar(largura and INST + buckets + 2 * largura <= len(raw))
    _recusar(INST + entradas + tamanho_da_entrada * capacidade <= len(raw) and (entradas or not capacidade))
    _recusar(mem_b in (0, buckets) and mem_e in (0, entradas))
    _recusar(mem_bn in (0, largura) and mem_en == capacidade)
    return buckets, largura, entradas, capacidade


def _conteudo_da_reserva(raw, raiz):
    """A reserva inteira sem os endereços: serve para comparar duas cópias em lugares diferentes."""
    def tabela(p, entrada):
        buckets, largura, entradas, capacidade = _ler_tabela(raw, p, entrada)
        pos = INST + entradas
        if entrada == 200:
            dentro = [(bytes(raw[pos + 200 * j:pos + 200 * j + 8]),
                       [tabela(pos + 200 * j + 8 + 64 * k, tam) for k, tam in enumerate((12, 8, 12))])
                      for j in range(capacidade)]
        else:
            dentro = bytes(raw[pos:pos + entrada * capacidade])
        return (bytes(raw[p + 16:p + 32]), bytes(raw[INST + buckets:INST + buckets + 2 * largura]), dentro)

    def no(p, fundo):
        _recusar(fundo < 60 and INST <= p <= len(raw) - NODE)
        off, n = struct.unpack_from('<I4xQ', raw, p + 80)
        _recusar(n <= (len(raw) - INST - off) // NODE)
        return (bytes(raw[p:p + 16]), tabela(p + 16, 200),
                [no(INST + off + NODE * j, fundo + 1) for j in range(n)])
    return no(raiz, 0)


def _ids_das_missoes(raw, raiz):
    off, n = struct.unpack_from('<I4xQ', raw, raiz + 80)
    _recusar(n <= (len(raw) - INST - off) // NODE)
    return [struct.unpack_from('<i', raw, INST + off + NODE * j)[0] for j in range(n)]


def _tamanho_dos_dados(raw):
    """Tamanho da instância. Logo depois dela o jogo grava 8 bytes: onde começa a corrente (12)."""
    cab = struct.unpack_from('<4s10I', raw, B)
    _recusar(cab[1] == 4 and cab[2] == 1 and cab[10] + B == len(raw) and B + cab[3] + 24 <= len(raw))
    _, _, off, tam = struct.unpack_from('<4I', raw, B + cab[3])
    _recusar(off == INST - B and off + tam + 8 == cab[3])
    _recusar(struct.unpack_from('<Q', raw, INST + tam)[0] == 12)
    return tam


def _corrente_de_ponteiros(raw):
    """Onde ficam os endereços que o jogo corrige ao abrir o save.

    Cada endereço tem 4 bytes com o destino e 4 bytes com a distância até o próximo endereço (0 = fim).
    Um endereço fora da corrente faz o jogo travar."""
    tam = _tamanho_dos_dados(raw)
    pos, out = 8, []
    while True:
        _recusar(pos + 8 <= tam)
        destino, distancia = struct.unpack_from('<II', raw, INST + pos)
        _recusar(destino < tam)
        out.append(pos)
        if not distancia:
            return out
        _recusar(distancia >= 8)
        pos += distancia


def _ponteiros_vivos(raw):
    """Os endereços em uso (os que não são zero), de todas as reservas."""
    vivos = set()

    def anotar(p):
        if struct.unpack_from('<I', raw, p)[0]:
            vivos.add(p - INST)

    def tabela(p, entrada):
        _, _, entradas, capacidade = _ler_tabela(raw, p, entrada)
        for d in (0, 8, 32, 48):
            anotar(p + d)
        if entrada == 200:
            for j in range(capacidade):
                for k, tam in enumerate((12, 8, 12)):
                    tabela(INST + entradas + 200 * j + 8 + 64 * k, tam)

    def no(p, fundo):
        _recusar(fundo < 60 and INST <= p <= len(raw) - NODE)
        tabela(p + 16, 200)
        anotar(p + 80)
        off, n = struct.unpack_from('<I4xQ', raw, p + 80)
        _recusar(n <= (len(raw) - INST - off) // NODE)
        for j in range(n):
            no(INST + off + NODE * j, fundo + 1)

    for d in (8, 16, 40, 56):
        anotar(INST + d)
    tab = Tabela(raw)
    for _, i in tab.entradas():
        no(tab.valor(i), 0)
    return vivos


def _corrente_inteira(raw):
    return _ponteiros_vivos(raw) <= set(_corrente_de_ponteiros(raw))


class _Transporte:
    """Copia a reserva do backup para o fim dos dados do save atual e acerta os endereços."""

    def __init__(self, origem, destino):
        self.origem = origem
        self.tam = _tamanho_dos_dados(destino)
        cab = struct.unpack_from('<4s10I', destino, B)
        self.inst_tab = cab[3]
        self.corrente = set(_corrente_de_ponteiros(destino))
        _recusar(_ponteiros_vivos(destino) <= self.corrente)
        # o que vem depois dos dados (lista de instâncias, tipos e nomes) só anda para a frente
        _recusar(all(not cab[i] or cab[i] >= self.inst_tab for i in (5, 7, 9)))
        self.cab = cab
        self.corpo = bytearray(destino[:INST + self.tam])
        self.fim = bytes(destino[INST + self.tam:B + self.inst_tab])
        self.cauda = bytearray(destino[B + self.inst_tab:])
        self.feitos = {}

    def reservar(self, tamanho, origem=0):
        """Lugar novo com o mesmo alinhamento do endereço original."""
        while (len(self.corpo) - INST - origem) % 16:
            self.corpo.append(0)
        lugar = len(self.corpo) - INST
        self.corpo += bytes(tamanho)
        return lugar

    def bloco(self, origem, tamanho):
        if (origem, tamanho) not in self.feitos:
            lugar = self.reservar(tamanho, origem)
            self.corpo[INST + lugar:INST + lugar + tamanho] = self.origem[INST + origem:INST + origem + tamanho]
            self.feitos[origem, tamanho] = lugar
        return self.feitos[origem, tamanho]

    def ponteiro(self, p, valor):
        struct.pack_into('<I', self.corpo, p, valor)

    def tabela(self, velha, nova, entrada):
        buckets, largura, entradas, capacidade = _ler_tabela(self.origem, velha, entrada)
        memoria_b, memoria_e = (struct.unpack_from('<I', self.origem, velha + d)[0] for d in (32, 48))
        novo_b = self.bloco(buckets, 2 * largura)
        novo_e = 0
        if capacidade:
            _recusar((entradas, entrada * capacidade) not in self.feitos)
            novo_e = self.bloco(entradas, entrada * capacidade)
            if entrada == 200:
                for j in range(capacidade):
                    for k, tam in enumerate((12, 8, 12)):
                        d = 200 * j + 8 + 64 * k
                        self.tabela(INST + entradas + d, INST + novo_e + d, tam)
        self.ponteiro(nova, novo_b)
        self.ponteiro(nova + 8, novo_e)
        self.ponteiro(nova + 32, novo_b if memoria_b else 0)
        self.ponteiro(nova + 48, novo_e if memoria_e else 0)

    def no(self, velho, novo, fundo=0):
        _recusar(fundo < 60)
        self.tabela(velho + 16, novo + 16, 200)
        off, n = struct.unpack_from('<I4xQ', self.origem, velho + 80)
        _recusar(n <= (len(self.origem) - INST - off) // NODE)
        if not n:
            self.ponteiro(novo + 80, 0)
            return
        _recusar((off, n * NODE) not in self.feitos)
        lugar = self.bloco(off, n * NODE)
        self.ponteiro(novo + 80, lugar)
        for j in range(n):
            self.no(INST + off + NODE * j, INST + lugar + NODE * j, fundo + 1)

    def terminar(self, raiz):
        while (len(self.corpo) - INST - self.tam) % 16:
            self.corpo.append(0)
        anda = len(self.corpo) - INST - self.tam
        for i in (3, 5, 7, 9, 10):
            if self.cab[i]:
                struct.pack_into('<I', self.corpo, B + 4 * i, self.cab[i] + anda)
        # a instância passa a ir até o fim dos dados novos
        struct.pack_into('<I', self.cauda, 12, len(self.corpo) - INST)
        raw = self.corpo + self.fim + self.cauda
        # refaz a corrente: os endereços de antes (menos os do registro trocado) e os novos, em ordem
        raiz -= INST
        ordem = sorted({p for p in self.corrente if not raiz <= p < raiz + NODE} | _ponteiros_vivos(raw))
        _recusar(ordem[0] == 8 and all(b - a >= 8 for a, b in zip(ordem, ordem[1:])))
        for a, b in zip(ordem, ordem[1:] + [ordem[-1]]):
            struct.pack_into('<I', raw, INST + a + 4, b - a)
        return raw


def _aumentar_campaigns(tr, chave):
    """Tabela dos mapas sem lugar livre: monta outra, com um lugar a mais, no fim dos dados."""
    raw = tr.corpo
    tab = Tabela(raw)
    entradas = tab.entradas()
    _recusar(tab.size == tab.pool and tab.free_cnt == 0)
    novo_total = tab.pool + 1
    lugar_e = tr.reservar(ENTRY * novo_total, tab.chain_off - INST)
    raw[INST + lugar_e:INST + lugar_e + ENTRY * tab.pool] = raw[tab.chain_off:tab.chain_off + ENTRY * tab.pool]
    lugar_b = tr.reservar(2 * novo_total, tab.idx_off - INST)
    cadeia = [VAZIO] * novo_total
    for k, i in entradas + [(chave, tab.pool)]:
        struct.pack_into('<iH', raw, INST + lugar_e + ENTRY * i, k, cadeia[k % novo_total])
        cadeia[k % novo_total] = i
    struct.pack_into(f'<{novo_total}H', raw, INST + lugar_b, *cadeia)
    campos = INST + 8
    tr.ponteiro(campos, lugar_b)
    tr.ponteiro(campos + 8, lugar_e)
    struct.pack_into('<5H', raw, campos + 16, novo_total, VAZIO, novo_total, 0, novo_total)
    tr.ponteiro(campos + 32, lugar_b)
    struct.pack_into('<Q', raw, campos + 40, novo_total)
    tr.ponteiro(campos + 48, lugar_e)
    struct.pack_into('<Q', raw, campos + 56, novo_total)
    return tab.pool


def _transportar_reserva(original, historico, chave):
    """Restaura a reserva mesmo que o jogo tenha reorganizado o arquivo depois do backup."""
    anteriores, atuais = dict(historico.tabela.entradas()), dict(original.tabela.entradas())
    _recusar(chave in anteriores)
    velha = historico.tabela.valor(anteriores[chave])
    if chave in atuais:
        # o jogo trava com missão faltando: a lista de missões precisa ser a mesma
        _recusar(_ids_das_missoes(original.raw, original.tabela.valor(atuais[chave]))
                 == _ids_das_missoes(historico.raw, velha))
    tr = _Transporte(historico.raw, original.raw)
    if chave in atuais:
        indice = atuais[chave]
    else:
        tab = Tabela(tr.corpo)
        if tab.first_free != VAZIO and tab.free_cnt:
            indice = tab.first_free
            _recusar(indice < tab.pool)
            struct.pack_into('<i', tr.corpo, tab.chain_off + ENTRY * indice, chave)
            tab.reativar(chave, indice)
        else:
            indice = _aumentar_campaigns(tr, chave)
    nova = Tabela(tr.corpo).valor(indice)
    tr.corpo[nova:nova + NODE] = historico.raw[velha:velha + NODE]
    tr.no(velha, nova)
    raw = tr.terminar(nova)
    conteudo = montar_arquivo(original.cabecalho, raw)

    # confere: a reserva ficou igual à do backup e as outras continuam iguais às de agora
    novo = Save(conteudo)
    onde = dict(novo.tabela.entradas())
    if novo.raw != raw or sorted(onde) != sorted(set(atuais) | {chave}) or not _corrente_inteira(novo.raw):
        raise ErroSave(t('erro_conferencia', codigo='R4'))
    for k, i in onde.items():
        fonte = historico if k == chave else original
        esperado = _conteudo_da_reserva(fonte.raw, fonte.tabela.valor((anteriores if k == chave else atuais)[k]))
        if _conteudo_da_reserva(novo.raw, novo.tabela.valor(i)) != esperado:
            raise ErroSave(t('erro_conferencia', codigo='R5'))
    return conteudo


def montar_restauracao_reserva(original, historico, chave):
    """Restaura uma reserva: no mesmo lugar, se der; senão, levando os dados para um lugar novo."""
    try:
        conteudo = _restaurar_no_lugar(original, historico, chave)
        novo = Save(conteudo)
        onde, era = dict(novo.tabela.entradas()), dict(historico.tabela.entradas())
        # as anotações guardam outros endereços: só vale se a reserva inteira ficou igual à do backup
        if _conteudo_da_reserva(novo.raw, novo.tabela.valor(onde[chave])) == _conteudo_da_reserva(
                historico.raw, historico.tabela.valor(era[chave])) and _corrente_inteira(novo.raw):
            return conteudo
    except (ErroSave, struct.error):
        pass
    try:
        return _transportar_reserva(original, historico, chave)
    except (struct.error, RecursionError, MemoryError) as e:
        raise ErroSave(t('rest_reserva_incompativel'), original=e)


def _restaurar_no_lugar(original, historico, chave):
    """Restaura a reserva quando o layout de seus registros continua compatível."""
    tabela, antiga = original.tabela, historico.tabela
    atuais = dict(tabela.entradas())
    anteriores = dict(antiga.entradas())
    indice = anteriores.get(chave)
    if indice is None or indice >= tabela.pool or tabela.key(indice) != chave:
        raise ErroSave(t('rest_reserva_incompativel'))
    if chave in atuais and atuais[chave] != indice:
        raise ErroSave(t('rest_reserva_incompativel'))
    if indice in {i for k, i in atuais.items() if k != chave}:
        raise ErroSave(t('rest_reserva_incompativel'))

    origem, destino = historico.raw, original.raw

    def regioes(raw, raiz):
        """Localiza os registros e as tabelas de anotações da reserva."""
        pilha, visitados, intervalos = [raiz], set(), {}
        while pilha:
            pos = pilha.pop()
            if pos in visitados or not INST <= pos <= len(raw) - NODE:
                raise ErroSave(t('rest_reserva_incompativel'))
            visitados.add(pos)
            off, n = struct.unpack_from('<I4xQ', raw, pos + 80)
            base = INST + off
            if n > (len(raw) - base) // NODE and n:
                raise ErroSave(t('rest_reserva_incompativel'))
            pilha.extend(base + j * NODE for j in range(n))
            tab = pos + 16
            buckets, entradas = struct.unpack_from('<I4xI', raw, tab)
            largura, _, capacidade, _, _ = struct.unpack_from('<5H', raw, tab + 16)
            estruturas = [(pos, 0, NODE)]
            for endereco, tamanho in ((buckets, 2 * largura), (entradas, 200 * capacidade)):
                if tamanho:
                    inicio = INST + endereco
                    if not endereco or inicio + tamanho > len(raw):
                        raise ErroSave(t('rest_reserva_incompativel'))
                    estruturas.append((inicio, 1, tamanho))
            for inicio, tipo, tamanho in estruturas:
                if inicio in intervalos:
                    raise ErroSave(t('rest_reserva_incompativel'))
                intervalos[inicio] = (tipo, tamanho)
        return intervalos

    raiz = tabela.valor(indice)
    if raiz != antiga.valor(indice):
        raise ErroSave(t('rest_reserva_incompativel'))
    antes, depois = regioes(destino, raiz), regioes(origem, raiz)
    if antes != depois:
        raise ErroSave(t('rest_reserva_incompativel'))

    blocos = sorted((pos, pos + tamanho) for pos, (_, tamanho) in antes.items())
    if any(fim > seguinte for (_, fim), (seguinte, _) in zip(blocos, blocos[1:])):
        raise ErroSave(t('rest_reserva_incompativel'))
    protegidas = [(0, INST + 40), (tabela.idx_off, tabela.idx_off + 2 * tabela.length)]
    for slot in range(tabela.pool):
        pos = tabela.valor(slot)
        protegidas.append((pos - 8, pos if slot == indice else pos + NODE))
    for outra, slot in atuais.items():
        if outra != chave:
            protegidas.extend((pos, pos + tamanho)
                              for pos, (_, tamanho) in regioes(destino, tabela.valor(slot)).items())
    protegidas.sort()
    pos_protegida = 0
    for inicio, fim in blocos:
        if destino[inicio:fim] == origem[inicio:fim]:
            continue
        while pos_protegida < len(protegidas) and protegidas[pos_protegida][1] <= inicio:
            pos_protegida += 1
        if pos_protegida < len(protegidas) and protegidas[pos_protegida][0] < fim:
            raise ErroSave(t('rest_reserva_incompativel'))

    raw = bytearray(destino)
    for pos, (tipo, tamanho) in antes.items():
        a, b = destino[pos:pos + tamanho], origem[pos:pos + tamanho]
        # IDs, memória e ponteiros dos nós precisam continuar no mesmo lugar.
        if tipo == 0 and (a[:4], a[10:34], a[36:38], a[42:]) != (b[:4], b[10:34], b[36:38], b[42:]):
            raise ErroSave(t('rest_reserva_incompativel'))
        raw[pos:pos + tamanho] = b
    if chave not in atuais:
        Tabela(raw).reativar(chave, indice)
    conteudo = montar_arquivo(original.cabecalho, raw)
    novo = Save(conteudo)
    if novo.chaves != sorted(set(atuais) | {chave}) or novo.raw != raw:
        raise ErroSave(t('erro_conferencia', codigo='R3'))
    return conteudo


@registro.medir('restaurar uma reserva')
def restaurar_reserva(save, backup, raiz, chave):
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    atual = Save.abrir(save.arquivo)
    conteudo = montar_restauracao_reserva(atual, Save.abrir(backup.arquivo), chave)
    anterior = fazer_backup(save, raiz, 'restauracao', chaves=(chave,), origem=backup.quando,
                            manter=(backup.pasta,))
    if jogo_aberto():
        raise ErroSave(t('erro_jogo_aberto'))
    if Save.abrir(save.arquivo).dados != atual.dados:
        raise ErroSave(t('rest_reserva_alterada'))
    gravar_missoes(save, conteudo, Save, raiz, anterior, 'restaurar_reserva', original=atual)
    registrar_historico(save, raiz, 'restaurar_reserva', chaves=(chave,), origem=backup.quando)
    return anterior


@registro.medir('restaurar todas as reservas')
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
    if novo_backup is None:
        raise ErroSave(t('erro_backup_save_invalido'))
    gravar_missoes(save, conteudo, conferir, raiz_backups, novo_backup, 'restaurar_missoes')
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
