"""Avançar missões de um mapa em modo dev.

O contrário do "voltar": as próximas n missões da história (a partir da atual) e os gatilhos
invisíveis de que elas dependem passam para o estado de CONCLUÍDA. Os estados de cada registro
vêm de um modelo de missão concluída (dados_concluidas.py: tirado de saves reais, só números);
sem modelo, usa um padrão (missão e todas as etapas = concluídas). As tabelas de anotações
(ValueOccurrences) não são tocadas e o tamanho do arquivo não muda. No modo História, secundárias visíveis são preservadas. No modo Secundárias, a história é
preservada e só se usam modelos compatíveis, seguindo a ordem dos pré-requisitos.
Nenhum dos modos dá recompensas (dinheiro, XP, itens): são para testes.

Só aparece no modo dev (palavra secreta digitada na janela principal; nada no app fala dele).
"""
import datetime
import struct

import cotw_core as core
import registro
import voltar
from idiomas import t

CONCLUIDA = 4
_modelos = None


def modelos():
    global _modelos
    if _modelos is None:
        import dados_concluidas
        _modelos = dados_concluidas.carregar()
    return _modelos


def _ids_do_modelo(modelo):
    return [(modelo[k], modelo[k + 4]) for k in range(0, len(modelo), 5)]


def alvos(save_obj, chave, n):
    """Ids que serão concluídos ao avançar n: a história a partir da atual + gatilhos invisíveis."""
    plano = voltar.planejar(save_obj, chave)
    if plano is None or n <= 0:
        return []
    historia = plano.historia[plano.indice_atual:plano.indice_atual + n]
    ids_historia = {m.id for m in historia}
    out, pilha, vistos = [], [m.id for m in historia], set()
    while pilha:
        mid = pilha.pop()
        if mid in vistos or mid not in plano.missoes:
            continue
        vistos.add(mid)
        m = plano.missoes[mid]
        if mid not in ids_historia and m.visivel:
            continue                       # secundária (ou história anterior) visível: não mexe
        if m.estado != CONCLUIDA:
            out.append(mid)
        pilha.extend(m.deps)
    ordem = list(plano.missoes)
    return sorted(out, key=ordem.index)


def maximo(save_obj, chave):
    """Quantas missões da história ainda faltam no mapa."""
    plano = voltar.planejar(save_obj, chave)
    return 0 if plano is None else len(plano.historia) - plano.indice_atual


def historia_que_avanca(save_obj, chave, n):
    """Missões da história (visíveis) que serão concluídas, na ordem de jogo."""
    plano = voltar.planejar(save_obj, chave)
    if plano is None:
        return []
    return plano.historia[plano.indice_atual:plano.indice_atual + n]


def secundarias_disponiveis(save_obj, chave, modelos_concluidos=None, *, experimental=False):
    """Planeja as secundárias compatíveis em ordem de pré-requisitos."""
    plano = voltar.planejar(save_obj, chave)
    if plano is None:
        return []
    do_mapa = (modelos() if modelos_concluidos is None else modelos_concluidos).get(str(chave), {})
    presentes = voltar.missoes_no_save(save_obj, chave)
    candidatas = []
    concluidas = {m.id for m in plano.missoes.values() if m.estado == CONCLUIDA}
    for missao in plano.missoes.values():
        if missao.tipo != 'S' or not missao.visivel or missao.id in concluidas:
            continue
        modelo = do_mapa.get(str(missao.id))
        if experimental or (modelo and _ids_do_modelo(modelo) == [(i, nf) for _, i, nf in voltar.arvore(save_obj.raw, presentes[missao.id])]):
            candidatas.append(missao)
    prontas = []
    while candidatas:
        etapa = [m for m in candidatas if set(m.deps) <= concluidas]
        if not etapa:
            break
        prontas.extend(etapa)
        concluidas.update(m.id for m in etapa)
        candidatas = [m for m in candidatas if m.id not in concluidas]
    return prontas + candidatas if experimental else prontas


def montar(save_obj, chave, n, modelos_concluidos=None, *, secundarias=False, experimental=False):
    """(bytes do arquivo novo, raw esperado, ids concluídos, ids que usaram o padrão)."""
    if modelos_concluidos is None:
        modelos_concluidos = modelos()
    do_mapa = modelos_concluidos.get(str(chave), {})
    raw = bytearray(save_obj.raw)
    presentes = voltar.missoes_no_save(save_obj, chave)
    if secundarias:
        ids = [m.id for m in secundarias_disponiveis(save_obj, chave, modelos_concluidos, experimental=experimental)[:n]]
    else:
        ids = alvos(save_obj, chave, n)
    padrao = []
    for mid in ids:
        arv = voltar.arvore(raw, presentes[mid])
        modelo = do_mapa.get(str(mid))
        if modelo is not None and _ids_do_modelo(modelo) == [(i, nf) for _, i, nf in arv]:
            for k, (q, _i, _nf) in enumerate(arv):
                struct.pack_into('<iBB', raw, q + 4, *modelo[5 * k + 1:5 * k + 4])
        else:
            padrao.append(mid)
            for k, (q, _i, nf) in enumerate(arv):
                if k == 0:
                    struct.pack_into('<iBB', raw, q + 4, 0, 0, CONCLUIDA)
                else:
                    struct.pack_into('<iBB', raw, q + 4, 1 if nf == 0 else 0, 0, CONCLUIDA)
    return core.montar_arquivo(save_obj.cabecalho, raw), bytes(raw), ids, padrao


def alvos_para_voltar(save_obj, chave, secundarias):
    plano = voltar.planejar(save_obj, chave)
    if plano is None:
        return []
    tipo = 'S' if secundarias else 'M'
    return [m for m in reversed(voltar.ordem_de_jogo(plano.missoes)) if m.tipo == tipo and m.visivel
            and m.estado in (core.CONCLUIDA, core.EM_ANDAMENTO)]


def _limpar_estados(save_obj, chave, missoes):
    raw = bytearray(save_obj.raw)
    presentes = voltar.missoes_no_save(save_obj, chave)
    modelos_reset = voltar.dados()[str(chave)]['modelos']
    for missao in missoes:
        arvore = voltar.arvore(raw, presentes[missao.id])
        modelo = modelos_reset.get(str(missao.id))
        compativel = modelo and _ids_do_modelo(modelo) == [(i, nf) for _, i, nf in arvore]
        for k, (pos, _id, _filhos) in enumerate(arvore):
            estado = modelo[5 * k + 1:5 * k + 4] if compativel else (0, 0, 0)
            struct.pack_into('<iBB', raw, pos + 4, *estado)
            voltar._esvaziar_vo(raw, pos)
    return bytes(raw)


def base_para_avancar(original, chave, backups):
    if chave in original.chaves:
        return original
    for backup in backups:
        if backup.tipo != 'reset' or chave not in backup.chaves:
            continue
        historico = core.Save.abrir(backup.arquivo)
        reaberto = core.Save(core.montar_restauracao_reserva(original, historico, chave))
        plano = voltar.planejar(reaberto, chave)
        if plano:
            zerado = _limpar_estados(reaberto, chave, plano.missoes.values())
            return core.Save(core.montar_arquivo(reaberto.cabecalho, zerado))
    return original


@registro.medir('desfazer progresso (modo dev)')
def desfazer_progresso(save, chave, n, raiz, *, secundarias=False):
    if core.jogo_aberto():
        raise core.ErroSave(t('erro_jogo_aberto'))
    original = core.Save.abrir(save.arquivo)
    alvos = alvos_para_voltar(original, chave, secundarias)
    if not 0 < n <= len(alvos):
        raise core.ErroSave(t('erro_voltar_invalido'))
    esperado = _limpar_estados(original, chave, alvos[:n])
    conteudo = core.montar_arquivo(original.cabecalho, esperado)
    voltar.conferir(original, conteudo, esperado)
    backup = core.fazer_backup(save, raiz, 'voltar', chaves=(chave,), n=n)
    if core.jogo_aberto() or core.Save.abrir(save.arquivo).dados != original.dados:
        raise core.ErroSave(t('rest_reserva_alterada'))
    core.gravar_missoes(save, conteudo, lambda c: voltar.conferir(original, c, esperado), raiz, backup, 'voltar', original=original)
    core.registrar_historico(save, raiz, 'voltar', chaves=(chave,), n=n)
    return backup


def montar_lote(original, backups, *, inicio, secundarias, chaves=None):
    """chaves=None: todos os mapas; senão, só os pedidos."""
    atual = original
    alteradas, fora = [], {}
    for chave in sorted(core.MAPAS if chaves is None else chaves):
        try:
            base = atual if inicio else base_para_avancar(atual, chave, backups)
            if not voltar.missoes_no_save(base, chave) or voltar.planejar(base, chave) is None:
                fora[chave] = 'dev_lote_incompativel'
                continue
            if inicio:
                alvos = alvos_para_voltar(base, chave, secundarias)
                if alvos:
                    esperado = _limpar_estados(base, chave, alvos)
                    novo = core.montar_arquivo(base.cabecalho, esperado)
            else:
                alvos = (secundarias_disponiveis(base, chave, experimental=True) if secundarias
                         else historia_que_avanca(base, chave, maximo(base, chave)))
                if alvos:
                    novo, esperado, _, _ = montar(base, chave, len(alvos), secundarias=secundarias, experimental=True)
            if not alvos:
                fora[chave] = 'dev_lote_sem_mudanca'
                continue
            atual = voltar.conferir(base, novo, esperado)
        except core.ErroSave:
            fora[chave] = 'dev_lote_incompativel'
            continue
        alteradas.append(chave)
    return atual.dados, alteradas, fora


def aplicar_lote(save, raiz, original, conteudo, chaves, *, inicio):
    if core.jogo_aberto() or core.Save.abrir(save.arquivo).dados != original.dados:
        raise core.ErroSave(t('rest_reserva_alterada'))
    acao = 'voltar' if inicio else 'avancar'
    backup = core.fazer_backup(save, raiz, acao, chaves=tuple(chaves))
    core.gravar_missoes(save, conteudo, core.Save, raiz, backup, acao, original=original)
    core.registrar_historico(save, raiz, acao, chaves=tuple(chaves))
    return backup


@registro.medir('avançar missões (modo dev)')
def avancar_missoes(save, chave, n, raiz_backups, *, secundarias=False, experimental=False):
    """Faz backup das missões, conclui as próximas n da história do mapa, confere e grava."""
    if core.jogo_aberto():
        raise core.ErroSave(t('erro_jogo_aberto'))
    original = core.Save.abrir(save.arquivo)
    base = base_para_avancar(original, chave, core.listar_backups(save, raiz_backups)) if (
        experimental and chave not in original.chaves) else original
    disponiveis = len(secundarias_disponiveis(base, chave, experimental=experimental)) if secundarias else maximo(base, chave)
    if n <= 0 or n > disponiveis:
        raise core.ErroSave(t('erro_voltar_invalido'))
    novo_bytes, raw_esperado, ids, padrao = montar(base, chave, n, secundarias=secundarias, experimental=experimental)
    voltar.conferir(base, novo_bytes, raw_esperado)
    backup = core.fazer_backup(save, raiz_backups, 'avancar', chaves=(chave,), n=n)
    if core.jogo_aberto() or core.Save.abrir(save.arquivo).dados != original.dados:
        raise core.ErroSave(t('rest_reserva_alterada'))
    core.gravar_missoes(save, novo_bytes, lambda c: voltar.conferir(base, c, raw_esperado), raiz_backups, backup, 'avancar', original=original)
    acao = 'avancar_secundarias' if secundarias else 'avancar'
    core.registrar_historico(save, raiz_backups, acao, chaves=(chave,), n=n)
    registro.log(f'Avançar missões (modo dev): {core.nome_do_mapa(chave)}, {n} selecionadas, {len(ids)} missões '
                 f'concluídas, {len(padrao)} pelo padrão ({datetime.datetime.now():%H:%M:%S}).')
    return backup
