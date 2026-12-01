"""Avançar missões da história de um mapa (modo dev, etapa 9 da 1.0). EM TESTE.

O contrário do "voltar": as próximas n missões da história (a partir da atual) e os gatilhos
invisíveis de que elas dependem passam para o estado de CONCLUÍDA. Os estados de cada registro
vêm de um modelo de missão concluída (dados_concluidas.py: tirado de saves reais, só números);
sem modelo, usa um padrão (missão e todas as etapas = concluídas). As tabelas de anotações
(ValueOccurrences) não são tocadas e o tamanho do arquivo não muda. Missões secundárias visíveis
nunca são concluídas. Não dá recompensas (dinheiro, XP, itens): é só para testes.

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


def montar(save_obj, chave, n, modelos_concluidos=None):
    """(bytes do arquivo novo, raw esperado, ids concluídos, ids que usaram o padrão)."""
    if modelos_concluidos is None:
        modelos_concluidos = modelos()
    do_mapa = modelos_concluidos.get(str(chave), {})
    raw = bytearray(save_obj.raw)
    presentes = voltar.missoes_no_save(save_obj, chave)
    ids, padrao = alvos(save_obj, chave, n), []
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


def avancar_missoes(save, chave, n, raiz_backups):
    """Faz backup das missões, conclui as próximas n da história do mapa, confere e grava."""
    if core.jogo_aberto():
        raise core.ErroSave(t('erro_jogo_aberto'))
    original = core.Save.abrir(save.arquivo)
    if n <= 0 or n > maximo(original, chave):
        raise core.ErroSave(t('erro_voltar_invalido'))
    novo_bytes, raw_esperado, ids, padrao = montar(original, chave, n)
    voltar.conferir(original, novo_bytes, raw_esperado)
    backup = core.fazer_backup(save, raiz_backups, 'avancar', chaves=(chave,), n=n)
    core._gravar_com_seguranca(save.arquivo, novo_bytes, lambda c: voltar.conferir(original, c, raw_esperado))
    core.registrar_historico(save, raiz_backups, 'avancar', chaves=(chave,), n=n)
    registro.log(f'Avançar missões (modo dev): {core.nome_do_mapa(chave)}, {n} da história, {len(ids)} missões '
                 f'concluídas, {len(padrao)} pelo padrão ({datetime.datetime.now():%H:%M:%S}).')
    return backup
