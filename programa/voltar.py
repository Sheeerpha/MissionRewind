"""'Voltar missões da história' de um mapa (validado no jogo em 20/11/2026, Rancho del Arroyo e Revontuli).

A missão escolhida e todas as que dependem dela (inclusive secundárias e gatilhos invisíveis)
voltam ao estado do modelo zerado: os estados de cada registro são copiados do modelo e as
tabelas de anotações (ValueOccurrences) são esvaziadas no lugar. O tamanho do arquivo não muda
e nenhuma outra missão ou mapa é tocado. O próprio jogo inicia a missão de onde se recomeça.

Segurança: só volta missões cujo modelo tem exatamente os mesmos registros (Ids, na mesma
ordem) que o save; se uma atualização do jogo mudou a missão, ela é recusada.
"""
import datetime
import struct
from dataclasses import dataclass, field

import cotw_core as core
import dados_missoes
import registro
from idiomas import t

VO = 16            # tabela ValueOccurrences dentro do MissionSaveData_1
CHAIN_VO = 200     # tamanho de cada entrada da tabela de anotações

_dados = None


def dados():
    global _dados
    if _dados is None:
        _dados = dados_missoes.carregar()
    return _dados


def mapa_suportado(chave):
    return str(chave) in dados()


# ---------------------------------------------------------------- leitura
def _u(fmt, raw, p):
    return struct.unpack_from('<' + fmt, raw, p)


def _filhos(raw, p):
    fo, n = _u('I', raw, p + 80)[0], _u('Q', raw, p + 88)[0]
    if core.INST + fo + n * core.NODE > len(raw):
        raise core.ErroSave(t('erro_tabela', codigo='V1'))
    return [core.INST + fo + core.NODE * k for k in range(n)]


def raiz_do_mapa(save_obj, chave):
    tab = save_obj.tabela
    for k, c in tab.entradas():
        if k == chave:
            return tab.valor(c)
    return None


def missoes_no_save(save_obj, chave):
    """{id: posição do registro da missão} na ordem do save."""
    p = raiz_do_mapa(save_obj, chave)
    if p is None:
        return {}
    return {_u('i', save_obj.raw, f)[0]: f for f in _filhos(save_obj.raw, p)}


def arvore(raw, p):
    """Registros da missão em pré-ordem: [(posição, id, n_filhos), ...]."""
    out = []

    def andar(q):
        fs = _filhos(raw, q)
        out.append((q, _u('i', raw, q)[0], len(fs)))
        for f in fs:
            andar(f)
    andar(p)
    return out


# ---------------------------------------------------------------- plano
@dataclass
class Missao:
    id: int
    tipo: str            # 'M' história, 'S' secundária
    visivel: bool
    deps: list
    nome_hash: int
    estado: int = 0      # CompletionState no save (0, 2, 4...)


@dataclass
class Plano:
    chave: int
    historia: list                    # missões da história (visíveis), na ordem do jogo
    indice_atual: int                 # posição da missão atual na história (== len se concluída)
    candidatas: list = field(default_factory=list)  # posições já feitas antes da atual (da mais recente para trás)
    missoes: dict = field(default_factory=dict)     # id -> Missao (todas do mapa presentes no save)
    dependentes: dict = field(default_factory=dict)

    @property
    def concluida(self):
        return self.indice_atual >= len(self.historia)

    @property
    def maximo(self):
        return len(self.candidatas)

    @property
    def minimo(self):
        """0 quando dá para recomeçar só a missão atual (em andamento) do começo; senão 1."""
        return 0 if self.atual is not None and self.atual.estado == core.EM_ANDAMENTO else 1

    @property
    def atual(self):
        return None if self.concluida else self.historia[self.indice_atual]

    def alvo(self, n):
        """Missão da história de onde se recomeça ao voltar n (0 = a própria missão atual, do começo)."""
        if n == 0:
            return self.atual if self.minimo == 0 else None
        return self.historia[self.candidatas[n - 1]] if 1 <= n <= self.maximo else None

    def conjunto(self, n):
        """Ids que voltam ao modelo ao voltar n.

        n = 0: só a missão atual (e o que depende dela). n >= 1: o alvo, TODAS as missões da história
        depois dele (na linha do tempo, tudo à direita volta, mesmo em mapas com duas histórias) e
        tudo que depende de qualquer uma delas."""
        alvo = self.alvo(n)
        if alvo is None:
            return []
        pilha = [alvo.id] if n == 0 else [m.id for m in self.historia[self.candidatas[n - 1]:]]
        out = set()
        while pilha:
            i = pilha.pop()
            if i in out:
                continue
            out.add(i)
            pilha.extend(self.dependentes.get(i, ()))
        return [i for i in self.missoes if i in out]

    def historia_que_volta(self, n):
        ids = set(self.conjunto(n))
        return [m for m in self.historia if m.id in ids and m.estado in (core.EM_ANDAMENTO, core.CONCLUIDA)]

    def secundarias_que_voltam(self, n):
        """Secundárias com progresso que voltam junto (visíveis)."""
        return [self.missoes[i] for i in self.conjunto(n)
                if self.missoes[i].tipo == 'S' and self.missoes[i].visivel
                and self.missoes[i].estado in (core.EM_ANDAMENTO, core.CONCLUIDA)]

    def posicao(self, missao):
        return self.historia.index(missao) + 1


def ordem_de_jogo(missoes):
    """Missões na ordem em que são jogadas: cada uma depois das que ela exige.

    A lista do jogo não está nessa ordem em alguns mapas (em Layton Lake as 3 primeiras missões
    ficam no fim). Ordena pelas dependências (inclusive via gatilhos invisíveis); entre missões
    livres ao mesmo tempo, mantém a ordem do jogo."""
    import heapq
    pos = {mid: i for i, mid in enumerate(missoes)}
    faltam = {mid: sum(1 for d in m.deps if d in missoes) for mid, m in missoes.items()}
    dependentes = {}
    for mid, m in missoes.items():
        for d in m.deps:
            if d in missoes:
                dependentes.setdefault(d, []).append(mid)
    fila = [pos[mid] for mid, n in faltam.items() if n == 0]
    heapq.heapify(fila)
    ids = list(missoes)
    out, vistos = [], set()
    while fila:
        mid = ids[heapq.heappop(fila)]
        out.append(missoes[mid])
        vistos.add(mid)
        for dep in dependentes.get(mid, ()):
            faltam[dep] -= 1
            if faltam[dep] == 0:
                heapq.heappush(fila, pos[dep])
    # ciclo (não deveria existir): o que sobrou vai no fim, na ordem do jogo
    out += [m for mid, m in missoes.items() if mid not in vistos]
    return out


def planejar(save_obj, chave):
    """Plano de 'voltar missões' para um mapa, ou None se o mapa não tem dados (ou não está no save)."""
    d = dados().get(str(chave))
    presentes = missoes_no_save(save_obj, chave)
    if d is None or not presentes:
        return None
    raw = save_obj.raw
    missoes = {}
    for mid, tipo, vis, deps, h in d['missoes']:
        if mid in presentes:
            missoes[mid] = Missao(mid, tipo, bool(vis), deps, h, raw[presentes[mid] + 9])
    # mantém a ordem do jogo
    dependentes = {}
    for m in missoes.values():
        for dp in m.deps:
            dependentes.setdefault(dp, set()).add(m.id)
    historia = [m for m in ordem_de_jogo(missoes) if m.tipo == 'M' and m.visivel]
    if not historia:
        return None
    andamento = [i for i, m in enumerate(historia) if m.estado == core.EM_ANDAMENTO]
    if andamento:
        atual = andamento[-1]
    else:
        nao_feitas = [i for i, m in enumerate(historia) if m.estado != core.CONCLUIDA]
        atual = nao_feitas[0] if nao_feitas else len(historia)
    feitas = [i for i in range(atual - 1, -1, -1) if historia[i].estado in (core.CONCLUIDA, core.EM_ANDAMENTO)]
    return Plano(chave, historia, atual, feitas, missoes, dependentes)


def _intocada(raw, arv):
    """Nenhum registro da missão tem progresso (nada concluído, em andamento ou anotado)."""
    return all(_u('i', raw, q + 4)[0] == 0 and raw[q + 9] == 0 and _u('5H', raw, q + VO + 16)[4] == 0
               for q, _i, _nf in arv)


def motivo_da_missao(save_obj, plano, posicao):
    """Por que a missão da história nessa posição não pode ser alvo: None, 'primeira' ou 'mudou'."""
    if posicao not in plano.candidatas:
        return None
    n = plano.candidatas.index(posicao) + 1
    return motivo_do_limite(save_obj, plano, n) if problemas(save_obj, plano, n) else None


def problemas(save_obj, plano, n):
    """Lista de (id, motivo) que impedem voltar n. motivo: 'sem_modelo' ou 'mudou'."""
    d = dados()[str(plano.chave)]
    presentes = missoes_no_save(save_obj, plano.chave)
    out = []
    for mid in plano.conjunto(n):
        modelo = d['modelos'].get(str(mid))
        arv = arvore(save_obj.raw, presentes[mid])
        if _intocada(save_obj.raw, arv):
            continue                # nunca foi mexida: não há o que voltar nela
        if modelo is None:
            out.append((mid, 'sem_modelo'))
            continue
        ids_save = [(i, nf) for _, i, nf in arv]
        ids_modelo = [(modelo[k], modelo[k + 4]) for k in range(0, len(modelo), 5)]
        if ids_save != ids_modelo:
            out.append((mid, 'mudou'))
    return out


def missoes_mudadas(save_obj, chave):
    """Ids das missões do mapa cujas etapas não batem com as da versão atual do jogo (o modelo):
    o jogo mudou essas missões numa atualização depois que o save as registrou."""
    d = dados().get(str(chave))
    if not d:
        return []
    out = []
    for mid, p in missoes_no_save(save_obj, chave).items():
        modelo = d['modelos'].get(str(mid))
        if modelo is None:
            continue
        ids_save = [(i, nf) for _, i, nf in arvore(save_obj.raw, p)]
        ids_modelo = [(modelo[k], modelo[k + 4]) for k in range(0, len(modelo), 5)]
        if ids_save != ids_modelo:
            out.append(mid)
    return out


def maximo_seguro(save_obj, plano):
    """Maior n (a partir de 1, sem pular) que pode ser voltado com segurança."""
    n = 0
    while n < plano.maximo and not problemas(save_obj, plano, n + 1):
        n += 1
    return n


def motivo_do_limite(save_obj, plano, n):
    """Por que não dá para voltar n: 'primeira' (missão inicial do mapa, sem modelo zerado, porque o
    jogo já mexe nela ao entrar) ou 'mudou' (missão mudou numa atualização do jogo)."""
    erros = problemas(save_obj, plano, n)
    return 'primeira' if erros and all(m == 'sem_modelo' for _, m in erros) else 'mudou'


def minimo_seguro(save_obj, plano):
    """0 se dá para recomeçar só a missão atual com segurança; senão 1."""
    return 0 if plano.minimo == 0 and not problemas(save_obj, plano, 0) else 1


# ---------------------------------------------------------------- escrita
def _esvaziar_vo(raw, no):
    """Tabela de anotações do registro: sem entradas, toda a memória vira lista de livres."""
    tab = no + VO
    hl, ffc, pool, livres, tam = _u('5H', raw, tab + 16)
    if tam == 0:
        return 0
    buckets, chains = core.INST + _u('I', raw, tab)[0], core.INST + _u('I', raw, tab + 8)[0]
    if buckets + 2 * hl > len(raw) or chains + CHAIN_VO * pool > len(raw):
        raise core.ErroSave(t('erro_tabela', codigo='V2'))
    for b in range(hl):
        struct.pack_into('<H', raw, buckets + 2 * b, core.VAZIO)
    for i in range(pool):
        struct.pack_into('<H', raw, chains + CHAIN_VO * i + 4, i + 1 if i + 1 < pool else core.VAZIO)
    struct.pack_into('<HHH', raw, tab + 18, 0, pool, pool)   # FirstFreeChain, ChainPoolSize, ChainPoolFreeCount
    struct.pack_into('<H', raw, tab + 24, 0)                  # Size
    return tam


def montar(save_obj, plano, n):
    """Devolve (bytes do novo arquivo, raw esperado, ids voltados)."""
    erros = problemas(save_obj, plano, n)
    if erros:
        raise core.ErroSave(t('erro_voltar_mudou'))
    d = dados()[str(plano.chave)]
    raw = bytearray(save_obj.raw)
    presentes = missoes_no_save(save_obj, plano.chave)
    ids = plano.conjunto(n)
    for mid in ids:
        arv = arvore(raw, presentes[mid])
        modelo = d['modelos'].get(str(mid))
        if _intocada(raw, arv) and (modelo is None or len(modelo) != 5 * len(arv)):
            continue
        for k, (q, _i, _nf) in enumerate(arv):
            done, track, comp = modelo[5 * k + 1:5 * k + 4]
            struct.pack_into('<iBB', raw, q + 4, done, track, comp)
            _esvaziar_vo(raw, q)
    return core.montar_arquivo(save_obj.cabecalho, raw), bytes(raw), ids


def conferir(original, novo_bytes, raw_esperado):
    novo = core.Save(novo_bytes)
    if bytes(novo.raw) != raw_esperado:
        raise core.ErroSave(t('erro_conferencia', codigo='V3'))
    if len(novo.raw) != len(original.raw) or novo.chaves != original.chaves:
        raise core.ErroSave(t('erro_conferencia', codigo='V4'))
    return novo


@registro.medir('voltar missões')
def voltar_missoes(save, chave, n, raiz_backups):
    """Faz backup das missões, volta n missões da história do mapa, confere e grava. Devolve o Backup."""
    if core.jogo_aberto():
        raise core.ErroSave(t('erro_jogo_aberto'))
    original = core.Save.abrir(save.arquivo)
    plano = planejar(original, chave)
    if plano is None or plano.alvo(n) is None:
        raise core.ErroSave(t('erro_voltar_invalido'))
    novo_bytes, raw_esperado, ids = montar(original, plano, n)
    conferir(original, novo_bytes, raw_esperado)
    backup = core.fazer_backup(save, raiz_backups, 'voltar', chaves=(chave,), n=n)
    core.gravar_missoes(save, novo_bytes, lambda c: conferir(original, c, raw_esperado), raiz_backups, backup, 'voltar', original=original)
    core.registrar_historico(save, raiz_backups, 'voltar', chaves=(chave,), n=n)
    registro.log(f'Voltar missões: {core.nome_do_mapa(chave)}, {n} da história, {len(ids)} missões ao modelo '
                 f'({datetime.datetime.now():%H:%M:%S}).')
    return backup


# ---------------------------------------------------------------- 1.2: resetar só as secundárias
# Nenhuma missão da história depende de uma secundária (conferido nos 19 mapas): voltar TODAS as
# secundárias de um mapa ao modelo zerado não mexe na história. Junto voltam os registros que
# dependem delas (só secundárias ou gatilhos invisíveis). Se alguma missão da história aparecer
# nesse conjunto (um mapa novo diferente), o mapa é recusado.

def _fecho(plano, inicio):
    """Os ids de 'inicio' e tudo que depende deles (em qualquer profundidade)."""
    pilha, out = list(inicio), set()
    while pilha:
        i = pilha.pop()
        if i in out:
            continue
        out.add(i)
        pilha.extend(plano.dependentes.get(i, ()))
    return out


def secundarias_do_mapa(save_obj, chave, escolhidas=None):
    """Ids que voltam ao resetar as secundárias do mapa (lista vazia: o mapa não tem secundárias).
    'escolhidas' = só essas secundárias (e o que depende delas); None = todas.
    Levanta ErroSave se o conjunto pegaria alguma missão da história."""
    plano = planejar(save_obj, chave)
    if plano is None:
        return []
    visiveis = [m.id for m in plano.missoes.values() if m.tipo == 'S' and m.visivel]
    if escolhidas is not None:
        if any(i not in visiveis for i in escolhidas):
            raise core.ErroSave(t('erro_secundarias_historia'))
        visiveis = [i for i in visiveis if i in set(escolhidas)]
    out = _fecho(plano, visiveis)
    if any(plano.missoes[i].tipo == 'M' and plano.missoes[i].visivel for i in out):
        raise core.ErroSave(t('erro_secundarias_historia'))
    return [i for i in plano.missoes if i in out]


@dataclass
class ItemSecundaria:
    """Uma secundária na lista "Escolher quais" (só as começadas ou concluídas aparecem)."""
    missao: Missao
    junto: list                 # outras secundárias com progresso que voltam junto com esta (dependem dela)
    pode: bool                  # False: alguma parte mudou numa atualização ou pegaria a história

    @property
    def id(self):
        return self.missao.id


def lista_secundarias(save_obj, chave):
    """Grupos de secundárias com progresso, para escolher quais resetar.

    Cada grupo é uma "corrente": secundárias ligadas entre si (uma libera a outra). Dentro do
    grupo, na ordem em que são jogadas. Marcar uma secundária leva junto as que dependem dela,
    então a corrente nunca fica com um pedaço depois sem o pedaço de antes."""
    plano = planejar(save_obj, chave)
    if plano is None:
        return []
    raw = save_obj.raw
    presentes = missoes_no_save(save_obj, chave)
    visiveis = {m.id: m for m in plano.missoes.values() if m.tipo == 'S' and m.visivel}
    if not visiveis:
        return []
    ordem = [m.id for m in ordem_de_jogo(plano.missoes) if m.id in visiveis]
    progresso = {i for i in visiveis if not _intocada(raw, arvore(raw, presentes[i]))}
    pai = {i: i for i in visiveis}

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    fechos = {}
    for i in visiveis:
        fechos[i] = _fecho(plano, [i])
        for j in fechos[i]:
            if j in visiveis:
                pai[raiz(j)] = raiz(i)
    grupos = {}
    for i in ordem:
        if i not in progresso:
            continue
        f = fechos[i]
        pode = (not any(plano.missoes[j].tipo == 'M' and plano.missoes[j].visivel for j in f)
                and not _problemas_dos_ids(save_obj, chave, [j for j in plano.missoes if j in f]))
        junto = [j for j in ordem if j in f and j != i and j in progresso]
        grupos.setdefault(raiz(i), []).append(ItemSecundaria(visiveis[i], junto, pode))
    return list(grupos.values())


def _problemas_dos_ids(save_obj, chave, ids):
    d = dados()[str(chave)]
    presentes = missoes_no_save(save_obj, chave)
    out = []
    for mid in ids:
        modelo = d['modelos'].get(str(mid))
        arv = arvore(save_obj.raw, presentes[mid])
        if _intocada(save_obj.raw, arv):
            continue
        if modelo is None:
            out.append((mid, 'sem_modelo'))
            continue
        ids_save = [(i, nf) for _, i, nf in arv]
        ids_modelo = [(modelo[k], modelo[k + 4]) for k in range(0, len(modelo), 5)]
        if ids_save != ids_modelo:
            out.append((mid, 'mudou'))
    return out


def situacao_secundarias(save_obj, chave):
    """('ok', feitas, total) | ('sem', 0, 0) sem secundárias | ('nada', 0, total) nenhuma com
    progresso | ('mudou', feitas, total) o jogo mudou alguma delas (só o Resetar tudo serve)."""
    try:
        ids = secundarias_do_mapa(save_obj, chave)
    except core.ErroSave:
        return 'mudou', 0, 0
    plano = planejar(save_obj, chave) if ids else None
    if not ids or plano is None:
        return 'sem', 0, 0
    visiveis = [m for m in plano.missoes.values() if m.tipo == 'S' and m.visivel]
    feitas = sum(m.estado == core.CONCLUIDA for m in visiveis)   # igual à linha "Sec." da lista
    if _problemas_dos_ids(save_obj, chave, ids):
        return 'mudou', feitas, len(visiveis)
    presentes = missoes_no_save(save_obj, chave)
    if all(_intocada(save_obj.raw, arvore(save_obj.raw, presentes[i])) for i in ids):
        return 'nada', 0, len(visiveis)
    return 'ok', feitas, len(visiveis)


def _montar_ids(raw, save_obj, chave, ids):
    """Grava em 'raw' os estados do modelo zerado para os ids (e esvazia as anotações)."""
    d = dados()[str(chave)]
    presentes = missoes_no_save(save_obj, chave)
    for mid in ids:
        arv = arvore(raw, presentes[mid])
        modelo = d['modelos'].get(str(mid))
        if _intocada(raw, arv) and (modelo is None or len(modelo) != 5 * len(arv)):
            continue
        for k, (q, _i, _nf) in enumerate(arv):
            done, track, comp = modelo[5 * k + 1:5 * k + 4]
            struct.pack_into('<iBB', raw, q + 4, done, track, comp)
            _esvaziar_vo(raw, q)


def secundarias_com_progresso(save_obj, chave, ids):
    """Dos ids, as secundárias visíveis que tinham progresso (as que a pessoa vê voltar)."""
    plano = planejar(save_obj, chave)
    presentes = missoes_no_save(save_obj, chave)
    return [i for i in ids if plano and i in plano.missoes and plano.missoes[i].tipo == 'S'
            and plano.missoes[i].visivel and not _intocada(save_obj.raw, arvore(save_obj.raw, presentes[i]))]


def _como_escolha(chaves):
    """Lista de chaves (todas as secundárias) ou {chave: secundárias escolhidas ou None}."""
    return dict(chaves) if isinstance(chaves, dict) else {k: None for k in chaves}


def montar_secundarias(save_obj, chaves):
    """Devolve (bytes do novo arquivo, raw esperado, {chave: ids voltados}).
    'chaves' = lista de mapas (todas as secundárias) ou {chave: secundárias escolhidas ou None}."""
    raw = bytearray(save_obj.raw)
    voltados = {}
    for chave, escolhidas in _como_escolha(chaves).items():
        if escolhidas is not None and not escolhidas:
            raise core.ErroSave(t('erro_sem_secundarias', mapa=core.nome_do_mapa(chave)))
        ids = secundarias_do_mapa(save_obj, chave, escolhidas)
        if not ids:
            raise core.ErroSave(t('erro_sem_secundarias', mapa=core.nome_do_mapa(chave)))
        if _problemas_dos_ids(save_obj, chave, ids):
            raise core.ErroSave(t('erro_secundarias_mudou', mapa=core.nome_do_mapa(chave)))
        _montar_ids(raw, save_obj, chave, ids)
        voltados[chave] = ids
    return core.montar_arquivo(save_obj.cabecalho, raw), bytes(raw), voltados


@registro.medir('resetar secundárias')
def resetar_secundarias(save, chaves, raiz_backups):
    """Faz backup das missões, volta todas as secundárias dos mapas ao começo, confere e grava."""
    if core.jogo_aberto():
        raise core.ErroSave(t('erro_jogo_aberto'))
    escolha = _como_escolha(chaves)
    if not escolha:
        raise core.ErroSave(t('selecione_mapa'))
    chaves = tuple(escolha)
    original = core.Save.abrir(save.arquivo)
    novo_bytes, raw_esperado, voltados = montar_secundarias(original, escolha)
    conferir(original, novo_bytes, raw_esperado)
    backup = core.fazer_backup(save, raiz_backups, 'secundarias', chaves=chaves)
    core.gravar_missoes(save, novo_bytes, lambda c: conferir(original, c, raw_esperado), raiz_backups, backup,
                        'secundarias', original=original)
    n = None
    if any(e is not None for e in escolha.values()):      # só algumas: o histórico diz quantas
        n = sum(len(secundarias_com_progresso(original, k, ids)) for k, ids in voltados.items())
    core.registrar_historico(save, raiz_backups, 'secundarias', chaves=chaves, n=n)
    registro.log('Secundárias resetadas: ' + ', '.join(f'{core.nome_do_mapa(k)} ({len(v)} registros)'
                                                      for k, v in voltados.items()))
    return backup
