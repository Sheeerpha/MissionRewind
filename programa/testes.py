"""Testes do núcleo. Usam SÓ cópias das amostras, em pastas temporárias.

Rodar: python testes.py
"""
import hashlib
import os
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import cotw_core as core
import idiomas

# Os testes rodam em português e não mexem na preferência de idioma real.
idiomas.definir('pt')
idiomas.ARQUIVO_PREF = os.path.join(tempfile.mkdtemp(), 'config.json')
# Nos testes da janela, o aviso e a introdução não aparecem sozinhos (há um teste próprio para eles)
idiomas.salvar_config(aviso_visto=True, visto_intro_1_1=True)
import cotw_app as _app
_app.App.mostrar_aviso_ao_abrir = False
_app.App.recuperar_ao_abrir = False  # nenhum teste visual recupera saves fora da pasta de teste
_app.App.verificar_atualizacao_ao_abrir = False   # os testes não consultam a internet
_app.App.janelas_visuais = False   # confirmação e "Pronto!" pelas caixinhas simples (que os testes simulam)
_app.App.ler_nomes_do_jogo = False   # os testes não leem a pasta do jogo
_app.App.registrar_como_unica = False   # os testes não gravam a janela aberta
_app.App.tutoriais_automaticos = False   # tutoriais não abrem sozinhos (há um teste próprio para isso)
_app.App.verificacao_ao_abrir = False     # a verificação não abre sozinha ao iniciar
_app.App.pulso_ligado = False   # sem a moldura que pulsa (há um teste próprio)
_app.App.reiniciar_ao_limpar_cache = False   # limpar o cache nos testes não fecha nem abre o programa
_app.App.baloes_ligados = False   # sem balões de mensagem (há um teste próprio para eles)
_app.App.janela_ao_fechar = False  # o X fecha direto (há um teste próprio para a despedida)
_app.App.lembrar_janela = False   # não mexe na posição guardada da janela
_app.App.emergencia_ao_abrir = False   # sem a cópia de emergência automática (há um teste próprio)
_app.App.recado_ao_abrir = False   # os testes não leem o recado da internet
import envio as _envio
def _envio_proibido(*a, **k):
    raise RuntimeError('um teste tentou mandar algo para o formulário de verdade')
_envio.enviar = _envio_proibido   # os testes nunca mandam nada para o formulário do Sherpa
_app.App.brilho_na_faixa = False   # sem o brilho que atravessa a faixa do mapa
_app.JanelaVerificacao.verificar_sozinho = False   # sem nova verificação a cada 3 s nos testes
# A sugestão de backup completo antes do reset responde "Não" (continuar), salvo nos testes dela
import tkinter.messagebox as _mb
_mb.askyesnocancel = lambda *a, **k: False

AMOSTRAS = os.path.join(AQUI, '..', 'amostras')
COMPLETO = os.path.join(AMOSTRAS, 'missions_missiondata_adf__save_completo')
ZERADO = os.path.join(AMOSTRAS, 'missions_missiondata_adf__save_zerado')
FUNCIONOU = os.path.join(AMOSTRAS, 'missions_missiondata_adf__teste_sem_chave10_FUNCIONOU')

# Progresso por mapa (concluídas, em andamento, total), igual ao do save de exemplo.
MAPAS_EXEMPLO = {
    0: (21, 12, 124), 1: (6, 15, 123), 2: (17, 6, 92), 3: (53, 5, 76), 4: (56, 2, 62), 6: (22, 10, 52),
    8: (12, 6, 76), 9: (12, 1, 16), 10: (16, 2, 23), 11: (12, 1, 14), 12: (8, 3, 16), 13: (16, 2, 18),
    14: (21, 0, 39), 16: (34, 6, 40), 17: (18, 11, 34), 18: (6, 3, 9), 19: (13, 7, 20), 20: (14, 12, 33),
    21: (11, 12, 94),
}


def gerar_save_sintetico(mapas):
    """Monta um missions_missiondata_adf falso, no mesmo formato do jogo, com o progresso pedido.

    Serve para os testes rodarem onde os saves de exemplo não existem (como no GitHub):
    os saves de exemplo são saves reais e nunca são publicados."""
    import struct
    import zlib
    inst, entry, node = core.INST, core.ENTRY, core.NODE
    chaves = list(mapas)
    n = len(chaves)
    tamanho_tabela = max(1, n)  # o jogo grava tabela de tamanho 1 quando não há mapa
    off_buckets = 64
    off_entradas = off_buckets + ((tamanho_tabela * 2 + 7) // 8) * 8
    off_filhos = off_entradas + n * entry
    raw = bytearray(inst + off_filhos + sum(m[2] for m in mapas.values()) * node)
    raw[0:5] = b'\x01\x01\x00\x00\x00'
    raw[5:9] = b' FDA'
    struct.pack_into('<I', raw, inst + 8, off_buckets)
    struct.pack_into('<I', raw, inst + 16, off_entradas)
    buckets, ultimo, pos = [0xFFFF] * tamanho_tabela, {}, off_filhos
    for i, k in enumerate(chaves):
        e = inst + off_entradas + i * entry
        struct.pack_into('<iH', raw, e, k, 0xFFFF)
        v = e + 8
        struct.pack_into('<ii', raw, v, -1, 0)
        raw[v + 9] = 2
        concl, andam, total = mapas[k]
        struct.pack_into('<I', raw, v + 80, pos)
        struct.pack_into('<Q', raw, v + 88, total)
        for j in range(total):
            no = inst + pos + j * node
            struct.pack_into('<i', raw, no, 1000 + j)
            raw[no + 9] = core.CONCLUIDA if j < concl else (core.EM_ANDAMENTO if j < concl + andam else 0)
        pos += total * node
        b = k % tamanho_tabela                     # mesma regra de "bucket" do jogo
        if buckets[b] == 0xFFFF:
            buckets[b] = i
        else:                                      # colisão: entra no fim da cadeia
            struct.pack_into('<H', raw, inst + off_entradas + ultimo[b] * entry + 4, i)
        ultimo[b] = i
    for b, valor in enumerate(buckets):
        struct.pack_into('<H', raw, inst + off_buckets + b * 2, valor)
    struct.pack_into('<5H', raw, inst + 24, tamanho_tabela, 0xFFFF, n, 0, n)
    cab = (b'SAVE' + struct.pack('<I', 0x00335D13) + struct.pack('<Q', len(raw))
           + b'COMP' + b'\x01\x01\x00\x00' + struct.pack('<Q', len(raw)))
    return cab + zlib.compress(bytes(raw), 1)


# Sem os saves de exemplo (ou com COTW_TESTES_SINTETICOS=1), usa saves sintéticos.
SINTETICO = os.environ.get('COTW_TESTES_SINTETICOS') == '1' or not os.path.isfile(COMPLETO)
if SINTETICO:
    _pasta_sint = tempfile.mkdtemp()
    COMPLETO = os.path.join(_pasta_sint, 'sintetico_completo')
    ZERADO = os.path.join(_pasta_sint, 'sintetico_zerado')
    open(COMPLETO, 'wb').write(gerar_save_sintetico(MAPAS_EXEMPLO))
    open(ZERADO, 'wb').write(gerar_save_sintetico({10: (1, 1, 23)}))
    FUNCIONOU = None   # o arquivo validado no jogo só existe nos saves de exemplo
    print('(usando saves sintéticos: os saves de exemplo não estão disponíveis)\n')

core.jogo_aberto = lambda: False  # nos testes, fingimos que o jogo está fechado
core.ESPERA = 0.05                # nas "novas tentativas", espera pouco (no programa real: 1 s)

import registro
registro.iniciar('testes', base=tempfile.mkdtemp())   # log dos testes numa pasta temporária

falhas = 0
pulados = 0


def teste(f):
    global falhas, pulados
    if getattr(f, 'so_com_amostras', False) and FUNCIONOU is None:
        pulados += 1
        print('PULADO', f.__name__, '(precisa dos saves de exemplo)')
        return f
    so = os.environ.get('COTW_TESTES_SO')        # rodar só alguns: COTW_TESTES_SO=nome1,nome2
    if so and f.__name__ not in so.split(','):
        return f
    idiomas.salvar_config(locais_saves=[], pastas_esquecidas=[])   # cada teste começa sem pastas de save lembradas
    try:
        f()
        print('OK   ', f.__name__)
    except Exception as e:
        falhas += 1
        print('FALHA', f.__name__, '->', type(e).__name__, e)
        if os.environ.get('COTW_TESTES_DETALHES'):
            import traceback
            traceback.print_exc()
        # Fecha janelas de um teste que falhou antes de rodar o próximo.
        import tkinter as tk
        if tk._default_root is not None:
            tk._default_root.destroy()
    return f


def so_com_amostras(f):
    f.so_com_amostras = True
    return f


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


def save_falso(tmp, origem=COMPLETO, sub=('Avalanche Studios', 'COTW', 'Saves', '76561190000000000')):
    pasta = os.path.join(tmp, 'Documentos', *sub)
    os.makedirs(os.path.join(pasta, 'slots', '0'))
    shutil.copy(origem, os.path.join(pasta, core.NOME_ARQUIVO))
    shutil.copy(origem, os.path.join(pasta, 'slots', '0', core.NOME_ARQUIVO))
    open(os.path.join(pasta, 'outro_arquivo_adf'), 'wb').write(b'nao mexer')
    return pasta


@teste
def le_save_completo():
    s = core.Save.abrir(COMPLETO)
    assert s.chaves == [0, 1, 2, 3, 4, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21], s.chaves
    m = {x.chave: x for x in s.mapas()}
    assert (m[10].concluidas, m[10].total) == ((16, 23) if SINTETICO else (15, 16))   # só as que o jogo mostra
    assert m[10].nome == 'Te Awaroa National Park'
    assert (m[19].nome, m[20].nome, m[21].nome) == ('Askiy Ridge', 'Tòrr nan Sithean', 'Intisuyu')
    assert core.nome_do_mapa(5) == idiomas.t('mapa_desconhecido', chave=5)


@teste
def todas_as_telas_contam_as_mesmas_missoes():
    import voltar
    s = core.Save.abrir(COMPLETO)
    for m in s.mapas():
        plano = voltar.planejar(s, m.chave)
        if plano is None:
            continue
        visiveis = [x for x in plano.missoes.values() if x.visivel]
        assert m.total == len(visiveis), m.nome
        assert m.concluidas == sum(x.estado == core.CONCLUIDA for x in visiveis), m.nome
    assert core._total_visivel(5) == 0 and not core._missoes_internas(5)   # mapa desconhecido: conta tudo


@teste
def le_save_zerado():
    s = core.Save.abrir(ZERADO)
    assert s.chaves == [10]
    (m,) = s.mapas()
    assert (m.concluidas, m.total) == ((1, 23) if SINTETICO else (0, 16))


@teste
@so_com_amostras
def remover_chave10_igual_ao_arquivo_testado_no_jogo():
    s = core.Save.abrir(COMPLETO)
    novo, raw = s.sem_mapas([10])
    core.conferir_resultado(s, novo, raw, [10])
    assert raw == bytes(core.Save.abrir(FUNCIONOU).raw), 'conteúdo diferente do que funcionou no jogo'


@teste
def remover_cada_mapa_e_todos_em_sequencia():
    s = core.Save.abrir(COMPLETO)
    for k in s.chaves:  # cada um sozinho
        novo, raw = s.sem_mapas([k])
        r = core.conferir_resultado(s, novo, raw, [k])
        assert k not in r.chaves and len(r.chaves) == len(s.chaves) - 1
    atual = s  # agora tirando um por um, em ordem que passa pelas cadeias com colisão
    for k in [19, 0, 21, 1, 2, 20] + [k for k in s.chaves if k not in (19, 0, 21, 1, 2, 20)]:
        novo, raw = atual.sem_mapas([k])
        prox = core.conferir_resultado(atual, novo, raw, [k])
        atual = prox
    assert atual.chaves == []


@teste
def save_sem_nenhum_mapa_abre_sem_erro():
    # Save que nunca entrou num mapa (achado no save da Epic de um amigo): tabela com
    # tamanho 1, pool 0, size 0. Antes dava "corrompido (T1)".
    with tempfile.TemporaryDirectory() as tmp:
        arq = os.path.join(tmp, core.NOME_ARQUIVO)
        open(arq, 'wb').write(gerar_save_sintetico({}))
        s = core.Save.abrir(arq)
        assert s.chaves == [] and s.mapas() == []


@teste
def backup_grava_o_n_certo_mesmo_com_nome_repetido():
    import json
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        s = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'programa')
        b1 = core.fazer_backup(s, raiz, 'voltar', chaves=[10], n=5)
        b2 = core.fazer_backup(s, raiz, 'voltar', chaves=[10], n=5)  # mesmo segundo: nome "(2)"
        for b in (b1, b2):
            info = json.load(open(os.path.join(b.pasta, 'info.json'), encoding='utf-8'))
            assert info['n'] == 5 and b.n == 5, (info['n'], b.n)


@teste
def diario_classifica_interrupcao_e_permite_retomar_sem_repetir_backup():
    from unittest import mock
    class Desligamento(BaseException):
        pass
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antes = core.Save.abrir(save.arquivo)
        with mock.patch.object(core, '_gravar_com_seguranca', side_effect=Desligamento()):
            try:
                core.resetar_mapas(save, [10], raiz)
            except Desligamento:
                pass
        (item,) = core.listar_operacoes(raiz)
        assert item['acao'] == 'reset'
        estado, impressao = core.estado_operacao(item)
        assert estado == 'sem_alterar'
        assert core.Save.abrir(save.arquivo).dados == antes.dados
        core.resolver_operacao(raiz, item, impressao, retomar=True)
        assert not core.listar_operacoes(raiz) and 10 not in core.Save.abrir(save.arquivo).chaves
        assert any(m.chave == 10 and m.resetado for m in core.mapas_para_mostrar(save, raiz))
        assert len(core.listar_backups(save, raiz)) == 1
        with mock.patch.object(core, '_concluir_operacao', side_effect=OSError('interrupção após gravação')):
            try:
                core.resetar_mapas(save, [21], raiz)
            except OSError:
                pass
        (item,) = core.listar_operacoes(raiz)
        assert core.estado_operacao(item)[0] == 'verificada'
        core.confirmar_operacao(raiz, item)
        assert not core.listar_operacoes(raiz)


@teste
def diario_preserva_save_gravado_depois_da_interrupcao():
    from unittest import mock
    class Desligamento(BaseException):
        pass
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antes = core.Save.abrir(save.arquivo)
        with mock.patch.object(core, '_gravar_com_seguranca', side_effect=Desligamento()):
            try:
                core.resetar_mapas(save, [10], raiz)
            except Desligamento:
                pass
        (item,) = core.listar_operacoes(raiz)
        novo_do_jogo, _ = antes.sem_mapas([21])
        with open(save.arquivo, 'wb') as f:
            f.write(novo_do_jogo)
        estado, visto = core.estado_operacao(item)
        assert estado == 'mudou'
        core.resolver_operacao(raiz, item, visto)
        assert core.Save.abrir(save.arquivo).dados == antes.dados
        (copia,) = [n for n in os.listdir(raiz) if n.startswith('Recovery-')]
        with open(os.path.join(raiz, copia), 'rb') as f:
            assert f.read() == novo_do_jogo


@teste
def diario_recupera_save_completo_interrompido_entre_renomeacoes():
    from unittest import mock
    class Desligamento(BaseException):
        pass
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        b = core.fazer_backup_save_completo(save, raiz)
        extra = os.path.join(save.pasta, 'situacao_anterior')
        with open(extra, 'w') as arquivo:
            arquivo.write('antes da restauração')
        renomear = core.renomear
        def interromper(origem, destino):
            if '.restaurando_tmp_' in origem:
                raise Desligamento()
            renomear(origem, destino)
        with mock.patch.object(core, 'renomear', interromper):
            try:
                core.restaurar_save_completo(save, b, raiz)
            except Desligamento:
                pass
        (item,) = core.listar_operacoes(raiz)
        assert core.estado_operacao(item) == ('pendente', None)
        core.resolver_operacao(raiz, item, None)
        assert os.path.isfile(extra) and not core.listar_operacoes(raiz)


@teste
@so_com_amostras
def dev_em_lote_grava_uma_vez_e_preserva_historia_ao_editar_secundarias():
    import avancar, voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antes = core.Save.abrir(save.arquivo)
        bytes_novos, alteradas, fora = avancar.montar_lote(antes, (), inicio=False, secundarias=True)
        assert 21 in alteradas and 9 in fora
        avancar.aplicar_lote(save, raiz, antes, bytes_novos, alteradas, inicio=False)
        depois = core.Save.abrir(save.arquivo)
        assert len(core.listar_backups(save, raiz)) == 1
        assert not avancar.secundarias_disponiveis(depois, 21, experimental=True)
        assert [m.estado for m in voltar.planejar(antes, 21).historia] == [
            m.estado for m in voltar.planejar(depois, 21).historia]


@teste
def mapa_inexistente_da_erro():
    s = core.Save.abrir(ZERADO)
    try:
        s.sem_mapas([3])
    except core.ErroSave:
        return
    raise AssertionError('deveria ter dado erro')


@teste
def arquivo_estranho_da_erro():
    for dados in [b'', b'oi', open(COMPLETO, 'rb').read()[:1000]]:
        try:
            core.Save(dados)
        except core.ErroSave:
            continue
        raise AssertionError('deveria ter dado erro')


@teste
def encontra_save_e_ignora_slots():
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        achados = core.encontrar_saves([os.path.join(tmp, 'Documentos')])
        assert [a.pasta for a in achados] == [pasta], achados
        assert achados[0].plataforma == 'Steam'


@teste
def fluxo_completo_reset_e_restaurar():
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        backups = os.path.join(tmp, 'backups')
        save = core.descrever_pasta(pasta)
        antes = {n: md5(os.path.join(pasta, n)) for n in os.listdir(pasta) if n != 'slots'}
        slot_antes = md5(os.path.join(pasta, 'slots', '0', core.NOME_ARQUIVO))

        b = core.resetar_mapas(save, [10], backups)
        assert md5(b.arquivo) == md5(COMPLETO)
        assert core.Save.abrir(save.arquivo).chaves == [k for k in core.Save.abrir(COMPLETO).chaves if k != 10]
        if FUNCIONOU:
            assert core.Save.abrir(save.arquivo).raw == core.Save.abrir(FUNCIONOU).raw
        depois = {n: md5(os.path.join(pasta, n)) for n in os.listdir(pasta) if n != 'slots'}
        assert set(depois) == set(antes), 'apareceu/sumiu arquivo na pasta do save'
        assert [n for n in antes if antes[n] != depois[n]] == [core.NOME_ARQUIVO]
        assert md5(os.path.join(pasta, 'slots', '0', core.NOME_ARQUIVO)) == slot_antes

        lista = core.listar_backups(save, backups)
        assert len(lista) == 1 and lista[0].titulo == 'Antes de resetar Te Awaroa National Park', lista[0].titulo
        assert lista[0].titulo == 'Antes de resetar Te Awaroa National Park'
        assert os.path.dirname(lista[0].pasta) == os.path.join(backups, 'Steam', '76561190000000000',
                                                               'Backups_MISSIONS', 'Single_Reserve')
        assert {m['chave']: m['concluidas'] for m in lista[0].mapas}[10] == {m.chave: m.concluidas for m in core.Save.abrir(COMPLETO).mapas()}[10]
        assert os.path.isfile(os.path.join(backups, 'README.txt'))
        core.restaurar_backup(save, lista[0], backups)
        assert md5(save.arquivo) == md5(COMPLETO)
        assert len(core.listar_backups(save, backups)) == 2  # backup automático antes de restaurar


@teste
def jogo_aberto_bloqueia():
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        original = core.jogo_aberto
        core.jogo_aberto = lambda: True
        try:
            core.resetar_mapas(save, [10], os.path.join(tmp, 'b'))
        except core.ErroSave:
            assert md5(save.arquivo) == md5(COMPLETO)
            return
        finally:
            core.jogo_aberto = original
        raise AssertionError('deveria ter bloqueado')


@teste
def bloqueio_do_windows_vira_mensagem_explicada_e_nao_altera_o_save():
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        original = core.os.makedirs

        def bloqueado(*a, **k):
            e = FileNotFoundError(2, 'O sistema não pode encontrar o arquivo especificado')
            e.winerror = 2
            raise e
        core.os.makedirs = bloqueado
        try:
            core.resetar_mapas(save, [10], os.path.join(tmp, 'b'))
        except OSError as e:
            texto = core.texto_do_erro(e, r'C:\x\COTW-Reset-Missoes.exe')
            assert 'Acesso Controlado a Pastas' in texto and r'C:\x\COTW-Reset-Missoes.exe' in texto
            assert md5(save.arquivo) == md5(COMPLETO)
            return
        finally:
            core.os.makedirs = original
        raise AssertionError('deveria ter dado erro')


@teste
def mapa_resetado_continua_na_lista_ate_voltar_ao_save():
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        bk = os.path.join(tmp, 'b')
        antes = {m.chave: m for m in core.mapas_para_mostrar(save, bk)}
        core.resetar_mapas(save, [21, 10], bk)
        (b,) = core.listar_backups(save, bk)
        assert b.titulo == 'Antes de resetar Intisuyu, Te Awaroa National Park'
        m = {x.chave: x for x in core.mapas_para_mostrar(save, bk)}
        assert len(m) == len(antes)
        for k in (21, 10):
            assert m[k].resetado and (m[k].concluidas, m[k].em_andamento, m[k].total) == (0, 0, min(antes[k].total, core._total_visivel(k)))
        assert not m[0].resetado and m[0].concluidas == antes[0].concluidas
        # restaurar o backup traz o mapa de volta ao save -> deixa de aparecer como resetado
        core.restaurar_backup(save, core.listar_backups(save, bk)[0], bk)
        m = {x.chave: x for x in core.mapas_para_mostrar(save, bk)}
        assert not m[21].resetado and m[21].concluidas == antes[21].concluidas
        assert core._ler_registro(save, bk) == {}


@teste
def reset_de_varios_mapas_com_nome_comprido():
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        bk = os.path.join(tmp, 'b')
        core.resetar_mapas(save, [0, 1, 2, 3, 4, 6, 8], bk)
        (b,) = core.listar_backups(save, bk)
        assert '…' not in os.path.basename(b.pasta) and '...' not in os.path.basename(b.pasta) and md5(b.arquivo) == md5(COMPLETO)
        core.restaurar_backup(save, b, bk)
        assert md5(save.arquivo) == md5(COMPLETO)


@teste
def janela_mostra_mapa_resetado_destacado():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch.object(cotw_app.messagebox, 'askyesno', lambda *a, **k: True) as _, \
             mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            app.lista.selection_set('21')
            app.resetar()
            item = app.lista.item('21')
            app.destroy()
        assert item['values'][0] == 'Intisuyu   —   Missões resetadas', item
        assert item['values'][1:] == [0, 0, 62] and 'resetado' in item['tags'], item


@teste
def pasta_do_programa_fica_oculta():
    import ctypes
    with tempfile.TemporaryDirectory() as tmp:
        raiz = os.path.join(tmp, 'COTW Reset Missoes')
        assert core.testar_gravacao(raiz) is None
        attrs = ctypes.windll.kernel32.GetFileAttributesW(raiz)
        assert attrs & 0x2, 'pasta não ficou oculta'
        assert os.listdir(raiz) == ['README.txt'], os.listdir(raiz)  # o arquivo de teste foi apagado


@teste
def backups_antigos_sao_movidos_para_a_pasta_nova():
    import json
    with tempfile.TemporaryDirectory() as tmp:
        docs = os.path.join(tmp, 'Documentos')
        velho = os.path.join(docs, core.PASTA_ANTIGA, '76561190000000000', '2026-11-18_21-34-36')
        os.makedirs(velho)
        shutil.copy(COMPLETO, os.path.join(velho, core.NOME_ARQUIVO))
        json.dump({'criado_em': '2026-11-18T21:34:36',
                   'motivo': 'antes de resetar: Intisuyu (provável, chave 21)'},
                  open(os.path.join(velho, 'info.json'), 'w', encoding='utf-8'))
        json.dump({'21': {'total': 94}}, open(os.path.join(os.path.dirname(velho), 'mapas_resetados.json'), 'w'))
        raiz = os.path.join(docs, core.PASTA_PROGRAMA)
        core.migrar_pasta_antiga(raiz, [docs])
        assert not os.path.exists(os.path.join(docs, core.PASTA_ANTIGA))
        save = core.descrever_pasta(os.path.join(docs, '76561190000000000'))
        (b,) = core.listar_backups(save, raiz)
        assert b.titulo == 'Antes de resetar Intisuyu', b.titulo
        assert os.path.basename(b.pasta).startswith('2026-11-18 21-34-36'), b.pasta
        assert md5(b.arquivo) == md5(COMPLETO)
        assert core._ler_registro(save, raiz) == {'21': {'total': 94}}


@teste
def faixa_de_aviso_aparece_quando_o_windows_bloqueia():
    import cotw_app
    from unittest import mock
    erro = FileNotFoundError(2, 'bloqueado')
    erro.winerror = 2
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        bloqueio = {'ativo': True}
        import diagnostico
        cfa = {'ligado': True, 'evento': True}
        with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'testar_gravacao', lambda raiz: erro if bloqueio['ativo'] else None), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch.object(core, 'acesso_controlado_ligado', lambda: cfa['ligado']), \
             mock.patch.object(diagnostico, 'cfa_bloqueou_recentemente', lambda exe: cfa['evento']), \
             mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None), \
             mock.patch.object(cotw_app.messagebox, 'showwarning', lambda *a, **k: None):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            app.update()
            visivel = app.faixa.winfo_manager() == 'pack'
            texto = app.faixa_titulo.cget('text') + ' ' + app.faixa_texto.cget('text')
            desativado = app.bt_restaurar.instate(['disabled'])
            # Acesso Controlado DESLIGADO: a faixa não pode culpá-lo nem mostrar os botões dele
            cfa.update(ligado=False, evento=False)
            app.verificar_permissao()
            app.update()
            texto_sem_cfa = app.faixa_texto.cget('text')
            botoes_cfa = [b.winfo_manager() for b in app.botoes_cfa]
            bloqueio['ativo'] = False
            app.testar_de_novo()
            some = app.faixa.winfo_manager() == ''
            ativado = app.bt_restaurar.instate(['!disabled'])
            app.destroy()
        assert visivel and 'documentos' in texto.lower() and desativado, texto
        assert 'Acesso Controlado' not in texto_sem_cfa and all(m == '' for m in botoes_cfa), (texto_sem_cfa, botoes_cfa)
        assert some and ativado


@teste
def janela_de_restaurar_mostra_o_que_vai_mudar():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch.object(cotw_app.messagebox, 'askyesno', lambda *a, **k: True), \
             mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            core.fazer_backup(save, app.raiz, 'reset', (21,))
            app.lista.selection_set('21')
            app.resetar()
            jan = cotw_app.JanelaRestaurar(app, core.listar_backups(save, app.raiz))
            jan.update()
            assert jan.sem_backup.winfo_manager() and not jan.lista.selection()
            jan.lista.selection_set(jan.lista.get_children()[0])
            jan.update()
            linhas = {jan.det.item(i)['values'][0]: jan.det.item(i) for i in jan.det.get_children()}
            resumo = jan.resumo.cget('text')
            jan.definir_escopo('uma')
            jan.update()
            assert jan.reserva_escolhida() is None and not jan.lista.get_children()
            assert jan.seletor.get_children()[0] == '21', 'a mexida há menos tempo vem primeiro'
            jan.seletor.selection_set('21')
            jan.update()
            assert jan.reserva_escolhida() == 21 and not jan.lista.selection()
            assert jan.bt_restaurar.instate(['disabled'])
            jan.lista.selection_set(jan.lista.get_children()[0])
            jan.update()
            assert len(jan.det.get_children()) == (0 if SINTETICO else 1)   # o save sintético não tem o formato inteiro
            backup_recente = jan.lista.selection()[0]
            outro = next(i for i in jan.lista.get_children() if i != backup_recente)
            jan.lista.selection_set(outro)
            jan.update()
            assert jan.lista.selection() == (outro,)
            assert jan.reserva_escolhida() == 21
            jan.definir_escopo('todas')
            jan.lista.selection_set(backup_recente)
            jan.update()
            jan.restaurar()
            depois = app.lista.item('21')
            app.destroy()
        intisuyu = linhas['Intisuyu']
        antes = {m.chave: m for m in core.Save.abrir(COMPLETO).mapas()}[21]
        assert intisuyu['values'][1:] == ['resetado (0 de 62)', f'{antes.concluidas} de {antes.total} concluídas, {antes.em_andamento} em and.'], intisuyu
        assert 'diferente' in intisuyu['tags']
        assert 'diferente' not in linhas['Te Awaroa National Park']['tags']
        assert '1 mapa(s) vão mudar' in resumo, resumo
        assert depois['values'][0] == 'Intisuyu' and 'resetado' not in depois['tags'], depois


@teste
def bloqueio_reconhecido_em_todos_os_formatos():
    from unittest import mock
    pasta = FileNotFoundError(2, 'x'); pasta.winerror = 2            # os.makedirs bloqueado
    negado = PermissionError(13, 'Permission denied')               # open() bloqueado (sem winerror)
    sumiu = FileNotFoundError(2, 'No such file or directory')       # open() bloqueado (sem winerror)
    for e in (pasta, negado, sumiu):
        assert core.parece_bloqueio_do_windows(e), e
    disco_cheio = OSError(28, 'No space left on device')
    with mock.patch.object(core, 'acesso_controlado_ligado', lambda: False):
        assert not core.parece_bloqueio_do_windows(disco_cheio)
    with mock.patch.object(core, 'acesso_controlado_ligado', lambda: True):
        assert core.parece_bloqueio_do_windows(disco_cheio)
    assert core.acesso_controlado_ligado() in (True, False, None)


def tres_saves(tmp):
    """Steam antigo, Steam novo e Epic (o mais recente de todos)."""
    epic_id = '3f9a2c' + '0' * 20 + 'abcdef'
    pastas = {
        'steam_antigo': save_falso(tmp, sub=('Avalanche Studios', 'COTW', 'Saves', '76561190000000001')),
        'steam_novo': save_falso(tmp, sub=('Avalanche Studios', 'COTW', 'Saves', '76561190000000002')),
        'epic': save_falso(tmp, sub=('Avalanche Studios', 'Epic Games Store', 'COTW', 'Saves', epic_id)),
    }
    for nome, quando in (('steam_antigo', 1_700_000_000), ('steam_novo', 1_750_000_000), ('epic', 1_760_000_000)):
        for arq in os.listdir(pastas[nome]):
            p = os.path.join(pastas[nome], arq)
            if os.path.isfile(p):
                os.utime(p, (quando, quando))
    return pastas


@teste
def saves_vem_do_mais_recente_e_com_plataforma_certa():
    with tempfile.TemporaryDirectory() as tmp:
        p = tres_saves(tmp)
        achados = core.encontrar_saves([os.path.join(tmp, 'Documentos')])
        assert [a.pasta for a in achados] == [p['epic'], p['steam_novo'], p['steam_antigo']]
        assert [a.plataforma for a in achados] == ['Epic', 'Steam', 'Steam']
        assert 'jogado em' in achados[0].descricao()
        # o reset não muda a data de "jogado em"
        antes = achados[1].ultimo_jogo
        core.resetar_mapas(achados[1], [10], os.path.join(tmp, 'b'))
        assert core.descrever_pasta(p['steam_novo']).ultimo_jogo == antes


@teste
def seletor_de_save_nao_fica_com_informacao_velha():
    # O jogo grava o save com o programa aberto: a data, a ordem e o selo "mais recente"
    # precisam acompanhar, sem perder o "Sim, é este save" já confirmado.
    import cotw_app
    from unittest import mock
    buscar = core.encontrar_saves
    with tempfile.TemporaryDirectory() as tmp:
        p = tres_saves(tmp)
        docs = os.path.join(tmp, 'Documentos')
        with mock.patch.object(core, 'encontrar_saves', lambda: buscar([docs])), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            app.update()
            app.var_plataforma.set('Steam')
            app.trocar_plataforma()
            app.save_confirmado = True
            atual = app.save_atual
            antes = app.combo['values'][app.combo.current()]
            # "joga" no Steam antigo e no atual: o atual fica o mais recente de todos
            for arq in os.listdir(p['steam_novo']):
                q = os.path.join(p['steam_novo'], arq)
                if os.path.isfile(q):
                    os.utime(q, (1_770_000_000, 1_770_000_000))
            app.atualizar_saves()
            app.update()
            depois = app.combo['values'][app.combo.current()]
            r = (app.save_atual is atual, app.save_confirmado, app.saves[0] is atual, antes != depois)
            # pasta escolhida à mão continua na lista depois de reler
            manual = save_falso(tmp, sub=('OutraPasta', 'MeuSave'))
            with mock.patch.object(cotw_app.filedialog, 'askdirectory', lambda **k: manual):
                app.escolher_pasta()
            app.atualizar_saves()
            tem_manual = any(os.path.normcase(s.pasta) == os.path.normcase(manual) for s in app.saves)
            app.destroy()
        assert r == (True, True, True, True), r
        assert tem_manual


@teste
def janela_com_steam_e_epic():
    import cotw_app
    from unittest import mock
    perguntas = []
    with tempfile.TemporaryDirectory() as tmp:
        p = tres_saves(tmp)
        achados = core.encontrar_saves([os.path.join(tmp, 'Documentos')])
        with mock.patch.object(core, 'encontrar_saves', lambda: achados), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch.object(cotw_app.messagebox, 'askyesno', lambda t, m, **k: perguntas.append(m) or True), \
             mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            app.update()
            # abre no save mais recente: Epic
            r1 = (app.var_plataforma.get(), app.save_atual.pasta, app.radios['Epic'].cget('text'),
                  app.radios['Outra'].winfo_manager(), app.aviso_saves.cget('text'))
            # troca para Steam -> pega o Steam mais recente
            app.var_plataforma.set('Steam')
            app.trocar_plataforma()
            app.update()
            r2 = (app.save_atual.pasta, len(app.combo['values']), app.aviso_saves.cget('text'))
            app.lista.selection_set('21')
            app.resetar()
            credito = app.credito.cget('text')
            apoio = cotw_app.JanelaApoio(app)
            estados = list(apoio.opcoes)
            apoio.destroy()
            app.destroy()
        assert r1[0] == 'Epic' and r1[1] == p['epic'] and r1[2] == 'Epic (1 save)' and r1[3] == '', r1
        assert 'Steam E da Epic' in r1[4] and 'pela EPIC' in r1[4], r1
        assert r2[0] == p['steam_novo'] and r2[1] == 2, r2
        assert idiomas.t('aviso_varios_saves', n=2, plat='Steam') in r2[2] and 'Steam E da Epic' in r2[2], r2
        assert perguntas and perguntas[0].startswith('Antes da primeira mudança'), perguntas   # backup obrigatório
        assert perguntas[-1].startswith('Save: Steam - conta 7656…0002 (jogado em'), perguntas
        assert credito == idiomas.t('credito', autor=cotw_app.AUTOR, versao=cotw_app.VERSAO), credito
        assert ('☕  Buy Me a Coffee', cotw_app.LINK_BUYMEACOFFEE) in estados, estados
        assert ('◆  LivePix (Pix)', cotw_app.LINK_LIVEPIX) in estados, estados
        assert cotw_app.LINK_BUYMEACOFFEE == 'https://buymeacoffee.com/sheeerpha'
        assert cotw_app.LINK_LIVEPIX == 'https://livepix.gg/sherpa'


@teste
def textos_completos_nos_tres_idiomas():
    import string
    def campos(s):
        return sorted({c for _, c, _, _ in string.Formatter().parse(s) if c})
    base = idiomas.TEXTOS['pt']
    for cod in idiomas.IDIOMAS:
        txt = idiomas.TEXTOS[cod]
        assert set(txt) == set(base), (cod, set(base) ^ set(txt))
        for k in base:
            assert campos(txt[k]) == campos(base[k]), (cod, k, campos(txt[k]), campos(base[k]))


@teste
def detecta_idioma_do_windows():
    assert idiomas.idioma_do_langid(0x0416) == 'pt'   # português (Brasil)
    assert idiomas.idioma_do_langid(0x0816) == 'pt'   # português (Portugal)
    assert idiomas.idioma_do_langid(0x0C0A) == 'es'   # espanhol (Espanha)
    assert idiomas.idioma_do_langid(0x080A) == 'es'   # espanhol (México)
    assert idiomas.idioma_do_langid(0x0409) == 'en'   # inglês (EUA)
    assert idiomas.idioma_do_langid(0x0407) == 'en'   # alemão -> inglês
    assert idiomas.detectar_idioma_do_windows() in idiomas.IDIOMAS


@teste
def preferencia_de_idioma_e_salva_e_lida():
    idiomas.salvar_preferencia('es')
    assert idiomas.carregar_preferencia() == 'es'
    idiomas.iniciar()
    assert idiomas.atual() == 'es'
    idiomas.definir('pt')


@teste
def erros_e_motivos_de_backup_traduzidos():
    try:
        idiomas.definir('en')
        try:
            core.Save(b'')
            raise AssertionError('deveria ter dado erro')
        except core.ErroSave as e:
            assert str(e) == idiomas.t('erro_nao_e_save'), e
        assert core.nome_do_mapa(5) == idiomas.t('mapa_desconhecido', chave=5)
        # backup antigo, gravado só em português, aparece traduzido
        import datetime
        tipo, chaves, origem = core._entender_titulo_antigo('Antes de resetar Intisuyu, Te Awaroa National Park')
        b = core.Backup('x', datetime.datetime(2026, 11, 18, 21, 34), 'Antes de resetar …', [], tipo, chaves, origem)
        assert b.titulo == 'Before resetting Intisuyu, Te Awaroa National Park', b.titulo
        tipo, chaves, origem = core._entender_titulo_antigo('Antes de restaurar o backup de 18-11-2026 21-34')
        b = core.Backup('x', datetime.datetime(2026, 11, 18, 21, 36), '...', [], tipo, chaves, origem)
        assert b.titulo == 'Before restoring the backup from 11/18/2026 21:34', b.titulo
        idiomas.definir('es')
        assert b.titulo == 'Antes de restaurar la copia del 18/11/2026 21:34', b.titulo
    finally:
        idiomas.definir('pt')


@teste
def janela_troca_de_idioma_sem_perder_o_save():
    import cotw_app
    from unittest import mock
    try:
        with tempfile.TemporaryDirectory() as tmp:
            save = core.descrever_pasta(save_falso(tmp))
            with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
                 mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
                 mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
                 mock.patch.object(cotw_app.messagebox, 'askyesno', lambda *a, **k: True), \
                 mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
                app = cotw_app.App()
                app.withdraw()
                app.iniciar()
                app.lista.selection_set('21')
                app.resetar()
                app.trocar_idioma('en')
                app.update()
                en = (app.credito.cget('text'), app.lista.item('21')['values'][0], app.save_atual.pasta,
                      app.radios['Steam'].cget('text'), app.bt_reset.cget('text'),
                      app.title(), core.listar_backups(save, app.raiz)[0].titulo, app.combo_idioma.get())
                app.trocar_idioma('es')
                app.update()
                es = (app.credito.cget('text'), app.lista.item('21')['values'][0],
                      app.radios['Steam'].cget('text'), app.combo['values'][0])
                app.destroy()
        assert en[0] == f'Made by {cotw_app.AUTOR}  ·  v{cotw_app.VERSAO}', en
        assert en[1] == 'Intisuyu   —   Missions reset' and en[2] == save.pasta, en
        assert en[3] == 'Steam (1 save)' and en[4] == 'Reset', en
        assert en[5].startswith('Mission Rewind  v'), en
        assert en[6] == 'Before resetting Intisuyu' and en[7] == 'English', en
        assert es[0].startswith('Hecho por Sheeerpha') and es[1] == 'Intisuyu   —   Misiones reiniciadas', es
        assert es[2] == 'Steam (1 partida)' and es[3].startswith('Cuenta 76561190000000000  —  jugada el'), es
        assert idiomas.carregar_preferencia() == 'es'
    finally:
        idiomas.definir('pt')


@teste
def idioma_e_tema_ficam_salvos_juntos():
    import temas
    idiomas.salvar_preferencia('en')
    temas.definir('escuro')
    cfg = idiomas.ler_config()
    assert cfg['idioma'] == 'en' and cfg['tema'] == 'escuro' and cfg['aviso_visto'] is True, cfg
    idiomas.salvar_preferencia('pt')
    assert idiomas.ler_config()['tema'] == 'escuro'  # trocar o idioma não apaga o tema
    temas.iniciar()
    assert temas.atual() == 'escuro'
    temas.definir('claro')
    idiomas.definir('pt')
    assert temas.tema_do_windows() in temas.TEMAS


@teste
def janela_alterna_tema_sem_perder_o_save():
    import cotw_app, temas
    from unittest import mock
    try:
        with tempfile.TemporaryDirectory() as tmp:
            save = core.descrever_pasta(save_falso(tmp))
            with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
                 mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
                 mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
                 mock.patch.object(cotw_app.messagebox, 'askyesno', lambda *a, **k: True), \
                 mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
                app = cotw_app.App()
                app.withdraw()
                app.iniciar()
                claro = (app.bt_tema.cget('text'), cotw_app.ttk.Style().theme_use())
                app.lista.selection_set('21')
                app.resetar()
                app.avisos_aceitos = app.save_confirmado = True   # passos 1 e 2 confirmados
                app.alternar_tema()
                app.update()
                estilo = cotw_app.ttk.Style()
                escuro = (app.bt_tema.cget('text'), estilo.theme_use(), estilo.lookup('Treeview', 'background'),
                          str(app.cget('bg')), str(app.lista.linhas['21'].n.cget('fg')),
                          app.lista.item('21')['values'][0], app.save_atual.pasta,
                          idiomas.ler_config().get('tema'))
                jan = cotw_app.JanelaRestaurar(app, core.listar_backups(save, app.raiz))
                jan.update()
                fundo_restaurar = str(jan.cget('bg'))
                jan.destroy()
                app.alternar_tema()
                app.update()
                de_volta = (app.bt_tema.cget('text'), cotw_app.ttk.Style().theme_use())
                app.destroy()
        assert claro == ('☾  Tema escuro', 'clam'), claro
        pe = temas.CORES['escuro']
        assert escuro[:4] == ('☀  Tema claro', 'clam', pe['sup'], pe['fundo']), escuro
        assert escuro[4] == pe['destaque'] and escuro[5] == 'Intisuyu   —   Missões resetadas', escuro
        assert escuro[6] == save.pasta and escuro[7] == 'escuro', escuro
        assert fundo_restaurar == pe['fundo'], fundo_restaurar
        assert de_volta == ('☾  Tema escuro', 'clam'), de_volta
    finally:
        temas.definir('claro', salvar=False)


def _backup_falso(pasta_base, nome, quando, conteudo_de, completo=False):
    """Cria um backup "à mão", com data escolhida (para testar a limpeza automática)."""
    import json
    p = os.path.join(pasta_base, nome)
    if completo:
        shutil.copytree(conteudo_de, os.path.join(p, core.PASTA_ARQUIVOS_SAVE))
        info = {'criado_em': quando.isoformat(timespec='seconds'), 'tipo': 'manual'}
    else:
        os.makedirs(p)
        shutil.copy(conteudo_de, os.path.join(p, core.NOME_ARQUIVO))
        info = {'criado_em': quando.isoformat(timespec='seconds'), 'tipo': 'reset', 'chaves': [10]}
    json.dump(info, open(os.path.join(p, 'info.json'), 'w', encoding='utf-8'))
    return p


@teste
def limite_de_100_backups_de_missoes_protege_o_primeiro():
    import datetime
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        base = os.path.join(core.pasta_backups_do_save(save, raiz), 'Multi_Reserve')
        inicio = datetime.datetime(2026, 1, 1, 10, 0)
        pastas = [_backup_falso(base, f'b{i:02d}', inicio + datetime.timedelta(minutes=i), COMPLETO)
                  for i in range(105)]
        core.resetar_mapas(save, [10], raiz)   # cria o 106º e dispara a limpeza
        lista = core.listar_backups(save, raiz)
        assert len(lista) == core.LIMITE_MISSOES == 100, len(lista)
        assert os.path.isdir(pastas[0]), 'o primeiro (mais antigo) não pode ser apagado'
        assert lista[-1].pasta == pastas[0] and lista[-1].protegido
        assert not any(os.path.isdir(p) for p in pastas[1:7]), 'os seguintes mais antigos deveriam sair'
        assert all(os.path.isdir(p) for p in pastas[7:])
        assert sum(b.protegido for b in lista) == 1


@teste
def backup_e_restauracao_do_save_completo():
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        antes = {rel: md5(c) for rel, c in core._arquivos_da_pasta(pasta).items()}
        b = core.fazer_backup_save_completo(save, raiz)
        assert b.arquivos == len(antes) == 3 and b.tamanho > 0, (b.arquivos, antes)
        assert os.path.dirname(b.pasta) == os.path.join(raiz, 'Steam', '76561190000000000', 'Backups_FULL')
        assert os.path.isfile(os.path.join(os.path.dirname(b.pasta), 'HOW TO RESTORE MANUALLY.txt'))
        assert {rel: md5(c) for rel, c in core._arquivos_da_pasta(b.pasta_arquivos).items()} == antes
        assert core.tem_backup_save(save, raiz)
        # estraga o save: reseta um mapa, apaga um arquivo e cria outro
        core.resetar_mapas(save, [10], raiz)
        os.remove(os.path.join(pasta, 'outro_arquivo_adf'))
        open(os.path.join(pasta, 'novo_arquivo'), 'wb').write(b'x')
        (lst,) = core.listar_backups_save(save, raiz)
        antes_restaurar = core.restaurar_save_completo(save, lst, raiz)
        depois = {rel: md5(c) for rel, c in core._arquivos_da_pasta(pasta).items()}
        assert depois == antes, 'o save restaurado tem que ser idêntico ao do backup'
        assert antes_restaurar.tipo == 'antes_restaurar'
        assert 'novo_arquivo' in core._arquivos_da_pasta(antes_restaurar.pasta_arquivos)
        assert len(core.listar_backups_save(save, raiz)) == 2
        assert not any('_tmp' in n for n in os.listdir(os.path.dirname(pasta))), os.listdir(os.path.dirname(pasta))


@teste
def restauracao_completa_que_falha_volta_como_estava():
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        core.fazer_backup_save_completo(save, raiz)
        open(os.path.join(pasta, 'progresso_novo'), 'wb').write(b'importante')
        antes = {rel: md5(c) for rel, c in core._arquivos_da_pasta(pasta).items()}
        (b,) = core.listar_backups_save(save, raiz)
        original_rename = os.rename
        chamadas = []

        def rename_que_falha(a, d):
            chamadas.append((a, d))
            # colocar a cópia no lugar do save falha SEMPRE (mesmo tentando de novo)
            if '.restaurando_tmp' in a and os.path.normcase(d) == os.path.normcase(os.path.normpath(pasta)):
                raise PermissionError(13, 'em uso')
            return original_rename(a, d)
        with mock.patch.object(core.os, 'rename', rename_que_falha):
            try:
                core.restaurar_save_completo(save, b, raiz)
                raise AssertionError('deveria ter dado erro')
            except core.ErroSave as e:
                assert 'save continua como estava' in str(e), e
                assert isinstance(e.original, PermissionError)
        tentativas = [c for c in chamadas if '.restaurando_tmp' in c[0] and 'anterior' not in c[0]]
        assert len(tentativas) == core.TENTATIVAS, (len(tentativas), chamadas)   # tentou de novo antes de desistir
        assert {rel: md5(c) for rel, c in core._arquivos_da_pasta(pasta).items()} == antes
        assert not any('_tmp' in n for n in os.listdir(os.path.dirname(pasta)))


@teste
def limite_de_5_backups_do_save_e_pastas_temporarias_ignoradas():
    import datetime
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        base = core.pasta_backups_save_completo(save, raiz)
        inicio = datetime.datetime.now() - datetime.timedelta(days=1)   # recentes (regra dos 3 dias)
        pastas = [_backup_falso(base, f's{i}', inicio + datetime.timedelta(hours=i), pasta, completo=True)
                  for i in range(5)]
        # restaurar o 2º mais antigo, com o limite cheio: ele não pode ser apagado pela limpeza
        lista = core.listar_backups_save(save, raiz)
        segundo = [b for b in lista if b.pasta == pastas[1]][0]
        core.restaurar_save_completo(save, segundo, raiz)
        restantes = [b.pasta for b in core.listar_backups_save(save, raiz)]
        assert len(restantes) == core.LIMITE_SAVE == 5, restantes
        assert pastas[0] in restantes and pastas[1] in restantes and pastas[2] not in restantes, restantes
        # sobras de uma restauração interrompida não aparecem como saves
        shutil.copytree(pasta, pasta + '.anterior_tmp')
        achados = core.encontrar_saves([os.path.join(tmp, 'Documentos')])
        assert [a.pasta for a in achados] == [pasta], achados


@teste
def backups_da_v15_vao_para_a_pasta_nova():
    with tempfile.TemporaryDirectory() as tmp:
        docs = os.path.join(tmp, 'Documentos')
        velho = os.path.join(docs, core.PASTA_ANTIGA_2, 'Steam - 76561190000000000')
        _backup_falso(os.path.join(velho, 'Backups'), '2026-11-18 21-34-36 - Antes de resetar Intisuyu',
                      __import__('datetime').datetime(2026, 11, 18, 21, 34, 36), COMPLETO)
        open(os.path.join(velho, 'mapas_resetados.json'), 'w').write('{"21": {"total": 94}}')
        open(os.path.join(docs, core.PASTA_ANTIGA_2, 'LEIA-ME.txt'), 'w').write('x')
        raiz = os.path.join(docs, core.PASTA_PROGRAMA)
        core.migrar_pasta_antiga(raiz, [docs])
        assert not os.path.exists(os.path.join(docs, core.PASTA_ANTIGA_2))
        assert sorted(os.listdir(raiz)) == ['README.txt', 'Steam - 76561190000000000'], os.listdir(raiz)
        save = core.descrever_pasta(os.path.join(docs, '76561190000000000'))
        (b,) = core.listar_backups(save, raiz)
        assert 'Backups_MISSIONS' in b.pasta.split(os.sep) and md5(b.arquivo) == md5(COMPLETO)
        assert core._ler_registro(save, raiz) == {'21': {'total': 94}}
        assert os.path.basename(raiz) == 'BKP_Saves_COTW_Mission_Rewind'


@teste
def pasta_com_ponto_da_099_vira_pasta_sem_ponto():
    with tempfile.TemporaryDirectory() as tmp:
        docs = os.path.join(tmp, 'Documentos')
        velha = os.path.join(docs, core.PASTA_ANTIGA_3)
        bk = os.path.join(velha, 'Steam - 76561190000000000', 'Backups_MISSIONS')
        _backup_falso(bk, '2026-11-18 21-34-36 - Antes de resetar Intisuyu',
                      __import__('datetime').datetime(2026, 11, 18, 21, 34, 36), COMPLETO)
        open(os.path.join(velha, 'LEIA-ME.txt'), 'w').write('x')
        raiz = os.path.join(docs, core.PASTA_PROGRAMA)
        core.migrar_pasta_antiga(raiz, [docs])
        assert not os.path.exists(velha)
        save = core.descrever_pasta(os.path.join(docs, '76561190000000000'))
        assert len(core.listar_backups(save, raiz)) == 1

        # as duas pastas existem (ex.: a nova foi criada antes da migração): junta sem perder nada
        _backup_falso(os.path.join(velha, 'Steam - 76561190000000000', 'Backups_MISSIONS'),
                      '2026-11-19 10-00-00 - Antes de resetar Te Awaroa',
                      __import__('datetime').datetime(2026, 11, 19, 10, 0, 0), COMPLETO)
        _backup_falso(os.path.join(velha, 'Epic - abc', 'Backups_MISSIONS'), '2026-11-20 10-00-00 - x',
                      __import__('datetime').datetime(2026, 11, 20, 10, 0, 0), COMPLETO)
        open(os.path.join(velha, 'LEIA-ME.txt'), 'w').write('x')
        core.migrar_pasta_antiga(raiz, [docs])
        assert not os.path.exists(velha)
        assert len(core.listar_backups(save, raiz)) == 2
        assert os.path.isdir(os.path.join(raiz, 'Epic - abc', 'Backups_MISSIONS'))


@teste
def backup_completo_obrigatorio_antes_do_reset():
    """0.9.9: sem backup completo, o programa pede para fazer; sem ele, não reseta."""
    import cotw_app
    from unittest import mock
    for resposta, espera_backup, espera_reset in ((True, 1, True), (False, 0, False)):
        with tempfile.TemporaryDirectory() as tmp:
            save = core.descrever_pasta(save_falso(tmp))
            perguntas = []

            def perguntar(titulo, m, **k):
                if m.startswith('Antes da primeira mudança'):
                    perguntas.append(m)
                    return resposta
                return True
            with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
                 mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
                 mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
                 mock.patch.object(cotw_app.messagebox, 'askyesno', perguntar), \
                 mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
                app = cotw_app.App()
                app.withdraw()
                app.iniciar()
                app.lista.selection_set('21')
                app.resetar()
                n_save = len(core.listar_backups_save(save, app.raiz))
                resetado = app.mapas[21].resetado
                # com backup completo já feito, a sugestão não aparece de novo
                if resposta:
                    perguntas.clear()
                    app.lista.selection_set('10')
                    app.resetar()
                    assert perguntas == [], perguntas
                app.destroy()
            assert n_save == espera_backup and resetado == espera_reset, (resposta, n_save, resetado)


@teste
def aviso_aparece_sempre_e_introducao_so_na_primeira_vez():
    import cotw_app
    from unittest import mock
    idiomas.salvar_config(visto_intro_1_1=False)
    cotw_app.App.mostrar_aviso_ao_abrir = True
    cotw_app.App.tutoriais_automaticos = True
    try:
        with tempfile.TemporaryDirectory() as tmp:
            save = core.descrever_pasta(save_falso(tmp))
            with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
                 mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
                 mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None):
                app = cotw_app.App()
                app.withdraw()
                app.iniciar()                # agenda o aviso, como ao abrir o programa
                app.after(400)
                app.update()
                janelas = lambda tipo: [w for w in app.winfo_children() if isinstance(w, tipo)]
                (aviso,) = janelas(cotw_app.JanelaAviso)
                textos = '\n'.join(aviso.textos)
                if aviso.primeira_vez:
                    assert all(x in textos.lower() for x in ('jogador', 'gratuito', 'backup', 'troféus')), textos
                    assert aviso.bt_continuar.instate(['disabled'])     # só libera depois dos quatro "Entendi"
                    for n in (0, 1, 2, 3):
                        aviso.entendi(n)
                    assert aviso.bt_continuar.instate(['!disabled'])
                else:
                    assert len(aviso.textos) == 1, textos               # quem já conhece vê uma frase só
                assert aviso.link_github.cget('text') == 'Código aberto no GitHub'
                assert janelas(cotw_app.JanelaIntro) == []
                aviso.fechar()
                app.update()
                app.after(300)
                app.update()
                (intro,) = janelas(cotw_app.JanelaIntro)
                paginas = []
                for _ in range(cotw_app.JanelaIntro.TOTAL):
                    paginas.append((intro.contador.cget('text'), intro.titulo.cget('text'),
                                    intro.bt_proximo.cget('text'), intro.texto.cget('text')))
                    intro.proximo()
                assert not intro.winfo_exists()
                assert idiomas.ler_config()['visto_intro_1_1'] is True
                assert not hasattr(intro, 'caixa_nao_mostrar')        # sem a caixinha "Não mostrar mais"
                # abrir o programa de novo: o aviso aparece, a introdução não (só na primeira vez)
                app.mostrar_boas_vindas()
                (aviso3,) = janelas(cotw_app.JanelaAviso)
                aviso3.fechar()
                app.update()
                app.after(300)
                app.update()
                assert janelas(cotw_app.JanelaAviso) == [] and janelas(cotw_app.JanelaIntro) == []
                app.mostrar_intro()         # mas o botão "Como usar" abre de novo
                app.mostrar_intro()         # (e não abre duas)
                assert len(janelas(cotw_app.JanelaIntro)) == 1
                app.destroy()
        assert paginas[0][0] == '1 de 8' and paginas[-1][0] == '8 de 8', paginas
        assert paginas[-1][2] == idiomas.t('intro_ultimo_botao') and paginas[0][2] == 'Próximo  →', paginas
        assert paginas[1][1] == idiomas.t('intro_titulo_2') and '"Ver detalhes"' in paginas[1][3], paginas[1]
        assert paginas[2][1] == idiomas.t('intro_titulo_3') and '"Sim, é este save"' in paginas[2][3]
        assert 'uma cópia' in paginas[3][3] and '2 dias' in paginas[3][3], paginas[3][3]
        assert 'filtro' in paginas[4][3], paginas[4][3]
        assert 'travou' in paginas[5][3] and 'botão laranja' in paginas[6][3], paginas[6][3]
        assert not any('{' in p[3] for p in paginas), 'sobrou campo sem preencher'
    finally:
        idiomas.salvar_config(visto_intro_1_1=True)
        cotw_app.App.mostrar_aviso_ao_abrir = False
        cotw_app.App.tutoriais_automaticos = False


@teste
def janela_de_restaurar_save_completo():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch.object(cotw_app.messagebox, 'askyesno', lambda *a, **k: True), \
             mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            info_antes = app.info.cget('text')
            assert app.fazer_backup_save()
            info_depois = app.info.cget('text')
            open(os.path.join(pasta, 'extra'), 'wb').write(b'x')
            jan = cotw_app.JanelaRestaurarSave(app, core.listar_backups_save(save, app.raiz))
            linha = jan.lista.item('0')['values']
            jan.restaurar()
            app.destroy()
        assert 'Nenhum backup do save completo' in info_antes and '1 backup(s) do save completo' in info_depois
        assert linha[1] == 'Original · Feito por você' and linha[2] == 'Steam' and 'MB' in linha[3], linha
        assert not os.path.exists(os.path.join(pasta, 'extra'))


@teste
def link_do_github_no_rodape_abre_a_pagina():
    import cotw_app
    from unittest import mock
    abertos = []
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        with mock.patch.object(core, 'encontrar_saves', lambda: [save]), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch('webbrowser.open', lambda url, *a, **k: abertos.append(url)):
            app = cotw_app.App()
            app.iniciar()
            app.update()
            link = app.link_github
            texto, cursor = link.cget('text'), str(link.cget('cursor'))
            link.event_generate('<Button-1>', x=3, y=3)
            app.update()
            app.destroy()
    assert texto == 'GitHub' and cursor == 'hand2', (texto, cursor)
    assert abertos == ['https://github.com/Sheeerpha/MissionRewind'], abertos


# ---------------------------------------------------------------------------
# v0.9.6: somente leitura, arquivo travado, sobras de restauração, limpeza e log
# ---------------------------------------------------------------------------

def marcar_somente_leitura(pasta):
    """Igual a 'attrib +r' em tudo: arquivos E pastas."""
    import subprocess
    subprocess.run(['attrib', '+r', os.path.join(pasta, '*'), '/s', '/d'], capture_output=True)
    subprocess.run(['attrib', '+r', pasta], capture_output=True)


def segurar_arquivo(caminho, segundos):
    """Outro programa (um 2º processo) abre o arquivo e o segura aberto por 'segundos'."""
    import subprocess
    codigo = ('import sys, time\nf = open(sys.argv[1], "rb")\nprint("ok", flush=True)\n'
              'time.sleep(float(sys.argv[2]))\n')
    p = subprocess.Popen([sys.executable, '-c', codigo, caminho, str(segundos)],
                         stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == 'ok'
    return p


def hashes(pasta):
    return {rel: md5(c) for rel, c in core._arquivos_da_pasta(pasta).items()}


@teste
def somente_leitura_nao_impede_backup_restauracao_nem_limpeza():
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        marcar_somente_leitura(pasta)
        assert core.eh_somente_leitura(os.path.join(pasta, core.NOME_ARQUIVO))
        assert core.eh_somente_leitura(os.path.join(pasta, 'slots', '0'))
        original = hashes(pasta)
        b = core.fazer_backup_save_completo(save, raiz)
        copia = [c for c in core._arquivos_da_pasta(b.pasta_arquivos).values()]
        assert copia and not any(core.eh_somente_leitura(c) for c in copia), 'a cópia herdou o somente leitura'
        open(os.path.join(pasta, 'novo'), 'wb').write(b'x')
        marcar_somente_leitura(pasta)
        core.restaurar_save_completo(save, b, raiz)     # antes: WinError 5
        assert hashes(pasta) == original
        assert not any('_tmp' in n for n in os.listdir(os.path.dirname(pasta)))
        # reset de missões com o arquivo de missões somente leitura também funciona
        marcar_somente_leitura(pasta)
        core.resetar_mapas(save, [10], raiz)
        assert 10 not in core.Save.abrir(save.arquivo).chaves


@teste
def limpeza_de_15_backups_com_somente_leitura_volta_para_5():
    import datetime
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        base = core.pasta_backups_save_completo(save, raiz)
        inicio = datetime.datetime.now() - datetime.timedelta(days=1)   # recentes (regra dos 3 dias)
        pastas = [_backup_falso(base, f's{i:02d}', inicio + datetime.timedelta(hours=i), pasta, completo=True)
                  for i in range(15)]
        marcar_somente_leitura(base)                      # como no PC do usuário que relatou o erro
        assert len(core.listar_backups_save(save, raiz)) == 15
        falhas = core.limpar_excesso_de_backups(save, raiz)
        restantes = [b.pasta for b in core.listar_backups_save(save, raiz)]
        assert falhas == [] and len(restantes) == core.LIMITE_SAVE, (falhas, restantes)
        assert pastas[0] in restantes, 'o mais antigo (protegido) não pode sair'
        assert set(restantes) == {pastas[0]} | set(pastas[11:]), restantes


@teste
def limpeza_que_falha_avisa_e_registra_no_log():
    import datetime
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        base = core.pasta_backups_save_completo(save, raiz)
        inicio = datetime.datetime.now() - datetime.timedelta(days=1)   # recentes (regra dos 3 dias)
        pastas = [_backup_falso(base, f's{i}', inicio + datetime.timedelta(hours=i), pasta, completo=True)
                  for i in range(7)]
        travado = segurar_arquivo(os.path.join(pastas[1], 'save', core.NOME_ARQUIVO), 30)
        try:
            falhas = core.limpar_excesso_de_backups(save, raiz)
        finally:
            travado.kill()
            travado.wait()
        assert [p for p, _ in falhas] == [pastas[1]], falhas
        assert 'Não foi possível apagar o backup antigo' in registro.conteudo_atual()


@teste
def arquivo_travado_por_outro_programa_nao_estraga_o_save():
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        b = core.fazer_backup_save_completo(save, raiz)
        open(os.path.join(pasta, 'progresso_novo'), 'wb').write(b'importante')
        antes = hashes(pasta)
        # um programa segura um arquivo do save o tempo todo: a restauração precisa
        # desistir de forma limpa, com o save exatamente como estava
        travado = segurar_arquivo(os.path.join(pasta, 'slots', '0', core.NOME_ARQUIVO), 30)
        try:
            try:
                core.restaurar_save_completo(save, b, raiz)
                raise AssertionError('deveria ter dado erro')
            except core.ErroSave as e:
                assert 'save continua como estava' in str(e) and e.caminho, e
        finally:
            travado.kill()
            travado.wait()
        assert hashes(pasta) == antes
        assert not any('_tmp' in n for n in os.listdir(os.path.dirname(pasta)))
        # o programa solta o arquivo logo depois: as novas tentativas resolvem sozinhas
        core.ESPERA = 0.3
        travado = segurar_arquivo(os.path.join(pasta, 'slots', '0', core.NOME_ARQUIVO), 0.5)
        try:
            core.restaurar_save_completo(save, b, raiz)
        finally:
            core.ESPERA = 0.05
            travado.kill()
            travado.wait()
        assert 'progresso_novo' not in hashes(pasta)


@teste
def sobra_anterior_tmp_nao_trava_e_vira_backup():
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        b = core.fazer_backup_save_completo(save, raiz)
        # sobras de versões antigas: nome fixo, com arquivos somente leitura
        sobra = pasta + '.anterior_tmp'
        shutil.copytree(pasta, sobra)
        open(os.path.join(sobra, 'unico_lugar_deste_progresso'), 'wb').write(b'nao perder')
        marcar_somente_leitura(sobra)
        sobra2 = pasta + '.restaurando_tmp'
        shutil.copytree(pasta, sobra2)
        marcar_somente_leitura(sobra2)
        assert [s.pasta for s in core.encontrar_saves([os.path.join(tmp, 'Documentos')])] == [pasta]
        core.restaurar_save_completo(save, b, raiz)     # antes: WinError 5 em toda tentativa
        assert not any('_tmp' in n for n in os.listdir(os.path.dirname(pasta))), os.listdir(os.path.dirname(pasta))
        guardadas = [x for x in core.listar_backups_save(save, raiz) if x.tipo == 'sobra']
        assert len(guardadas) == 1, guardadas
        assert os.path.isfile(os.path.join(guardadas[0].pasta_arquivos, 'unico_lugar_deste_progresso'))
        assert guardadas[0].titulo == 'Save anterior guardado de uma restauração interrompida'


@teste
def sobra_que_nao_da_para_mover_nao_bloqueia():
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        b = core.fazer_backup_save_completo(save, raiz)
        sobra = pasta + '.anterior_tmp'
        shutil.copytree(pasta, sobra)
        with mock.patch.object(core, '_guardar_sobra_como_backup', side_effect=PermissionError(13, 'negado')):
            resultados = core.recolher_sobras(save, raiz)
            assert [r.situacao for r in resultados] == ['falhou'], resultados
            core.restaurar_save_completo(save, b, raiz)      # mesmo assim restaura
        assert os.path.isdir(sobra), 'a sobra não pode ser apagada às cegas'


@teste
def log_um_por_abertura_guarda_5_e_mascara_dados_pessoais():
    with tempfile.TemporaryDirectory() as tmp:
        anterior = registro.arquivo_atual(), registro.PASTA
        try:
            for _ in range(7):
                registro.iniciar('0.0-teste', base=tmp)
            logs = sorted(os.listdir(tmp))
            assert len(logs) == registro.MAXIMO == 5, logs
            perfil = os.environ['USERPROFILE']
            registro.log(f'Save em {perfil}\\Documents\\Avalanche Studios\\COTW\\Saves\\76561198000004881')
            try:
                raise PermissionError(5, 'Acesso negado', perfil + '\\x')
            except PermissionError as e:
                registro.log_erro('Falhou', e)
            texto = registro.conteudo_atual()
        finally:
            registro._arquivo, registro.PASTA = anterior
        assert '%USERPROFILE%\\Documents' in texto and '7656…4881' in texto, texto
        assert perfil.lower() not in texto.lower() and '76561198000004881' not in texto
        assert os.environ['USERNAME'].lower() not in texto.lower(), texto
        assert 'Traceback' in texto and 'PermissionError' in texto


@teste
def verificacao_descobre_quem_usa_o_arquivo_e_somente_leitura():
    import diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        raiz = os.path.join(tmp, 'b')
        with mock.patch.object(diagnostico, 'processos_abertos', lambda: {}):
            r = diagnostico.verificar(save, raiz)
            assert r.itens == [], r.itens                                   # tudo pronto
            travado = segurar_arquivo(os.path.join(pasta, 'slots', '0', core.NOME_ARQUIVO), 30)
            try:
                usando = diagnostico.quem_usa(diagnostico.arquivos_em(pasta))
                r = diagnostico.verificar(save, raiz)
            finally:
                travado.kill()
                travado.wait()
            # (no ambiente de testes o python.exe é um "lançador" que abre um processo filho,
            #  por isso o número do processo pode ser outro; o nome do programa é o que importa)
            # (num PC com antivírus, ele também pode aparecer lendo o arquivo naquele instante)
            if usando is not None:
                assert any(p.exe == 'python.exe' for p in usando), usando
                assert all(i.tipo == 'em_uso' and i.nivel == 'impede' for i in r.itens), r.itens
                assert any('python.exe' in i.texto for i in r.itens), r.itens
            else:
                assert not r.impedimentos
                print('Restart Manager indisponível: verificação do processo não realizada.')
            marcar_somente_leitura(pasta)
            r = diagnostico.verificar(save, raiz)
            (item,) = r.itens
            assert item.tipo == 'somente_leitura' and len(item.dados['itens']) >= 4, item
            assert diagnostico.corrigir_somente_leitura(item.dados['itens']) == len(item.dados['itens'])
            assert diagnostico.verificar(save, raiz).itens == []


@teste
def verificacao_programas_abertos_jogo_e_nuvem():
    import diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        abertos = {'steam.exe': [11], 'onedrive.exe': [12], 'googledrivefs.exe': [13], 'explorer.exe': [1]}
        with mock.patch.object(diagnostico, 'processos_abertos', lambda: abertos), \
             mock.patch.object(core, 'jogo_aberto', lambda: True):
            r = diagnostico.verificar(save, os.path.join(tmp, 'b'))
        assert [(i.tipo, i.nivel) for i in r.itens] == [('jogo', 'impede'), ('steam', 'atencao'),
                                                        ('onedrive', 'atencao'), ('googledrive', 'atencao')], r.itens
        assert r.jogo_aberto and len(r.impedimentos) == 1 and len(r.avisos) == 3
    with mock.patch.dict(os.environ, {'OneDrive': r'C:\Users\Fulano\OneDrive'}):
        assert diagnostico.pasta_de_nuvem(r'C:\Users\Fulano\OneDrive\Documentos\Avalanche Studios') == 'OneDrive'
    assert diagnostico.pasta_de_nuvem(r'D:\OneDrive - Empresa\Documentos\x') == 'OneDrive'
    assert diagnostico.pasta_de_nuvem(r'G:\Meu Drive\Saves') == 'Google Drive'
    assert diagnostico.pasta_de_nuvem(r'C:\Users\X\Dropbox\Saves') == 'Dropbox'
    assert diagnostico.pasta_de_nuvem(tempfile.gettempdir()) is None
    assert diagnostico.JOGO == 'thehuntercotw_f.exe'


@teste
def botoes_de_fechar_nunca_usam_forca():
    import diagnostico
    from unittest import mock
    chamados = []
    popen = lambda args, **k: chamados.append(list(args))
    with mock.patch.object(diagnostico.subprocess, 'Popen', popen), \
         mock.patch.object(diagnostico, 'caminho_do_steam', lambda: r'C:\Steam\steam.exe'), \
         mock.patch.object(diagnostico, 'caminho_do_onedrive', lambda: r'C:\OD\OneDrive.exe'):
        assert diagnostico.fechar_steam()
        exe = diagnostico.fechar_onedrive()
        diagnostico.reabrir_onedrive(exe)
    assert chamados == [[r'C:\Steam\steam.exe', '-shutdown'], [r'C:\OD\OneDrive.exe', '/shutdown'],
                        [r'C:\OD\OneDrive.exe', '/background']], chamados
    rodados = []

    class R:
        returncode = 128
    with mock.patch.object(diagnostico.subprocess, 'run', lambda args, **k: rodados.append(list(args)) or R()):
        assert diagnostico.fechar_normalmente('EpicGamesLauncher.exe') is False
    assert rodados == [['taskkill', '/im', 'EpicGamesLauncher.exe']] and '/f' not in rodados[0], rodados


@teste
def causa_do_erro_somente_leitura_em_uso_e_acesso_controlado():
    import diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        arq = os.path.join(tmp, 'arquivo')
        open(arq, 'wb').write(b'x')
        marcar_somente_leitura(tmp)
        erro = PermissionError(13, 'Acesso negado', arq)
        with mock.patch.object(core, 'acesso_controlado_ligado', lambda: False):
            c = diagnostico.descobrir_causa(erro, None, 'app.exe')
        assert c.encontrada and 'somente leitura' in c.textos[0] and 'Acesso Controlado' not in ' '.join(c.textos)
        core.tirar_somente_leitura_de_tudo(tmp)
        travado = segurar_arquivo(arq, 30)
        try:
            with mock.patch.object(core, 'acesso_controlado_ligado', lambda: False):
                c = diagnostico.descobrir_causa(core.ErroSave('x', original=erro, caminho=tmp), tmp, 'app.exe')
        finally:
            travado.kill()
            travado.wait()
        if idiomas.t('causa_processo_desconhecido') in c.textos:
            assert not c.encontrada
        else:
            assert c.encontrada and any('python.exe' in x for x in c.textos), c.textos
        # Acesso Controlado só é "a causa" se estiver ligado E o Windows registrou bloqueio
        with mock.patch.object(core, 'acesso_controlado_ligado', lambda: True), \
             mock.patch.object(diagnostico, 'cfa_bloqueou_recentemente', lambda exe: True):
            c = diagnostico.descobrir_causa(PermissionError(13, 'x', arq), None, 'app.exe')
        assert c.cfa_confirmado and c.textos[0] == idiomas.t('causa_cfa_confirmado'), c.textos
        with mock.patch.object(core, 'acesso_controlado_ligado', lambda: True), \
             mock.patch.object(diagnostico, 'cfa_bloqueou_recentemente', lambda exe: False):
            c = diagnostico.descobrir_causa(PermissionError(13, 'x', arq), None, 'app.exe')
        assert not c.cfa_confirmado and idiomas.t('causa_cfa_possivel') in c.textos, c.textos
        with mock.patch.object(core, 'acesso_controlado_ligado', lambda: False):
            c = diagnostico.descobrir_causa(PermissionError(13, 'x', arq), None, 'app.exe')
        assert not any('Acesso Controlado' in x for x in c.textos), c.textos
    assert diagnostico.cfa_bloqueou_recentemente(r'C:\nao\existe.exe') in (False, None)


@teste
def log_mascara_tambem_o_nome_curto_do_usuario():
    from unittest import mock
    longo, curto = r'C:\Users\fulanodetal', r'C:\Users\FULANO~1'
    with mock.patch.dict(os.environ, {'USERPROFILE': longo, 'USERNAME': 'fulanodetal'}), \
         mock.patch.object(registro, '_nome_curto', lambda p: curto if p == longo else ''):
        texto = registro.mascarar(rf'{curto}\AppData\Local\Temp\x e {longo}\Documents e C:/Users/FULANO~1/y')
    assert 'FULANO~1' not in texto and 'fulanodetal' not in texto, texto
    assert texto.count('%USERPROFILE%') == 3, texto


def _app_de_teste(tmp, save, extra=()):
    """Abre a janela com um save falso; 'extra' = outros mock.patch."""
    import contextlib
    import cotw_app
    from unittest import mock
    pilha = contextlib.ExitStack()
    for p in [mock.patch.object(core, 'encontrar_saves', lambda: [save]),
              mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')),
              mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None),
              mock.patch.object(cotw_app.messagebox, 'askyesno', lambda *a, **k: True),
              mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None),
              *extra]:
        pilha.enter_context(p)
    app = cotw_app.App()
    app.withdraw()
    app.iniciar()
    app.update()
    return app, pilha


def _tamanho_da_fonte(widget):
    from tkinter import font as tkfont
    return abs(tkfont.Font(font=widget.cget('font')).actual('size'))


@teste
def mapa_em_breve_aparece_na_lista_sem_entrar_em_nada():
    import cotw_app, datetime
    from unittest import mock
    # mapa anunciado de mentira (o Goodnight Ranch já chegou: virou a chave 22)
    gn = core.MapaEmBreve('novo', 'Mapa Novo', datetime.date(2026, 12, 8))
    with mock.patch.object(core, 'EM_BREVE', (gn,)):
        assert core.mapas_em_breve(gn.chega - datetime.timedelta(days=1)) == [gn]
        assert core.mapas_em_breve(gn.chega) == []             # no dia em que sai, a tarja some
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save, [mock.patch.object(core, 'mapas_em_breve', lambda hoje=None: [gn])])
        with pilha:
            app.avisos_aceitos = app.save_confirmado = True
            app.atualizar_passos()
            (linha,) = app.lista.breves
            assert linha.mapa is gn and linha.tarja.cget('text') == idiomas.t('em_breve_tarja').upper()
            assert 'novo' not in app.lista.get_children()
            app.marcar_todos()
            assert all(core.nome_do_mapa(int(i)) != gn.nome for i in app.lista.selection())
            app.desmarcar_todos()
            linha.ao_clicar(gn)
            app.update()
            assert app.em_breve is gn and app._banner_info[0] == 'novo' and app._banner_info[2] == gn.nome
            assert app.bt_reset.instate(['disabled'])
            # buscar pelo nome: o mapa continua à vista, sem o aviso de "nada encontrado"
            app.lista.filtrar('mapa novo', False)
            assert linha.winfo_manager() and app.lista.vazio is None
            app.lista.filtrar('', True)                    # "Com progresso": some
            assert not linha.winfo_manager()
            app.lista.filtrar('', False)
            # um mapa de verdade tira o "Em breve" do painel
            app.ao_focar(int(app.lista.get_children()[0]))
            assert app.em_breve is None
            app.destroy()
    import faixa_mapa
    assert faixa_mapa._brasao(22) is not None and faixa_mapa._original(22) is not None
    assert core.nome_do_mapa(22) == 'Goodnight Ranch' and 22 in faixa_mapa.CORES and core.mapas_em_breve() == []


@teste
def acessibilidade_muda_cores_texto_e_fica_salva():
    import cotw_app, temas
    try:
        with tempfile.TemporaryDirectory() as tmp:
            save = core.descrever_pasta(save_falso(tmp))
            app, pilha = _app_de_teste(tmp, save)
            with pilha:
                temas.definir('claro', salvar=False)
                app.save_confirmado = True
                verde = temas.cor('destaque')
                tamanho = _tamanho_da_fonte(app.credito)
                assert abs(temas.TEXTO - 1.0) < 1e-9         # tamanho de antes (100/125/150)
                app.mudar_acessibilidade(daltonismo='tritan', texto=150)
                assert abs(temas.TEXTO - 1.5) < 1e-9
                assert temas.cor('destaque') != verde
                assert temas.cor('destaque') == temas.PALETAS_DALTONISMO['tritan']['claro'][0]
                assert _tamanho_da_fonte(app.credito) > tamanho, (tamanho, _tamanho_da_fonte(app.credito))
                assert app.save_atual.pasta == save.pasta and app.save_confirmado     # nada se perde
                assert app.config_aberto and app.seletor_daltonismo.atual == 'tritan'
                assert app.dalt_desc.cget('text') == idiomas.t('dalt_desc_tritan')
                for tipo in temas.TIPOS_DALTONISMO:          # os 5 tipos montam a janela sem erro
                    app.mudar_acessibilidade(daltonismo=tipo)
                    assert temas.daltonismo() == tipo
                app.mudar_acessibilidade(daltonismo='tritan')
                assert idiomas.ler_config()['acessibilidade']['texto'] == 150
                idiomas.salvar_config(acessibilidade={'texto': 115})       # escolha da versão de teste
                temas.ler_acessibilidade()
                assert temas.ACESSIBILIDADE['texto'] == 115
                idiomas.salvar_config(acessibilidade={'texto': 150, 'daltonismo': 'tritan'})
                temas.ler_acessibilidade()
                app.mudar_acessibilidade(contraste=True)
                assert temas.cor('texto') == '#000000'
                temas.ler_acessibilidade()                                 # como ao abrir de novo
                assert temas.daltonismo() == 'tritan' and temas.ACESSIBILIDADE['contraste']
                idiomas.salvar_config(acessibilidade={'daltonismo': True})   # formato antigo (liga/desliga)
                temas.ler_acessibilidade()
                assert temas.daltonismo() == 'deutan'
                app.mudar_acessibilidade(daltonismo='nenhum', contraste=False, texto=100, fonte_simples=True)
                assert temas.cor('destaque') == temas._BASE['claro']['destaque'] and temas.FONTE == 'Segoe UI'
                app.destroy()
    finally:
        temas.definir_acessibilidade(salvar=False, **temas.ACESSIBILIDADE_PADRAO)


# ---- Simulação de daltonismo (Machado, Oliveira e Fernandes, 2009), só para conferir as paletas
_MACHADO = {
    'protan': ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    'deutan': ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    'tritan': ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
    # severidade 0.6: as formas mais fracas (protanomalia, deuteranomalia)
    'protan06': ((0.385450, 0.769005, -0.154455), (0.100526, 0.829802, 0.069673), (-0.007442, -0.022190, 1.029632)),
    'deutan06': ((0.498864, 0.674741, -0.173604), (0.205199, 0.754872, 0.039929), (-0.011131, 0.030969, 0.980162)),
}


def _lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _enc(v):
    v = min(1, max(0, v))
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def _simular(cor, tipo):
    l = [_lin(int(cor[i:i + 2], 16) / 255) for i in (1, 3, 5)]
    if tipo is None:
        return [_enc(v) for v in l]
    if tipo == 'acromato':
        return [_enc(0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2])] * 3
    m = _MACHADO[tipo]
    return [_enc(sum(m[i][j] * l[j] for j in range(3))) for i in range(3)]


def _contraste(a, b):
    lum = lambda s: sum(k * _lin(v) for k, v in zip((0.2126, 0.7152, 0.0722), s))
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _de2000(c1, c2):
    import math

    def lab(s):
        r, g, b = [_lin(v) for v in s]
        x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
        y = 0.2126 * r + 0.7152 * g + 0.0722 * b
        z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
        f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
        return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))
    L1, a1, b1 = lab(c1)
    L2, a2, b2 = lab(c2)
    Cm = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    G = 0.5 * (1 - math.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p, h2p = math.degrees(math.atan2(b1, a1p)) % 360, math.degrees(math.atan2(b2, a2p)) % 360
    dL, dC, dh = L2 - L1, C2p - C1p, h2p - h1p
    if C1p * C2p == 0:
        dh = 0
    elif dh > 180:
        dh -= 360
    elif dh < -180:
        dh += 360
    dH = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2))
    Lm, Cmp = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hm = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hm = (h1p + h2p) / 2
    else:
        hm = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hm - 30)) + 0.24 * math.cos(math.radians(2 * hm))
         + 0.32 * math.cos(math.radians(3 * hm + 6)) - 0.20 * math.cos(math.radians(4 * hm - 63)))
    Sl = 1 + 0.015 * (Lm - 50) ** 2 / math.sqrt(20 + (Lm - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cmp, 1 + 0.015 * Cmp * T
    Rt = -2 * math.sqrt(Cmp ** 7 / (Cmp ** 7 + 25 ** 7)) * math.sin(math.radians(60 * math.exp(-((hm - 275) / 25) ** 2)))
    return math.sqrt((dL / Sl) ** 2 + (dC / Sc) ** 2 + (dH / Sh) ** 2 + Rt * (dC / Sc) * (dH / Sh))


@teste
def paletas_de_daltonismo_passam_na_simulacao():
    """Para cada tipo: as 4 cores importantes bem diferentes (CIEDE2000) para quem tem aquele tipo
    (forte e fraco) e para quem vê normal, e todas legíveis no fundo e com o texto dos botões."""
    import temas
    minimo = {('destaque', 'voltar'): 30, ('destaque', 'aviso'): 18, ('destaque', 'erro'): 18,
              ('voltar', 'erro'): 10, ('aviso', 'erro'): 10, ('voltar', 'aviso'): 10}
    minimo_cinza = {par: (15 if par == ('destaque', 'voltar') else 10) for par in minimo}
    fundo = {'claro': '#ffffff', 'escuro': '#191c1a'}
    texto_botao = {'claro': '#ffffff', 'escuro': '#0d1a13'}
    problemas = []
    assert set(temas.PALETAS_DALTONISMO) == set(temas.TIPOS_DALTONISMO) - {'nenhum'}
    for tipo, temas_ in temas.PALETAS_DALTONISMO.items():
        for tema, cores in temas_.items():
            p = dict(zip(('destaque', 'voltar', 'aviso', 'erro'), cores))
            for visao in [tipo] + ([tipo + '06'] if tipo in ('protan', 'deutan') else []) + [None]:
                s = {k: _simular(v, visao) for k, v in p.items()}
                for (a, b), m in (minimo_cinza if tipo == 'acromato' else minimo).items():
                    d = _de2000(s[a], s[b])
                    if d < m:
                        problemas.append(f'{tipo}/{tema}/{visao}: {a}x{b} = {d:.1f} (< {m})')
                for k in p:
                    c = _contraste(s[k], _simular(fundo[tema], visao))
                    if c < 4.5:
                        problemas.append(f'{tipo}/{tema}/{visao}: {k} no fundo = {c:.2f}')
                for k in ('destaque', 'voltar'):
                    c = _contraste(s[k], _simular(texto_botao[tema], visao))
                    if c < 4.5:
                        problemas.append(f'{tipo}/{tema}/{visao}: texto do botão {k} = {c:.2f}')
            # o programa usa mesmo estas cores quando o tipo é escolhido
            temas.definir_acessibilidade(salvar=False, daltonismo=tipo)
            try:
                assert temas.CORES[tema]['destaque'] == p['destaque'] and temas.CORES[tema]['erro'] == p['erro']
            finally:
                temas.definir_acessibilidade(salvar=False, daltonismo='nenhum')
    assert not problemas, '\n'.join(problemas)

@teste
def historico_anota_cada_mudanca_e_monta_dos_backups_antigos():
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        assert core.ler_historico(save, raiz) == ([], False)
        # save mexido "antes da 1.0": só existe o backup, sem historico.json
        k1, k2 = sorted(core.Save.abrir(save.arquivo).chaves)[:2]
        import json
        antigo = core.fazer_backup(save, raiz, 'reset', chaves=(k1,))
        assert core.ler_historico(save, raiz)[1] is False      # feito agora: não é "de antes da 1.0"
        info = os.path.join(antigo.pasta, 'info.json')
        dados = json.load(open(info, encoding='utf-8'))
        dados['criado_em'] = '2026-01-01T10:00:00'
        json.dump(dados, open(info, 'w', encoding='utf-8'))
        itens, dos_backups = core.ler_historico(save, raiz)
        assert dos_backups and [i['acao'] for i in itens] == ['reset'] and itens[0]['chaves'] == [k1]
        # agora com o histórico de verdade: o reset não aparece duas vezes
        core.resetar_mapas(save, [k2], raiz)
        core.fazer_backup_save_completo(save, raiz)
        itens, _ = core.ler_historico(save, raiz)
        acoes = [i['acao'] for i in itens]
        assert acoes == ['backup_save', 'reset', 'reset'], acoes
        assert itens[1]['chaves'] == [k2]
        textos = [core.texto_do_historico(i) for i in itens]
        assert core.nome_do_mapa(k2) in textos[1] and core.nome_do_mapa(k1) in textos[2], textos
        assert core.texto_do_historico({'acao': 'voltar', 'chaves': [13], 'n': 3, 'quando': '2026-01-01T10:00:00'}) \
            == idiomas.t('hist_voltar', n=3, mapa='Revontuli Coast')
        assert idiomas.t('hist_recomecar', mapa='Revontuli Coast') == core.texto_do_historico({'acao': 'voltar', 'chaves': [13], 'n': 0,
                                                        'quando': '2026-01-01T10:00:00'})
        # restaurar missões também entra
        backup = core.listar_backups(save, raiz)[0]
        core.restaurar_backup(save, backup, raiz)
        assert core.ler_historico(save, raiz)[0][0]['acao'] == 'restaurar_missoes'


@teste
def janela_de_historico_e_limpar_cache():
    import cotw_app, jogo
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            janela = cotw_app.JanelaHistorico(app, save)
            assert janela.linhas == []                      # nada feito ainda
            janela.destroy()
            k = sorted(app.mapas)[0]
            core.resetar_mapas(save, [k], app.raiz)
            janela = cotw_app.JanelaHistorico(app, save)
            assert janela.linhas and core.nome_do_mapa(k) in janela.linhas[0], janela.linhas
            janela.destroy()
            # limpar cache: apaga nomes, pasta do jogo e pastas achadas sozinho; mantém as escolhidas
            cache = os.path.join(idiomas.pasta_config(), jogo.CACHE)
            open(cache, 'w').write('{}')
            idiomas.salvar_config(pasta_jogo='X:\\jogo', atualizacao_tag='v9', idioma='pt',
                                  locais_saves=[{'pasta': 'X:\\a', 'origem': 'auto'},
                                                {'pasta': 'X:\\b', 'origem': 'manual'}])
            cotw_app.JanelaLimparCache(app).destroy()       # abre sem erro
            cotw_app.limpar_cache()
            cfg = idiomas.ler_config()
            assert not os.path.exists(cache)
            assert 'pasta_jogo' not in cfg and 'atualizacao_tag' not in cfg and cfg.get('idioma') == 'pt'
            assert cfg['locais_saves'] == [{'pasta': 'X:\\b', 'origem': 'manual'}]
            app.limpar_cache()                              # a janela é remontada e o save continua
            assert app.save_atual is not None and os.path.normcase(app.save_atual.pasta) == os.path.normcase(save.pasta)
            assert 'X:\\b' in app.pastas_sumidas            # pasta escolhida à mão que não existe mais
            app.esquecer_pasta('X:\\b')
            assert not app.pastas_sumidas and not any(l['pasta'] == 'X:\\b' for l in app._locais_lembrados())
            app.destroy()
        idiomas.salvar_config(locais_saves=[])


@teste
def pastas_de_save_ficam_lembradas_e_avisa_quando_somem():
    import cotw_app
    from unittest import mock
    idiomas.salvar_config(locais_saves=[])
    with tempfile.TemporaryDirectory() as tmp:
        p = tres_saves(tmp)
        docs = os.path.join(tmp, 'Documentos')
        achados = {'lista': core.encontrar_saves([docs])}
        with mock.patch.object(core, 'encontrar_saves', lambda: achados['lista']), \
             mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')), \
             mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None), \
             mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            app.update()
            lembradas = {l['pasta']: l['origem'] for l in app._locais_lembrados()}
            assert len(lembradas) == 3 and set(lembradas.values()) == {'auto'}, lembradas
            # a busca automática "não acha" mais o Steam antigo, mas ele continua lembrado
            achados['lista'] = [s for s in achados['lista'] if s.pasta != p['steam_antigo']]
            app.atualizar_saves()
            assert len(app.saves) == 3 and not app.pastas_sumidas
            # a pasta some de verdade: aviso com o caminho
            shutil.rmtree(p['steam_antigo'])
            app.atualizar_saves()
            assert app.pastas_sumidas == [p['steam_antigo']] and len(app.saves) == 2
            assert app.caixa_sumidas.winfo_manager() == 'pack'
            app.esquecer_pasta(p['steam_antigo'])
            assert not app.caixa_sumidas.winfo_manager()
            # escolher a pasta "Avalanche Studios" (ou acima): acha o save lá dentro e lembra como manual
            outra = save_falso(tmp, sub=('OutroLugar', 'Avalanche Studios', 'COTW', 'Saves', '76561190000000009'))
            with mock.patch.object(cotw_app.filedialog, 'askdirectory',
                                   lambda **k: os.path.join(tmp, 'Documentos', 'OutroLugar')):
                app.escolher_pasta()
            assert os.path.normcase(app.save_atual.pasta) == os.path.normcase(outra)
            assert app.save_atual.origem == 'manual'
            assert {l['pasta']: l['origem'] for l in app._locais_lembrados()}[outra] == 'manual'
            app.update()
            assert 'escolhido por você' in app.p1_sub.cget('text')
            # painel "Trocar": um cartão por save, com o progresso do mapa escolhido
            k = sorted(app.mapas)[0]
            app.modo, app.foco = 'voltar', k      # no "Voltar missões" o mapa escolhido continua ao trocar
            app.alternar_trocar(True)
            assert len(app.linhas_saves) == len(app.saves) == 3, app.linhas_saves
            assert all(texto.startswith('Conta ') for _, texto in app.linhas_saves), app.linhas_saves
            epic = next(s for s, _ in app.linhas_saves if s.plataforma == 'Epic')
            app.usar_save(epic)
            assert app.save_atual is epic and app.foco == k
            app.destroy()
    idiomas.salvar_config(locais_saves=[])


@teste
def confirmacao_e_pronto_dizem_por_onde_abrir_o_jogo():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.save_confirmado = True
            m = app.mapas[sorted(app.mapas)[0]]
            janela = cotw_app.JanelaConfirmarReset(app, [m])
            assert janela.texto_abrir == 'Depois, abra o jogo pela STEAM.', janela.texto_abrir
            janela.destroy()
            janela = cotw_app.JanelaPronto(app, [m.chave])
            assert janela.texto_abrir == 'Abra o jogo pela STEAM'
            janela.destroy()
            app.destroy()
        idiomas.salvar_config(locais_saves=[])

@teste
def linha_de_status_da_verificacao():
    import diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        res = {'r': diagnostico.Resultado()}
        app, pilha = _app_de_teste(tmp, save, [mock.patch.object(diagnostico, 'verificar', lambda s, r: res['r'])])
        with pilha:
            textos = [app.status_verif.cget('text')]
            res['r'] = diagnostico.Resultado([diagnostico.Item('steam', 'atencao', 'x')])
            app.verificar_agora()
            textos.append(app.status_verif.cget('text'))
            res['r'] = diagnostico.Resultado([diagnostico.Item('jogo', 'impede', 'x')])
            app.verificar_agora()
            textos.append(app.status_verif.cget('text'))
            app.destroy()
    assert all(x.startswith('●') for x in textos) and len(set(textos)) == 3, textos
    assert all(palavra in linha for palavra, linha in zip(('save', 'aviso', 'problema'), textos)), textos


@teste
def janela_de_verificacao_so_fecha_quando_resolve_e_avisos_pedem_leitura():
    import cotw_app, diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        res = {'r': diagnostico.Resultado([diagnostico.Item('jogo', 'impede', 'O jogo está aberto.')])}
        app, pilha = _app_de_teste(tmp, save, [mock.patch.object(diagnostico, 'verificar', lambda s, r: res['r'])])
        with pilha:
            # passo 1 mostra o resumo dos itens e a dica de abrir os detalhes
            resumo = [w.cget('text') for w in app.resumo_itens.winfo_children()]
            assert resumo == ['⛔  O jogo está aberto'], resumo
            assert 'Ver detalhes' in app.dica_detalhes.cget('text')
            # algo impede: sem "Fechar", o X não fecha, e só libera quando resolve
            j = cotw_app.JanelaVerificacao(app, 'info', res['r'])
            app.update()
            assert j.titulo_estado.cget('text') == idiomas.t('verif_estado_impede')
            textos = [w.cget('text') for w in j.barra.winfo_children()]
            assert 'Fechar' not in textos and 'Sair do programa' in textos, textos
            j._ao_fechar_no_x()
            assert j.winfo_exists() and idiomas.t('verif_nao_fecha') in j.mensagem.cget('text')
            res['r'] = diagnostico.Resultado()
            j._auto_verificar()
            assert j.titulo_estado.cget('text') == idiomas.t('verif_estado_ok')
            assert 'Resolvido' in j.mensagem.cget('text') and j.bt_seguir.cget('text') == 'Fechar'
            j.bt_seguir.invoke()
            app.update()
            # só avisos: "Li, pode seguir" aceita os avisos e fecha
            res['r'] = diagnostico.Resultado([diagnostico.Item('steam', 'atencao', 'O Steam está aberto.')])
            app.verificar_agora()
            app.avisos_aceitos = False
            j = cotw_app.JanelaVerificacao(app, 'info', res['r'])
            app.update()
            assert j.titulo_estado.cget('text') == idiomas.t('verif_estado_atencao')
            assert j.bt_seguir.cget('text') == 'Li, pode seguir'
            j.bt_seguir.invoke()
            app.update()
            assert app.avisos_aceitos and not j.winfo_exists()
            app.destroy()


@teste
@so_com_amostras
def acha_missoes_mudadas_por_atualizacao_do_jogo():
    import voltar
    s = core.Save.abrir(COMPLETO)
    # o save de exemplo é de antes de uma atualização que pôs etapas novas nestas missões
    assert voltar.missoes_mudadas(s, 14) == [0x24a, 0x24c], voltar.missoes_mudadas(s, 14)   # New England
    assert voltar.missoes_mudadas(s, 16) == [0x20]                                            # Emerald Coast
    assert voltar.missoes_mudadas(s, 10) == []


@teste
def mapa_mudado_pelo_jogo_ganha_aviso_na_lista_e_no_reset():
    import cotw_app, voltar
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save, [
            mock.patch.object(voltar, 'missoes_mudadas', lambda s, k: [7] if k == 21 else [])])
        with pilha:
            app.recarregar()
            assert app.mudados == {21: [7]}, app.mudados
            assert app.lista.linhas['21'].alerta.cget('text') == '⚠'
            outros = [i for i in app.lista.linhas if i != '21']
            assert all(app.lista.linhas[i].alerta.cget('text') == '' for i in outros)
            assert 'atualização do jogo' in app.lista.linhas['21'].dica()
            app.avisos_aceitos = True
            app.confirmar_save()
            assert app.fazer_backup_save(perguntar_ok=False, ja_verificado=True)
            app.trocar_modo('resetar')
            app.lista.selection_set(('21',))
            app.atualizar_passos()
            app.update()

            def textos(w):
                out = []
                for f in w.winfo_children():
                    try:
                        out.append(str(f.cget('text')))
                    except Exception:
                        pass
                    out += textos(f)
                return out
            assert any('Uma atualização do jogo mudou missões de' in x for x in textos(app)), 'sem aviso no reset'
            app.destroy()


@teste
def verificacao_antes_do_reset_com_jogo_aberto_cancela_sem_alterar():
    import cotw_app, diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        jogo = diagnostico.Resultado([diagnostico.Item('jogo', 'impede', 'O jogo está aberto.')])
        app, pilha = _app_de_teste(tmp, save, [mock.patch.object(diagnostico, 'verificar', lambda s, r: jogo)])
        vistos = {}

        def clicar():
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaVerificacao)]
            vistos['seguir_desativado'] = j.bt_seguir.instate(['disabled'])
            vistos['textos'] = [w.cget('text') for w in j.barra.winfo_children()]
            j.cancelar()
        with pilha:
            antes = md5(save.arquivo)
            app.lista.selection_set('21')
            app.after(300, clicar)
            app.resetar()
            depois = md5(save.arquivo)
            app.destroy()
    assert vistos['seguir_desativado'] and 'Continuar mesmo assim' in vistos['textos'], vistos
    assert antes == depois, 'cancelar na verificação não pode alterar o save'


@teste
def verificacao_continuar_mesmo_assim_e_fechar_steam():
    import cotw_app, diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        prog = diagnostico.ProgramaUsando(1, 'Steam', 'steam.exe')
        estado = {'r': diagnostico.Resultado([diagnostico.Item('em_uso', 'impede', 'usado pelo Steam',
                                                                {'programa': prog})])}
        pedidos = []

        def fechar_steam():
            pedidos.append('steam')
            estado['r'] = diagnostico.Resultado()     # depois de fechar, nada mais impede
            return True
        app, pilha = _app_de_teste(tmp, save, [
            mock.patch.object(diagnostico, 'verificar', lambda s, r: estado['r']),
            mock.patch.object(diagnostico, 'fechar_steam', fechar_steam),
            mock.patch.object(diagnostico, 'esta_aberto', lambda exe: False)])
        vistos = {}

        def clicar():
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaVerificacao)]
            botoes = j.botoes_itens
            vistos['botoes'] = [b.cget('text') for b in botoes]
            botoes[0].invoke()                                # "Fechar Steam"
            app.update()
            vistos['depois'] = j.bt_seguir.cget('text')        # agora: "Continuar"
            j.bt_seguir.invoke()
        with pilha:
            app.lista.selection_set('21')
            app.after(300, clicar)
            app.resetar()
            resetado = app.mapas[21].resetado
            app.destroy()
    assert vistos['botoes'] == ['Fechar Steam'] and pedidos == ['steam'], (vistos, pedidos)
    assert vistos['depois'] == 'Continuar' and resetado, vistos


@teste
def janela_de_erro_mostra_a_causa_e_copia_detalhes():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save, [mock.patch.object(core, 'acesso_controlado_ligado', lambda: False)])
        with pilha:
            alvo = os.path.join(tmp, 'Documentos', 'pasta_teimosa')
            os.makedirs(alvo)
            marcar_somente_leitura(alvo)
            erro = core.ErroSave('Não consegui trocar a pasta do save.', original=PermissionError(13, 'negado', alvo),
                                 caminho=alvo)
            j = app.mostrar_erro(erro, 'Teste', prefixo='nao_foi_possivel_restaurar')
            j.copiar()
            copiado = app.clipboard_get()
            texto, aviso = j.texto, j.aviso.cget('text')
            app.destroy()
            core.tirar_somente_leitura_de_tudo(alvo)
    assert idiomas.t('erro_causa_encontrada') in texto and 'somente leitura' in texto, texto
    assert 'Acesso Controlado' not in texto, texto
    assert aviso == idiomas.t('detalhes_copiados') and f'Mission Rewind {cotw_app.VERSAO}' in copiado, aviso
    assert os.environ['USERPROFILE'].lower() not in copiado.lower() and '%USERPROFILE%' in copiado


@teste
def botao_logs_abre_a_pasta_e_sobra_vira_aviso_ao_abrir():
    import cotw_app
    from unittest import mock
    abertos = []
    with tempfile.TemporaryDirectory() as tmp:
        pasta = save_falso(tmp)
        save = core.descrever_pasta(pasta)
        shutil.copytree(pasta, pasta + '.anterior_tmp')            # sobra de uma versão antiga
        app, pilha = _app_de_teste(tmp, save, [mock.patch.object(cotw_app.os, 'startfile', abertos.append)])
        with pilha:
            aviso = app.aviso_discreto.cget('text')
            app.bt_logs.invoke()
            app.destroy()
        assert not os.path.exists(pasta + '.anterior_tmp')
    assert abertos == [registro.pasta()], abertos
    assert all(t in aviso for t in ('restauração anterior', 'backup completo')), aviso


@teste
def aviso_de_versao_nova():
    import atualizacao, datetime
    from unittest import mock
    assert atualizacao.numero('v0.9.7-beta') == (0, 9, 7) and atualizacao.numero('0.9.7 (Beta)') == (0, 9, 7)
    assert atualizacao.mais_nova('v0.9.10-beta', '0.9.7 (Beta)') and atualizacao.mais_nova('v1.0.0', '0.9.7 (Beta)')
    assert not atualizacao.mais_nova('v0.9.7-beta', '0.9.7 (Beta)') and not atualizacao.mais_nova('', '0.9.7')
    with tempfile.TemporaryDirectory() as tmp:
        consultas = []
        nova = atualizacao.Novidade('v0.9.8-beta',
                                    'https://github.com/Sheeerpha/ResetMissionsCOTW/releases/tag/v0.9.8-beta')

        def consultar():
            consultas.append(1)
            return nova
        with mock.patch.object(idiomas, 'ARQUIVO_PREF', os.path.join(tmp, 'config.json')), \
             mock.patch.object(atualizacao, 'consultar', consultar):
            hoje = datetime.date(2026, 11, 20)
            assert atualizacao.verificar('0.9.7 (Beta)', hoje) == nova
            assert atualizacao.verificar('0.9.7 (Beta)', hoje) == nova and len(consultas) == 2   # toda vez que abre
            assert atualizacao.verificar('0.9.8 (Beta)', hoje) is None                           # já está na nova
            atualizacao.ignorar('v0.9.8-beta')
            assert atualizacao.verificar('0.9.7 (Beta)', hoje) is None                           # "Agora não"
            nova = atualizacao.Novidade('v0.9.9-beta', 'https://site-estranho.com/x', '', 'https://site-estranho.com/a.zip')
            assert atualizacao.verificar('0.9.7 (Beta)', datetime.date(2026, 11, 21)) == \
                atualizacao.Novidade('v0.9.9-beta', atualizacao.PAGINA)                        # só links e .zip do projeto
        # sem internet: não mostra nada e não quebra
        with mock.patch.object(idiomas, 'ARQUIVO_PREF', os.path.join(tmp, 'config2.json')), \
             mock.patch.object(atualizacao, 'consultar', mock.Mock(side_effect=OSError('sem rede'))):
            assert atualizacao.verificar('0.9.7 (Beta)', hoje) is None
            assert 'atualizacao_consultada_em' not in idiomas.ler_config()


@teste
def faixa_de_versao_nova_na_janela():
    import cotw_app, atualizacao
    from unittest import mock
    abertos, ignorados = [], []
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save, [mock.patch('webbrowser.open', lambda url, *a, **k: abertos.append(url)),
                                               mock.patch.object(atualizacao, 'ignorar', ignorados.append)])
        with pilha:
            link = 'https://github.com/Sheeerpha/ResetMissionsCOTW/releases/tag/v0.9.8-beta'
            sem = app.faixa_update.winfo_manager()
            app.mostrar_atualizacao(('v0.9.8-beta', link))
            com, texto = app.faixa_update.winfo_manager(), app.update_texto.cget('text')
            app.alternar_tema()                       # continua aparecendo depois de remontar a janela
            depois_tema = app.faixa_update.winfo_manager()
            app.link_baixar.invoke()                  # abre a janela com as notas
            (janela,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaAtualizacao)]
            assert not janela.sozinho                 # rodando pelo Python: o botão abre a página
            janela.atualizar()
            app.link_ignorar.invoke()
            fim = app.faixa_update.winfo_manager()
            app.alternar_tema()
            app.destroy()
    assert sem == '' and com == 'pack' and depois_tema == 'pack' and fim == '', (sem, com, depois_tema, fim)
    assert texto == idiomas.t('update_disponivel', versao='v0.9.8-beta'), texto
    assert abertos == [link] and ignorados == [], (abertos, ignorados)     # "Agora não" vale só nesta abertura

# ---------------------------------------------------------------------------
# 0.9.8: regra dos 3 dias, apelido, janelas novas, tutorial de desfazer
# ---------------------------------------------------------------------------

def _envelhecer(pasta_backup, dias):
    """Muda a data registrada de um backup completo (para testar a regra dos 3 dias)."""
    import datetime, json
    arq = os.path.join(pasta_backup, 'info.json')
    info = json.load(open(arq, encoding='utf-8'))
    info['criado_em'] = (datetime.datetime.now() - datetime.timedelta(days=dias)).isoformat(timespec='seconds')
    json.dump(info, open(arq, 'w', encoding='utf-8'))


@teste
def backup_completo_protegido_so_renova_ao_pedir():
    import datetime
    from dataclasses import replace
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antigo = core.fazer_backup_save_completo(save, raiz)
        _envelhecer(antigo.pasta, 10)
        velho = core.listar_backups_save(save, raiz)[0]
        inativo = replace(save, ultimo_jogo=velho.quando)
        assert core.estado_backup_save(inativo, raiz)[0] == 'current'
        ativo = replace(save, ultimo_jogo=velho.quando + datetime.timedelta(days=3))
        assert core.estado_backup_save(ativo, raiz)[0] == 'due'
        adicional = core.fazer_backup_save_completo(ativo, raiz)
        assert next(b for b in core.listar_backups_save(ativo, raiz) if b.protegido).pasta == velho.pasta
        renovado = core.fazer_backup_save_completo(ativo, raiz, renovar_protegido=True)
        assert next(b for b in core.listar_backups_save(ativo, raiz) if b.protegido).pasta == renovado.pasta
        assert os.path.isdir(adicional.pasta)
        epic = replace(save, plataforma='Epic')
        assert not core.listar_backups_save(epic, raiz)


@teste
def apelido_e_espaco_dos_backups():
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        assert core.tamanho_dos_backups(save, raiz) == 0
        b = core.fazer_backup_save_completo(save, raiz, apelido='  antes do DLC  ')
        (lst,) = core.listar_backups_save(save, raiz)
        assert lst.apelido == 'antes do DLC' and lst.titulo == 'Backup feito por você  —  "antes do DLC"', lst.titulo
        assert b.apelido == 'antes do DLC'
        assert core.tamanho_dos_backups(save, raiz) >= b.tamanho > 0


@teste
def janela_tem_5_passos_marcar_todos_e_aviso_de_backup_velho():
    import cotw_app, diagnostico
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        res = {'r': diagnostico.Resultado()}
        app, pilha = _app_de_teste(tmp, save, [mock.patch.object(diagnostico, 'verificar', lambda s, r: res['r'])])
        with pilha:
            assert len(app.passos) == 5
            assert app.passos[0][1].estado == 'feito'
            res['r'] = diagnostico.Resultado([diagnostico.Item('jogo', 'impede', 'x')])
            app.verificar_agora()
            assert app.passos[0][1].estado == 'aviso'
            res['r'] = diagnostico.Resultado()
            app.verificar_de_novo()
            assert app.passos[0][1].estado == 'feito'
            # marcar todos: só os que não estão resetados
            app.lista.selection_set('21')
            app.resetar()
            # passos em sequência: o 4 (mapas) e o 5 só liberam depois de confirmar o save
            assert not app.liberado(4) and app.cartoes[3].estado == 'travado'
            app.confirmar_save()
            assert app.liberado(4) and app.cartoes[1].estado == 'feito'
            app.marcar_todos()
            marcados = set(app.lista.selection())
            assert '21' not in marcados and len(marcados) == len(app.mapas) - 1
            assert app.bt_reset.cget('text') == 'Resetar todos os mapas'
            app.link_desmarcar.invoke()
            assert app.lista.selection() == ()
            # backup completo: feito agora, e depois "velho"
            assert app.fazer_backup_save()
            assert app.p2_resumo.cget('text').startswith('Backup feito hoje')
            assert str(app.bt_novo_backup.cget('style')) == 'TButton'
            for b in core.listar_backups_save(save, app.raiz):   # o do reset (obrigatório) e o feito agora
                _envelhecer(b.pasta, 4)
            from dataclasses import replace
            import datetime
            app.save_atual = replace(app.save_atual, ultimo_jogo=datetime.datetime.now())
            app.recarregar()
            assert app.p2_resumo.cget('text').startswith('Seu último backup tem 4 dias'), \
                app.p2_resumo.cget('text')
            assert str(app.bt_novo_backup.cget('style')) == 'Primario.TButton'
            assert not app.liberado(4) and app.cartoes[2].estado == 'aviso'       # backup velho: sugere outro
            app.link_continuar_velho.invoke()                                     # "Continuar com o de 4 dias"
            assert app.liberado(4) and app.cartoes[2].estado == 'feito'
            assert 'backups ocupam' in app.info.cget('text').lower()
            # coraçãozinho do rodapé
            assert app.coracao.cget('text') == '♥'
            assert cotw_app.juntar_nomes(cotw_app.AMIGOS) == 'Sr.ª V., F. M. e B. Z.'
            app.destroy()


@teste
def reset_com_confirmacao_visual_e_tela_de_pronto():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        vistos = {}
        with pilha:
            app.janelas_visuais = True
            janelas = lambda tipo: [w for w in app.winfo_children() if isinstance(w, tipo)]

            def cancelar():
                (j,) = janelas(cotw_app.JanelaConfirmarReset)
                vistos['titulo_cancelado'] = j.titulo
                j.cancelar()

            def confirmar():
                (j,) = janelas(cotw_app.JanelaConfirmarReset)
                vistos['titulo'], vistos['botao'] = j.titulo, j.bt_sim.cget('text')
                j.confirmar()
            antes = md5(save.arquivo)
            app.lista.selection_set(['10', '3'])
            app.after(300, cancelar)
            app.resetar()
            assert md5(save.arquivo) == antes, 'cancelar não pode alterar o save'
            app.after(300, confirmar)
            app.resetar()
            (pronto,) = janelas(cotw_app.JanelaPronto)
            vistos['pronto'] = pronto.titulo
            assert app.mapas[10].resetado and app.mapas[3].resetado
            app.destroy()
    assert vistos['titulo_cancelado'] == idiomas.t('conf_titulo_varios', n=2).upper(), vistos
    assert vistos['botao'] == '↺  Sim, resetar 2 mapas', vistos
    assert vistos['pronto'].startswith('2 MAPAS RESETADOS.'), vistos


@teste
def apelido_pedido_antes_do_backup_completo():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.janelas_visuais = True

            def responder(texto):
                (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaApelido)]
                if texto is None:
                    j.cancelar()
                else:
                    j.var.set(texto)
                    j.ok()
            app.after(300, lambda: responder(None))
            assert app.pedir_backup_save() is False
            assert core.listar_backups_save(save, app.raiz) == []
            app.after(300, lambda: responder('antes de resetar Yukon'))
            assert app.pedir_backup_save() is True
            (b,) = core.listar_backups_save(save, app.raiz)
            app.destroy()
    assert b.apelido == 'antes de resetar Yukon'


@teste
def tutorial_de_desfazer_e_backup_original_no_fim():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.lista.selection_set('21')
            app.resetar()
            app.lista.selection_set('10')
            app.resetar()
            jan = cotw_app.JanelaRestaurar(app, core.listar_backups(save, app.raiz))
            ultima = jan.lista.get_children()[-1]
            linha = jan.lista.item(ultima)
            jan.destroy()
            app.mostrar_como_desfazer()
            app.mostrar_como_desfazer()          # não abre duas
            (tut,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaComoDesfazer)]
            paginas = []
            for _ in range(tut.TOTAL):
                paginas.append((tut.contador.cget('text'), tut.titulo.cget('text'), tut.texto.cget('text'),
                                tut.bt_proximo.cget('text')))
                tut.proximo()
            assert not tut.winfo_exists()
            app.destroy()
    assert 'original' in linha['tags'] and linha['values'][2].startswith('Original · '), linha
    assert paginas[-1][0] == '6 de 6' and paginas[-1][3] == 'Entendi', paginas[-1]
    assert paginas[3][1] == idiomas.t('desfazer_titulo_4') and 'para sempre' in paginas[3][2], paginas[3]
    assert '"Restaurar missões"' in paginas[3][2], paginas[3][2]
    assert not any('{' in p[2] for p in paginas), 'sobrou campo sem preencher'

# ---------------------------------------------------------------------------
# 0.9.9: voltar missões da história, nível/XP/dinheiro, nomes do jogo, passos em sequência
# ---------------------------------------------------------------------------

def _raw(caminho):
    return core.Save.abrir(caminho).raw


@teste
@so_com_amostras
def voltar_missoes_muda_so_as_missoes_escolhidas():
    import struct
    import voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antes = core.Save.abrir(save.arquivo)
        plano = voltar.planejar(antes, 11)                   # Rancho del Arroyo
        assert plano is not None and plano.maximo >= 2, plano
        n = 2
        ids = set(plano.conjunto(n))
        assert plano.alvo(n).id in ids and plano.alvo(n).tipo == 'M'
        b = voltar.voltar_missoes(save, 11, n, raiz)
        depois = core.Save.abrir(save.arquivo)
        assert len(depois.raw) == len(antes.raw) and depois.chaves == antes.chaves
        # missões fora do conjunto e outros mapas: iguais byte a byte
        mudou = set()
        for k in antes.chaves:
            a, d = voltar.missoes_no_save(antes, k), voltar.missoes_no_save(depois, k)
            for mid, pos in a.items():
                ra = [bytes(antes.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(antes.raw, pos)]
                rd = [bytes(depois.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(depois.raw, d[mid])]
                if ra != rd:
                    mudou.add((k, mid))
        assert mudou and all(k == 11 and mid in ids for k, mid in mudou), mudou
        # as missões voltadas ficaram iguais ao modelo
        modelo = voltar.dados()['11']['modelos']
        for mid in ids:
            arv = voltar.arvore(depois.raw, voltar.missoes_no_save(depois, 11)[mid])
            estados = [list(struct.unpack_from('<iBB', depois.raw, q + 4)) for q, _i, _n in arv]
            assert estados == [modelo[str(mid)][5 * k + 1:5 * k + 4] for k in range(len(arv))], mid
            assert all(struct.unpack_from('<H', depois.raw, q + 40)[0] == 0 for q, _i, _n in arv)
        # backup com o motivo certo, e restaurar devolve o arquivo de antes
        (bk,) = core.listar_backups(save, raiz)
        assert bk.tipo == 'voltar' and bk.n == 2 and bk.titulo == 'Antes de voltar missões em Rancho del Arroyo (2)'
        assert md5(bk.arquivo) == md5(COMPLETO)
        core.restaurar_backup(save, bk, raiz)
        assert md5(save.arquivo) == md5(COMPLETO)
        assert b.pasta == bk.pasta


@teste
@so_com_amostras
def voltar_recusa_missao_que_mudou_numa_atualizacao():
    import copy
    import voltar
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        s = core.Save.abrir(save.arquivo)
        plano = voltar.planejar(s, 11)
        alvo = plano.alvo(1)
        dados = copy.deepcopy(voltar.dados())
        dados['11']['modelos'][str(alvo.id)] += [999999, 0, 0, 0, 0]   # o "jogo novo" tem uma etapa a mais
        with mock.patch.object(voltar, '_dados', dados):
            assert voltar.problemas(s, plano, 1) == [(alvo.id, 'mudou')]
            assert voltar.maximo_seguro(s, plano) == 0
            try:
                voltar.voltar_missoes(save, 11, 1, os.path.join(tmp, 'b'))
                assert False, 'deveria recusar'
            except core.ErroSave as e:
                assert 'atualização do jogo' in str(e), e
        assert md5(save.arquivo) == md5(COMPLETO) and core.listar_backups(save, os.path.join(tmp, 'b')) == []


@teste
def tabelas_de_missoes_so_tem_numeros():
    import voltar
    d = voltar.dados()
    assert set(d) == {str(k) for k in core.MAPAS if k != 15}, sorted(d)
    for k, m in d.items():
        for mid, tipo, vis, deps, h in m['missoes']:
            assert isinstance(mid, int) and tipo in 'MS' and vis in (0, 1) and isinstance(h, int)
            assert all(isinstance(x, int) for x in deps)
        for arv in m['modelos'].values():
            assert all(isinstance(x, int) for x in arv) and len(arv) % 5 == 0


@teste
def historia_segue_a_ordem_de_jogo_e_nao_a_da_lista():
    """Em Layton Lake as 3 primeiras missões ficam no fim da lista do jogo (bug relatado na Epic)."""
    import voltar
    for k, m in voltar.dados().items():
        missoes = {mid: voltar.Missao(mid, tipo, bool(vis), deps, h)
                   for mid, tipo, vis, deps, h in m['missoes']}
        ordem = voltar.ordem_de_jogo(missoes)
        assert len(ordem) == len(missoes), k
        vista = set()
        for x in ordem:
            assert all(d in vista for d in x.deps if d in missoes), (k, hex(x.id))
            vista.add(x.id)
        if k == '1':
            hist = [x.id for x in ordem if x.tipo == 'M' and x.visivel]
            assert hist[:4] == [0x111, 0x132, 0x138, 0xa7], [hex(i) for i in hist[:4]]


def _perfil_falso(caminho, nivel, xp, dinheiro):
    """thp_player_profile_adf mínimo (cabeçalho SAVE + zlib + ADF com PlayerProfileData_22)."""
    import struct
    import zlib
    nomes = [b'PlayerProfileData_22', b'Level', b'Xp', b'Cash', b'perfil']
    tam_inst = 160
    off_inst = 64
    inst = bytearray(tam_inst)
    struct.pack_into('<I', inst, 12, nivel)
    struct.pack_into('<I', inst, 16, xp)
    struct.pack_into('<I', inst, 156, dinheiro)
    tab_inst = struct.pack('<IIIIQ', 0xAAAA, 0x1234, off_inst, tam_inst, 4)
    u32 = 0x075e4e4f
    tipo = struct.pack('<4IQHHIII', 1, tam_inst, 4, 0x1234, 0, 0, 0, 0, 0, 3)
    for i, off in ((1, 12), (2, 16), (3, 156)):
        tipo += struct.pack('<QIIIIQ', i, u32, 4, off, 0, 0)
    texto_nomes = bytes(len(n) for n in nomes) + b''.join(n + b'\0' for n in nomes)
    o_inst = off_inst + tam_inst
    o_tipo = o_inst + len(tab_inst)
    o_nomes = o_tipo + len(tipo)
    total = o_nomes + len(texto_nomes)
    cab = struct.pack('<4s10I', b' FDA', 4, 1, o_inst, 1, o_tipo, 0, 0, len(nomes), o_nomes, total)
    adf = cab + bytes(off_inst - len(cab)) + inst + tab_inst + tipo + texto_nomes
    raw = b'\x01\x01\x00\x00\x00' + adf
    arq = (b'SAVE' + struct.pack('<I', 0x00335D13) + struct.pack('<Q', len(raw)) + b'COMP' + b'\x01\x01\x00\x00'
           + struct.pack('<Q', len(raw)) + zlib.compress(raw, 1))
    open(caminho, 'wb').write(arq)


@teste
def perfil_le_nivel_xp_e_dinheiro_pelos_nomes():
    import perfil
    with tempfile.TemporaryDirectory() as tmp:
        assert perfil.ler(tmp) is None                       # sem o arquivo: não mostra
        _perfil_falso(os.path.join(tmp, perfil.ARQUIVO), 60, 293384, 2343449)
        assert perfil.ler(tmp) == {'nivel': 60, 'xp': 293384, 'dinheiro': 2343449}
        open(os.path.join(tmp, perfil.ARQUIVO), 'wb').write(b'lixo')
        assert perfil.ler(tmp) is None                       # arquivo estranho: não quebra


def _jogo_falso(pasta, textos):
    """Pasta de jogo mínima com o arquivo de traduções (10 idiomas; textos = {hash: (en, es, pt)})."""
    import struct
    arquivos = os.path.join(pasta, 'archives_win64')
    os.makedirs(arquivos)
    texto = bytearray()
    pares = []
    for i in range(10):
        lista = []
        for h, (en, es, pt) in sorted(textos.items()):
            s = {0: en, 3: es, 7: pt}.get(i, en)
            lista.append((h, len(texto)))
            texto += s.encode('utf-8') + b'\0'
        pares.append(lista)
    base = 64
    corpo = bytearray(32)                                     # Languages (16) + Text (16)
    off_langs = len(corpo)
    corpo += bytes(32 * 10)
    off_pares = []
    for lista in pares:
        off_pares.append(len(corpo))
        for h, o in lista:
            corpo += struct.pack('<Ii', h, o)
    off_texto = len(corpo)
    corpo += texto
    struct.pack_into('<IxxxxQ', corpo, 0, off_langs, 10)
    struct.pack_into('<IxxxxQ', corpo, 16, off_texto, len(texto))
    for i, o in enumerate(off_pares):
        struct.pack_into('<IxxxxQ', corpo, off_langs + 32 * i, o, len(pares[i]))
    o_inst = base + len(corpo)
    cab = struct.pack('<4s10I', b' FDA', 4, 1, o_inst, 0, 0, 0, 0, 0, 0, 0)
    adf = cab + bytes(base - len(cab)) + corpo + struct.pack('<IIIIQ', 0, 0, base, len(corpo), 0)
    arc = bytes(4096) + adf
    open(os.path.join(arquivos, 'game0.arc'), 'wb').write(arc)
    tab = b'TAB\0' + struct.pack('<HHI', 2, 1, 0x1000) + struct.pack('<III', 0x1111, 0, 10) + \
        struct.pack('<III', 0xb8d20a3c, 4096, len(adf))
    open(os.path.join(arquivos, 'game0.tab'), 'wb').write(tab)


@teste
def nomes_das_missoes_vem_do_jogo_instalado():
    import jogo
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        pasta = os.path.join(tmp, 'theHunterCotW')
        _jogo_falso(pasta, {0x895b4dae: ('HAERE MAI!', '¡HAERE MAI!', 'HAERE MAI!'),
                            0x12345678: ('TARGET PRACTICE', 'TIRO AL BLANCO', 'TIRO AO ALVO')})
        assert jogo.pasta_valida(pasta) == pasta and jogo.pasta_valida(os.path.join(pasta, 'archives_win64')) == pasta
        assert jogo.pasta_valida(tmp) is None
        with mock.patch.object(idiomas, 'ARQUIVO_PREF', os.path.join(tmp, 'cfg', 'config.json')):
            nomes = jogo.carregar_nomes([0x12345678, 0x895b4dae], pasta)
            assert nomes['pt'][0x12345678] == 'TIRO AO ALVO' and nomes['en'][0x12345678] == 'TARGET PRACTICE'
            assert nomes['es'][0x895b4dae] == '¡HAERE MAI!'
            assert os.path.isfile(os.path.join(tmp, 'cfg', jogo.CACHE))
            # segunda vez: vem do cache (mesmo resultado, sem reler o arquivo grande)
            with mock.patch.object(jogo, '_ler_traducoes', mock.Mock(side_effect=AssertionError('releu'))):
                assert jogo.carregar_nomes([0x12345678, 0x895b4dae], pasta)['pt'][0x12345678] == 'TIRO AO ALVO'
            # sem jogo: sem nomes, sem erro
            with mock.patch.object(jogo, 'encontrar_jogo', lambda: None):
                assert jogo.carregar_nomes([0x12345678]) is None


@teste
@so_com_amostras
def janela_voltar_missoes_com_nome_e_quantidade():
    import cotw_app
    import voltar
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        perguntas = []
        app, pilha = _app_de_teste(tmp, save)
        with pilha, mock.patch.object(cotw_app.messagebox, 'askyesno',
                                      lambda t, m, **k: perguntas.append(m) or True):
            app.avisos_aceitos = True
            assert app.fazer_backup_save(perguntar_ok=False, ja_verificado=True)
            app.confirmar_save()
            assert app.liberado(4)
            app.trocar_modo('voltar')
            app.ao_focar(11)
            app.update()
            plano = voltar.planejar(core.Save.abrir(save.arquivo), 11)
            # começa parada em "você está aqui": nada escolhido, botão desligado
            assert app.bt_voltar.winfo_manager() == 'pack' and app.bt_voltar.instate(['disabled'])
            app.mudar_n(2)
            assert app.bt_voltar.instate(['!disabled'])
            assert app.bt_voltar.cget('text').startswith('Recomeçar em '), app.bt_voltar.cget('text')
            assert app.valor_n.cget('text') == '2'
            assert app.destino_pos.cget('text').startswith(f'missão {plano.posicao(plano.alvo(2))} de '), \
                app.destino_pos.cget('text')
            app.mudar_n(999)                                  # não passa do máximo
            assert int(app.valor_n.cget('text')) == voltar.maximo_seguro(app.dados_save, plano)
            app.mudar_n(2)
            app.voltar_missoes()
            (bk,) = core.listar_backups(save, app.raiz)
            assert bk.tipo == 'voltar' and bk.n == 2
            assert any('2 missão(ões) da história em Rancho del Arroyo' in p for p in perguntas), perguntas
            app.destroy()


@teste
def tutorial_resetar_tudo_ou_voltar_missoes():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.mostrar_modos()
            app.mostrar_modos()                              # não abre duas
            janelas = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaModos)]
            assert len(janelas) == 1
            tut = janelas[0]
            paginas = []
            for _ in range(cotw_app.JanelaModos.TOTAL):
                paginas.append((tut.contador.cget('text'), tut.titulo.cget('text'), tut.texto.cget('text'),
                                tut.bt_proximo.cget('text')))
                tut.proximo()
            assert not tut.winfo_exists()
            app.destroy()
    assert paginas[0][0] == '1 de 4' and paginas[-1][3] == 'Entendi', paginas
    assert '"Resetar tudo"' in paginas[0][2] and '"Restaurar missões"' in paginas[-1][2], paginas
    assert not any('{' in p[2] for p in paginas), 'sobrou campo sem preencher'


@teste
def sem_emoji_sobrando_nem_icone_duplicado():
    import re, icones, mensagens
    emoji = re.compile('[⏩-⏿☀-♤♧-⛿🀀-🫿]')
    textos = [x for d in idiomas.TEXTOS.values() for x in d.values()]
    textos += [x for v in mensagens.MSG.values() for x in v[1:]] + [x for v in mensagens.SEM_ZOEIRA.values() for x in v]
    for texto in textos:
        _, limpo = icones.separar(str(texto))
        assert not emoji.search(limpo), texto
        assert icones.separar(limpo)[0] is None, texto
    # o código não pode pôr um símbolo antes de um texto que já tem o dele
    fonte = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cotw_app.py'), encoding='utf-8').read()
    for simbolo, chave in re.findall(r"'(\S+)\s*' \+ t\('(\w+)'\)", fonte):
        if icones.separar(simbolo)[0]:
            assert icones.separar(idiomas.TEXTOS['pt'][chave])[0] is None, (simbolo, chave)


@teste
def recados_do_save_nao_se_repetem():
    import datetime, zoeira
    idiomas.salvar_config(recados_ditos={}, zoeira=True, achados_raros=[])
    z = zoeira.Zoeira()
    z.acaso = lambda chance: True
    assert z.save_confirmado(60, None, dono='a').codigo == 'E02'
    z2 = zoeira.Zoeira()
    z2.acaso = lambda chance: True
    assert z2.save_confirmado(60, None, dono='a') is None          # mesmo save, outra abertura
    assert z2.save_confirmado(60, None, dono='b').codigo == 'E02'  # outro save
    velho = (datetime.date.today() - datetime.timedelta(days=16)).isoformat()
    idiomas.salvar_config(recados_ditos={'E02|a': velho, 'E08|': velho})
    assert z2.save_confirmado(60, None, dono='a').codigo == 'E02'
    assert z2.duas_plataformas() is None                           # este sai uma vez só
    z2.achados_hoje = ['R01', 'R02', 'R03']
    assert z2.achar('R10').codigo == 'Q07' and z2.achar('R11') is None
    idiomas.salvar_config(recados_ditos={})


@teste
def letra_115_nao_trava_e_a_janela_volta_ao_tamanho():
    import cotw_app, temas
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            vezes = [0]
            app.bt_restaurar.master.bind('<Configure>', lambda e: vezes.__setitem__(0, vezes[0] + 1), add='+')
            app.geometry('1100x720')
            app.update()
            antes = (app.winfo_width(), app.winfo_height())
            try:
                app.mudar_acessibilidade(texto=115)
                app.update()
                linha = app.bt_restaurar.master.master
                contagem = [0]
                linha.bind('<Configure>', lambda e: contagem.__setitem__(0, contagem[0] + 1), add='+')
                for larg in range(1150, 1190):          # larguras pares e ímpares
                    app.geometry(f'{larg}x800')
                    app.update()
                assert contagem[0] < 400, contagem
                app.mudar_acessibilidade(texto=100)
                app.update()
                assert abs(app.winfo_width() - antes[0]) < 60 and abs(app.winfo_height() - antes[1]) < 60,                     (antes, app.winfo_width(), app.winfo_height())
            finally:
                temas.definir_acessibilidade(texto=100)
            app.destroy()


@teste
def clicar_na_verificacao_nao_pula_para_o_save():
    import idiomas
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            verificacao, seu_save = app.cartoes[0], app.cartoes[1]
            verificacao.definir('feito')
            seu_save.definir('atual')
            vistos = []
            for _ in range(4):
                app.clicar_etapa(verificacao)
                vistos.append(app._etapa_mostrada())
            assert vistos == [verificacao, None, verificacao, None], vistos
            seu_save.definir('feito')
            app.cartoes[2].definir('atual')
            assert app._etapa_mostrada() is app.cartoes[2]     # um passo mudou: mostra o próximo
            for textos in idiomas.TEXTOS.values():             # o nome é o mesmo em todo idioma
                assert textos['cabecalho'] == 'Mission Rewind'
                assert textos['titulo_janela'].startswith('Mission Rewind')


@teste
def botao_verificar_atualizacao_conta_o_resultado():
    import time
    import atualizacao, cotw_app
    original = atualizacao.consultar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            def clicar(consulta):
                atualizacao.consultar = consulta
                app.verificar_atualizacao()
                fim = time.time() + 5
                while app._verificando_atu and time.time() < fim:
                    app.update()
                    time.sleep(0.02)

            def sem_internet():
                raise OSError('sem internet')
            try:
                clicar(sem_internet)
                assert app.sit_atualizacao.cget('text') == idiomas.t('atu_sem_resposta')
                clicar(lambda: atualizacao.Novidade('v0.1.0', ''))
                assert app.sit_atualizacao.cget('text') == idiomas.t('atu_em_dia', versao=cotw_app.VERSAO)
                clicar(lambda: atualizacao.Novidade('v99.0.0', '', 'novo'))
                assert [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaAtualizacao)]
            finally:
                atualizacao.consultar = original
            app.destroy()


@teste
def hall_abre_no_cartao_do_achado_com_o_texto_inteiro():
    import time
    import cotw_app
    idiomas.salvar_config(zoeira=True, achados_raros=['R19', 'R17'])
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.abrir_hall('R19')
            hall = next(w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaHall))
            fim = time.time() + 1
            while time.time() < fim:
                app.update()
                time.sleep(0.02)
            assert list(hall.textos_abertos) == ['R19']
            dentro = hall.textos_abertos['R19'].winfo_children()
            assert len(dentro) == 1 and dentro[0].cget('text') == hall.textos_abertos['R19'].texto   # sem rolagem própria
            y = hall.cartoes['Sheeerpha'].winfo_rooty() - hall.rolagem.canvas.winfo_rooty()
            assert 0 <= y < hall.rolagem.canvas.winfo_height() * 0.6, y
            hall.abrir_achado('R19')
            assert not hall.textos_abertos
            app.destroy()
    idiomas.salvar_config(achados_raros=[])


@teste
def tutoriais_abrem_sozinhos_so_na_primeira_vez():
    import cotw_app
    cotw_app.App.tutoriais_automaticos = True
    # o "Como usar" não abre aqui (senão o de modos espera ele fechar, o que também é testado abaixo)
    idiomas.salvar_config(visto_modos_1_1=False, visto_desfazer_1_1=False, visto_intro_1_1=True)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            save = core.descrever_pasta(save_falso(tmp))
            app, pilha = _app_de_teste(tmp, save)
            with pilha:
                janelas = lambda tipo: [w for w in app.winfo_children() if isinstance(w, tipo)]
                app.avisos_aceitos = True
                assert app.fazer_backup_save(perguntar_ok=False, ja_verificado=True)
                assert janelas(cotw_app.JanelaModos) == []          # passo 4 ainda travado
                app.confirmar_save()                                # libera o passo 4
                app.after(900)
                app.update()
                assert janelas(cotw_app.JanelaModos) == []          # só abre pelo "Qual escolher?"
                # depois da primeira mudança: "Como desfazer" abre sozinho, e depois não abre mais
                app._desfazer_depois_da_mudanca()
                (desf,) = janelas(cotw_app.JanelaComoDesfazer)
                desf.fechar()
                app._desfazer_depois_da_mudanca()
                assert janelas(cotw_app.JanelaComoDesfazer) == []
                # os links continuam abrindo os tutoriais
                app.link_qual.invoke()
                app.link_como_desfazer.invoke()
                assert len(janelas(cotw_app.JanelaModos)) == 1 and len(janelas(cotw_app.JanelaComoDesfazer)) == 1
                app.destroy()
    finally:
        cotw_app.App.tutoriais_automaticos = False
        idiomas.salvar_config(visto_modos_1_1=True, visto_desfazer_1_1=True, visto_intro_1_1=True)


@teste
def caixas_de_mensagem_no_visual_do_app():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            # fora do mock: a caixa de verdade (Caixa), respondendo pelos botões
            caixas = cotw_app._CaixasDoApp()
            vistos = []

            def responder(sim):
                (cx,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.Caixa)]
                vistos.append(cx.textos)
                (cx.sim if sim else cx.nao)()
            app.after(200, lambda: responder(True))
            assert caixas.askyesno('t', 'Primeira linha\n\nSegunda parte', parent=app) is True
            app.after(200, lambda: responder(False))
            assert caixas.askyesno('t', 'Outra pergunta', parent=app) is False
            app.after(200, lambda: responder(True))
            assert caixas.showinfo('t', 'Só um aviso', parent=app) is None
            assert vistos[0] == ['Primeira linha', 'Segunda parte'], vistos
            assert not isinstance(cotw_app.messagebox, type(__import__('tkinter').messagebox))
            app.destroy()


@teste
def estilos_tem_contraste_bom_e_trocam_a_janela():
    import cotw_app, temas

    def lum(h):
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

    def contraste(a, b):
        la, lb = sorted((lum(a), lum(b)), reverse=True)
        return (la + 0.05) / (lb + 0.05)
    try:
        assert temas.ESTILOS == ('prancheta', 'minimalista')   # 1.0: Padrão e Minimalista
        for estilo, tema in [(e, t_) for e in temas.ESTILOS for t_ in temas.TEMAS]:
            temas.definir_estilo(estilo, salvar=False)
            c = temas.CORES[tema]
            for fg in ('texto', 'fraco', 'destaque', 'aviso', 'erro'):   # (laranja e quente: fundo de botão)
                for bg in ('fundo', 'sup'):
                    assert contraste(c[fg], c[bg]) >= 4.5, (estilo, tema, fg, bg, contraste(c[fg], c[bg]))
            assert contraste(c['destaque_texto'], c['destaque']) >= 4.5, (estilo, tema)
        temas.definir_estilo('prancheta', salvar=False)
        with tempfile.TemporaryDirectory() as tmp:
            idiomas.salvar_config(estilo='diario')          # escolhido numa versão de teste
            temas.iniciar()
            assert temas.estilo() == 'prancheta'
            save = core.descrever_pasta(save_falso(tmp))
            app, pilha = _app_de_teste(tmp, save)
            with pilha:
                assert idiomas.t('estilo_prancheta') in ('Padrão', 'Default', 'Predeterminado')
                assert app.seletor_estilo.winfo_manager()       # dois estilos: dá para escolher
                assert app.cget('bg') == temas.CORES[temas.atual()]['fundo']
                app.mudar_estilo('minimalista')
                assert temas.estilo() == 'minimalista' and temas.FONTE in ('Lato', temas.FONTE_PADRAO)
                assert app.cget('bg') == temas.CORES[temas.atual()]['fundo']
                app.destroy()
    finally:
        temas.definir_estilo('prancheta')


@teste
def emergencia_guarda_o_save_inteiro_e_restaura():
    import emergencia
    with tempfile.TemporaryDirectory() as tmp:
        raiz = os.path.join(tmp, 'b')
        save = core.descrever_pasta(save_falso(tmp))
        with open(os.path.join(save.pasta, 'outro_arquivo'), 'wb') as f:
            f.write(b'antes')
        assert emergencia.motivo_para_fazer(save, raiz, '1.1.0') == 'primeira'
        b1 = emergencia.criar(save, raiz, '1.1.0', 'primeira')
        assert emergencia.PASTA in b1.pasta and len(emergencia.listar(save, raiz)) == 1
        assert emergencia.motivo_para_fazer(save, raiz, '1.1.0') is None      # já tem desta versão
        assert emergencia.motivo_para_fazer(save, raiz, '1.2.0') == 'atualizacao'
        assert core.listar_backups_save(save, raiz) == []                      # fica fora da lista comum
        with open(os.path.join(save.pasta, 'outro_arquivo'), 'wb') as f:
            f.write(b'depois')
        from unittest import mock
        with mock.patch.object(core, "jogo_aberto", lambda: False):
            emergencia.restaurar(b1, raiz)
        with open(os.path.join(save.pasta, 'outro_arquivo'), 'rb') as f:
            assert f.read() == b'antes'
        assert len(core.listar_backups_save(save, raiz)) == 1                  # guardou o save de agora antes




@teste
def recado_do_sherpa_vale_14_dias_e_chega_uma_vez():
    import datetime, recado
    idiomas.apagar_config('recado_entregue', 'recado_ultimo')
    dados = {'id': 'a', 'data': '2026-12-01', 'pt': 'Oi', 'en': 'Hi', 'es': 'Hola'}
    it = recado.de_dados(dados)
    dia = lambda d: datetime.date(2026, 12, d)
    assert recado.para_entregar(it, dia(1)) is it and recado.para_entregar(it, dia(15)) is it
    assert recado.para_entregar(it, dia(16)) is None and recado.para_entregar(it, datetime.date(2026, 11, 30)) is None
    recado.anotar_entregue(it)
    assert recado.para_entregar(it, dia(2)) is None and recado.ultimo().texto() == 'Oi'
    assert recado.de_dados({'id': 'b'}) is None and recado.de_dados('lixo') is None     # arquivo errado: nada
    idiomas.apagar_config('recado_entregue', 'recado_ultimo')


@teste
def limpar_cache_pede_a_palavra_para_apagar_backups():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            j = cotw_app.JanelaLimparCache(app)
            assert j.escolhas() == {'jogo', 'saves', 'versao'} and j.bt_limpar.instate(['!disabled'])
            j.backups.set(True)
            j._atualizar()
            assert j.bt_limpar.instate(['disabled'])
            with mock.patch.object(cotw_app, 'apagar_backups_e_historico') as apaga:
                j.limpar()
                apaga.assert_not_called()                                    # sem a palavra, nada acontece
            j.palavra.set(idiomas.t('cache_palavra').lower())
            assert j.bt_limpar.instate(['!disabled'])
            j.destroy()
            app.destroy()


@teste
def tutorial_guiado_ilumina_o_lugar_certo_e_confirma_ao_pular():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.deiconify()
            app.geometry('1180x900+0+0')
            app.update()
            j = cotw_app.JanelaIntro(app)
            lugares = []
            for _ in range(j.TOTAL - 1):
                app.update()
                lugares.append(j.alvo(j.pagina))
                assert j.escuro.alvo is lugares[-1]
                assert (j.escuro.caixa_do_alvo() is None) == (j.pagina == 1)      # boas-vindas: nada em destaque
                j.proximo()
            assert len(set(map(str, lugares))) >= 5
            j.voltar()
            with mock.patch.object(cotw_app.JanelaPular, '__init__', lambda s, dono: None), \
                 mock.patch.object(j, 'wait_window', lambda w: setattr(w, 'pulou', False)):
                j.pular()
                assert j.winfo_exists()                                      # escolheu continuar
            j.fechar()
            assert j.escuro.janela is None
            app.destroy()


@teste
def guia_do_defender_tem_6_passos_com_horario_do_bloqueio():
    import cotw_app, datetime as dt
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.bloqueado_em = dt.datetime(2026, 11, 27, 20, 13)
            g = cotw_app.JanelaDefender(app)
            assert len(g.itens) == 6
            g.ir(5)
            texto5 = g.instrucao.cget('text')
            assert '27/11/2026, às 20:13' in texto5, texto5
            assert os.path.basename(cotw_app.caminho_do_programa()) in texto5
            g.ir(6)
            assert 'barra de endereço' in g.instrucao.cget('text')
            assert g.caminho.get() == os.path.dirname(cotw_app.caminho_do_programa())
            g.destroy()
            app.destroy()


@teste
@so_com_amostras
def linha_do_tempo_aceita_teclado_e_rodinha():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.avisos_aceitos = True
            app.confirmar_save()
            assert app.fazer_backup_save(perguntar_ok=False, ja_verificado=True)
            app.trocar_modo('voltar')
            candidatos = [m.chave for m in app.mapas.values() if not m.resetado]
            achou = False
            for k in candidatos:
                app.ao_focar(k)
                app.update()
                pv = getattr(app, '_pv', None)
                if pv and pv[0] == k and pv[2] - pv[3] >= 2:
                    achou = True
                    break
            assert achou, 'nenhum mapa com 2+ opções'
            app.deiconify()                 # o teclado só chega com a janela visível e com foco
            app.update()
            app.tl.focus_force()
            app.mudar_n(pv[3] + 1)
            app.update()
            antes = app.n_voltar
            app.tl.event_generate('<Left>')
            app.update()
            assert app.n_voltar == antes + 1, (antes, app.n_voltar)
            app.tl.event_generate('<Right>')
            app.update()
            assert app.n_voltar == antes
            app.tl.event_generate('<MouseWheel>', delta=-120)
            app.update()
            assert app.n_voltar == antes + 1
            app.destroy()


# ---------------- etapa 7: mensagens, balão, Hall da fama e despedida

@teste
def mensagens_tem_os_3_idiomas_e_as_mesmas_variaveis():
    import re
    import mensagens as M
    for codigo, (tipo, *textos) in M.MSG.items():
        assert tipo in 'PIDA' and len(textos) == 3 and all(textos), codigo
        campos = [sorted(set(re.findall(r'\{(\w+)\}', x))) for x in textos]
        assert campos[0] == campos[1] == campos[2], (codigo, campos)
    for codigo, textos in M.SEM_ZOEIRA.items():
        assert codigo in M.MSG and len(textos) == 3, codigo


@teste
def baralho_nao_repete_ate_acabar_e_vale_entre_aberturas():
    import random
    import zoeira
    idiomas.salvar_config(baralhos={})
    z = zoeira.Zoeira(random.Random(7))
    cartas = ['N01', 'N02', 'N03', 'N04', 'N05']
    primeiras = [z.tirar('teste', cartas) for _ in range(3)]
    # outra abertura do programa continua o mesmo baralho
    z2 = zoeira.Zoeira(random.Random(8))
    resto = [z2.tirar('teste', cartas) for _ in range(2)]
    assert sorted(primeiras + resto) == cartas, (primeiras, resto)
    assert z2.tirar('teste', cartas) in cartas      # acabou: embaralha de novo


@teste
def zoeira_desligada_deixa_so_o_que_explica():
    import random
    import zoeira
    import mensagens as M
    try:
        zoeira.definir(False)
        z = zoeira.Zoeira(random.Random(1))
        assert z.texto('F11') is None or z.texto('F11') == ''          # piada some
        assert z.texto('C01') == M.SEM_ZOEIRA['C01'][0]                 # versão séria
        assert z.canal() is None and z.trocou_modo('voltar') is None
        f = z.ao_abrir()
        assert f is None or M.tipo(f.codigo) == 'D', f
        assert not zoeira.deve_mostrar_janela_ao_fechar()
        zoeira.definir(True)
        assert z.texto('F11') == M.MSG['F11'][1]
    finally:
        zoeira.definir(True)


@teste
def despedida_completa_3_vezes_e_depois_1_a_cada_5():
    import zoeira
    idiomas.salvar_config(fechamentos=0, zoeira=True)
    vezes = [zoeira.deve_mostrar_janela_ao_fechar() for _ in range(13)]
    assert vezes == [True] * 3 + [False] * 4 + [True] + [False] * 4 + [True], vezes


@teste
def recado_fica_na_janela_e_nao_cobre_controles():
    import zoeira
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.baloes_ligados = True
            app.geometry('1180x900+0+0')
            app.deiconify()
            for job in app._agendados:
                app.after_cancel(job)
            app.update()
            app.falar(zoeira.Fala('X01', 'Mensagem sem sobrepor o controle.', 'comum'), perto=app.bt_config)
            app.update()
            assert app.balao.janela.winfo_toplevel() is app
            assert app.balao.janela.winfo_rootx() == app.cabecalho_balao.winfo_rootx()
            fim = app.balao.janela.winfo_rootx() + app.balao.janela.winfo_width()
            assert fim <= app.controles_topo.winfo_rootx() - int(app.winfo_fpixels('1c')) + 1      # 1 cm antes
            limite = app.balao.janela.winfo_rooty() + app.balao.janela.winfo_height()
            assert limite <= app.faixa_passos.winfo_rooty() and limite <= app.banner.winfo_rooty()
            app.balao.fechar()
            assert app.balao.janela is None
            app.destroy()


@teste
def balao_aparece_some_sozinho_e_fecha_no_x():
    import zoeira, cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.baloes_ligados = True
            app.falar(zoeira.Fala('X01', 'Oi, eu sou um balão.', 'raro'))
            app.update()
            assert app.balao.aberto() and app.balao.fala.texto == 'Oi, eu sou um balão.'
            app.falar(zoeira.Fala('X02', 'Outro.', 'dica'), livre=True)
            app.update()
            assert app.balao.fala.codigo == 'X01'
            app.balao.fechar()
            fim = time.monotonic() + 2
            while time.monotonic() < fim:
                app.update()
                if app.balao.aberto():
                    if app.balao.fala.codigo == 'X02':
                        break
                    app.balao.fechar()  # avisos de abertura não fazem parte desta verificação
                time.sleep(0.02)
            assert app.balao.aberto() and app.balao.fala.codigo == 'X02'
            fim = time.monotonic() + 2
            while not hasattr(app.balao, '_ultimo_tique') and time.monotonic() < fim:    # acabou de esmaecer
                app.update()
                time.sleep(0.02)
            app.balao.fila.clear()
            app.balao.restante = 0
            app.balao._contar(app.balao._vez)
            fim = time.monotonic() + 2
            while app.balao.aberto() and time.monotonic() < fim:
                app.update()
                time.sleep(0.02)
            assert not app.balao.aberto()
            app.falar(zoeira.Fala('X03', 'Mais um.', 'comum'))
            app.balao.fechar()
            assert not app.balao.aberto()
            app.falar(None)                                  # nada a dizer: nada aparece
            assert not app.balao.aberto()
            app.destroy()


@teste
def hall_da_fama_abre_no_coracao_e_mostra_a_fala_de_cada_um():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.abrir_hall()
            (hall,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaHall)]
            nomes = {p[0] for p in cotw_app.HALL} | {cotw_app.HALL_REFERENCIA[0], cotw_app.HALL_CRIADOR[0]}
            assert set(hall.falas) == nomes and 'CrisKSE' in nomes
            app.update()
            assert all(f.winfo_manager() for f in hall.falas.values())       # as falas já vêm abertas
            assert 'aluno' in hall.falas['CrisKSE'].cget('text')
            app.abrir_hall()      # não abre duas
            assert len([w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaHall)]) == 1
            hall.destroy()
            app.destroy()


@teste
def despedida_lembra_por_onde_abrir_quando_mexeu_e_continuar_volta():
    import cotw_app
    idiomas.salvar_config(fechamentos=0, zoeira=True)
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.janela_ao_fechar = True
            app.mexeu_nesta_abertura = True
            app.ao_fechar()
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaFechar)]
            assert j.titulo and any('STEAM' in x for x in j.textos), j.textos
            j.continuar()
            assert app.winfo_exists()                       # "Continuar no app": o programa fica aberto
            app.ao_fechar()
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaFechar)]
            j.fechar_programa()
            try:
                vivo = app.winfo_exists()
            except Exception:
                vivo = False
            assert not vivo


@teste
def brasoes_dos_mapas_nao_ficam_esticados_nem_amassados():
    import faixa_mapa as fm
    formatos = set()
    for k in fm.CORES:
        b = fm._brasao(k)
        assert b is not None, f'falta o brasão do mapa {k}'
        proporcao = b.width / b.height
        formatos.add(round(proporcao, 1))
        for altura in (120, 150, 225):
            w, h = fm._tamanho_brasao(b, altura)
            assert abs(w / h - proporcao) < 0.03, (k, altura, w, h, proporcao)
            assert h <= altura * 0.73 and w <= altura * 1.26, (k, altura, w, h)
    assert len(formatos) > 3, formatos        # não viraram todos quadrados


@teste
def faixa_com_varios_mapas_divide_sem_cortar_brasao_nem_deixar_canto_vazio():
    import faixa_mapa as fm
    todos = sorted(fm.CORES)
    for largura, altura in ((900, 150), (560, 150), (1400, 190)):
        for n in (2, 3, 5, 8, 10, 19):
            ks = todos[:n]
            cels = fm.celulas(ks, largura, altura)
            assert len(cels) == n                       # todos os mapas aparecem
            caixas = []
            for cel in cels:
                k, x, y, w, h = cel[:5]
                assert x >= largura * 0.40 - 1           # a esquerda fica para o texto
                bx, by, bw, bh = fm.caixa_do_brasao(cel, n, altura)
                b = fm._brasao(k)
                assert abs(bw / bh - b.width / b.height) < 0.08, (k, bw, bh)       # sem esticar
                assert x - 1 <= bx and bx + bw <= x + w + 1 and y - 1 <= by and by + bh <= y + h + 1, \
                    (n, k, cel, (bx, by, bw, bh))                                  # dentro da própria parte
                caixas.append((bx, by, bx + bw, by + bh))
            for i, a in enumerate(caixas):
                for b in caixas[i + 1:]:
                    assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (n, a, b)   # sem sobrepor
            if (largura, n) in ((560, 19), (900, 10)):
                img = fm.montar(ks, largura, altura, escurecer=False)
                for x in (0, 3, largura // 5):              # embaixo do texto: sempre foto, nunca preto
                    for y in (0, altura // 2, altura - 1):
                        assert sum(img.getpixel((x, y))) > 30, (n, largura, x, y, img.getpixel((x, y)))
    b = fm.Brilho(300, 80)
    base = fm.montar([10], 300, 80)
    assert b.aplicar(base, 0.0).size == base.size and b.aplicar(base, 1.0).tobytes() == base.tobytes()


# ---------------------------------------------------------------------------
# Etapa 8 da 1.0: atualização automática, sugestão/erro e coleção de achados raros

@teste
def atualizacao_baixa_confere_e_abre_o_instalador():
    import atualizacao, hashlib, io
    from pathlib import Path
    from unittest import mock

    tag = 'v1.1.0'
    nome = atualizacao.nome_instalador(tag)
    conteudo = b'MZ instalador de teste'
    url = f'{atualizacao.DOWNLOADS}{tag}/{nome}'
    asset = {'name': nome, 'browser_download_url': url, 'size': len(conteudo),
             'digest': 'sha256:' + hashlib.sha256(conteudo).hexdigest()}
    dados = {'tag_name': tag, 'assets': [{'name': 'qualquer.zip'}, asset]}
    nova = atualizacao.de_dados(dados)
    assert nova.instalador == url and atualizacao.instalador_verificavel(nova)
    assert not atualizacao.instalador_verificavel(atualizacao.de_dados({**dados, 'assets': [asset, asset]}))
    with mock.patch.object(atualizacao, 'copia_instalada', return_value=False):
        assert not atualizacao.pode_atualizar_sozinho(nova)
    with mock.patch.object(atualizacao, 'copia_instalada', return_value=True):
        assert atualizacao.pode_atualizar_sozinho(nova)
        assert not atualizacao.pode_atualizar_sozinho(nova._replace(sha256=''))
    with tempfile.TemporaryDirectory() as tmp:
        import winreg
        instalada = Path(tmp) / 'MissionRewind.exe'
        instalada.touch()
        outra_pasta = Path(tmp) / 'portatil'
        outra_pasta.mkdir()
        portatil = outra_pasta / instalada.name
        portatil.touch()
        with mock.patch.object(atualizacao.sys, 'frozen', True, create=True), \
                mock.patch.object(winreg, 'OpenKey'), \
                mock.patch.object(winreg, 'QueryValueEx', return_value=(tmp, winreg.REG_SZ)), \
                mock.patch.object(atualizacao, 'programa_atual', return_value=str(instalada)) as programa:
            assert atualizacao.copia_instalada()
            programa.return_value = str(portatil)
            assert not atualizacao.copia_instalada()
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp) / 'instaladores'
        progresso = []
        with mock.patch.object(atualizacao, 'pasta_dos_instaladores', return_value=cache), \
                mock.patch('urllib.request.urlopen', side_effect=lambda *a, **k: io.BytesIO(conteudo)):
            instalador = atualizacao.preparar(nova, lambda a, b: progresso.append((a, b)))
            assert instalador.name == nome and instalador.read_bytes() == conteudo
            assert progresso[-1] == (len(conteudo), len(conteudo))
            for invalida in (nova._replace(sha256=''), nova._replace(sha256='0' * 64),
                             nova._replace(tamanho=5), nova._replace(instalador='https://example.org/x.exe')):
                try:
                    atualizacao.preparar(invalida)
                except atualizacao.ErroAtualizacao:
                    pass
                else:
                    raise AssertionError('instalador inválido aceito')
            assert list(cache.iterdir()) == [instalador.parent]
        with mock.patch.object(atualizacao.subprocess, 'Popen') as iniciar:
            atualizacao.abrir_instalador(instalador, nova)
            iniciar.assert_called_once_with([os.fspath(instalador)], close_fds=True)
            instalador.write_bytes(b'MZ diferente')
            try:
                atualizacao.abrir_instalador(instalador, nova)
            except atualizacao.ErroAtualizacao:
                pass
            else:
                raise AssertionError('instalador alterado aceito')
            assert iniciar.call_count == 1
    assert not atualizacao.esperar_a_anterior(['programa.exe'])


@teste
def janela_de_atualizacao_mostra_notas_mantem_e_avisa_quando_falha():
    import cotw_app, atualizacao
    from unittest import mock
    falas = []
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save, [mock.patch('webbrowser.open', lambda *a, **k: None)])
        with pilha:
            app.falar = lambda fala, *a, **k: falas.append(fala)
            nova = atualizacao.Novidade('v1.0.1', atualizacao.PAGINA, '## O que mudou\n- **Ficou** melhor [veja](https://x)',
                                        atualizacao.DOWNLOADS + 'v1.0.1/a.zip', 10, '')
            app.mostrar_atualizacao(nova)
            app.abrir_janela_atualizacao()
            app.abrir_janela_atualizacao()                       # não abre duas
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaAtualizacao)]
            assert 'v1.0.1' in j.frase and j.notas == 'O que mudou\n•  Ficou melhor veja', j.notas
            assert j.bt_atualizar.cget('text') == idiomas.t('atu_ver_versao_github')
            j.manter()
            assert [f.codigo for f in falas] == ['M03'] and not j.winfo_exists()
            # baixando e dá errado: a janela explica e nada muda
            app.abrir_janela_atualizacao()
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaAtualizacao)]
            j.sozinho = True
            falso = mock.Mock(pronto=True, erro=OSError('sem rede'), feito=0, total=0)
            with mock.patch.object(atualizacao, 'Atualizando', lambda n: falso):
                j.atualizar()
            assert j.texto_falha == idiomas.t('atu_falha_instalador')
            j.destroy()
            app.destroy()


@teste
def achados_da_mesma_acao_vem_juntos_e_no_maximo_tres_por_abertura():
    import zoeira
    idiomas.salvar_config(achados_raros=[], zoeira=True)
    try:
        cartas = zoeira.Zoeira()
        fala = cartas.achar('R18', 'R17')                      # dois de uma vez: uma mensagem com os dois
        assert sorted(fala.codigos) == ['R17', 'R18'] and sorted(zoeira.achados()) == ['R17', 'R18']
        assert cartas.achar('R18', 'R17') is None             # já achados: não repete
        assert cartas.achar('R13', 'R14').codigos == ['R13']  # no máximo três por abertura
        assert cartas.achar('R14').codigo == 'Q07' and 'R14' not in zoeira.achados()
        assert zoeira.Zoeira().achar('R14').codigos == ['R14']  # abriu de novo: libera
    finally:
        idiomas.salvar_config(achados_raros=[], zoeira=True)


@teste
@so_com_amostras
def restauracao_por_reserva_preserva_os_outros_quatro_resets():
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'backups')
        original = core.Save.abrir(save.arquivo)
        cinco = original.chaves[:5]
        assert len(cinco) == 5
        backup = core.resetar_mapas(save, cinco, raiz)
        resetado = core.Save.abrir(save.arquivo)
        core.restaurar_reserva(save, backup, raiz, cinco[0])
        restaurado = core.Save.abrir(save.arquivo)
        assert set(restaurado.chaves) == set(resetado.chaves) | {cinco[0]}
        assert set(cinco[1:]).isdisjoint(restaurado.chaves)
        permitidas = resetado.tabela.posicoes_permitidas()
        assert all(a == b or i in permitidas for i, (a, b) in enumerate(zip(resetado.raw, restaurado.raw)))


@teste
@so_com_amostras
def restaura_uma_reserva_mesmo_com_o_arquivo_reorganizado_pelo_jogo():
    import struct
    completo, zerado = core.Save.abrir(COMPLETO), core.Save.abrir(ZERADO)

    def conteudo(s, chave):
        return core._conteudo_da_reserva(s.raw, s.tabela.valor(dict(s.tabela.entradas())[chave]))

    # nos arquivos do jogo, a corrente passa por todos os endereços em uso e só por eles
    for jogo in (completo, zerado):
        assert set(core._corrente_de_ponteiros(jogo.raw)) == core._ponteiros_vivos(jogo.raw)
    # o save novo tem a mesma reserva em outro lugar do arquivo: antes era recusado
    for chave, posicao in ((10, True), (3, False), (13, False)):
        try:
            core._restaurar_no_lugar(zerado, completo, chave)
            raise AssertionError('era para o lugar não bater')
        except core.ErroSave:
            pass
        novo = core.Save(core.montar_restauracao_reserva(zerado, completo, chave))
        assert novo.chaves == sorted({10, chave})
        assert conteudo(novo, chave) == conteudo(completo, chave)
        if not posicao:
            assert conteudo(novo, 10) == conteudo(zerado, 10)
        cab = struct.unpack_from('<4s10I', novo.raw, core.B)
        assert cab[10] + core.B == len(novo.raw)
        assert core._corrente_inteira(novo.raw)          # senão o jogo trava ao abrir
        velho = struct.unpack_from('<4s10I', zerado.raw, core.B)
        assert novo.raw[core.B + cab[5]:] == zerado.raw[core.B + velho[5]:]     # tipos e nomes iguais
    # várias em seguida, e um mapa resetado que ainda tem o lugar livre
    s = zerado
    for chave in completo.chaves:
        s = core.Save(core.montar_restauracao_reserva(s, completo, chave))
    assert s.chaves == completo.chaves and core._corrente_inteira(s.raw)
    assert all(conteudo(s, k) == conteudo(completo, k) for k in s.chaves)
    sem = core.Save(s.sem_mapas([3, 16])[0])
    volta = core.Save(core.montar_restauracao_reserva(sem, zerado, 10))
    assert volta.chaves == sem.chaves and conteudo(volta, 10) == conteudo(zerado, 10)
    volta = core.Save(core.montar_restauracao_reserva(volta, completo, 16))
    assert 16 in volta.chaves and 3 not in volta.chaves and conteudo(volta, 16) == conteudo(completo, 16)


@teste
def restaura_diretorio_ausente_depois_de_interrupcao():
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        documentos = Path(tmp)
        pai = documentos / 'Avalanche Studios' / 'COTW' / 'Saves'
        pai.mkdir(parents=True)
        save = pai / '76561198000000000'
        marca = '20261201-100000-000001'
        anterior = pai / f'{save.name}.anterior_tmp_{marca}'
        preparado = pai / f'{save.name}.restaurando_tmp_{marca}'
        anterior.mkdir()
        preparado.mkdir()
        shutil.copyfile(COMPLETO, anterior / core.NOME_ARQUIVO)
        shutil.copyfile(ZERADO, preparado / core.NOME_ARQUIVO)
        recuperadas, pendentes = core.recuperar_restauracoes_interrompidas([tmp])
        assert len(recuperadas) == 1 and not pendentes
        assert core.Save.abrir(save / core.NOME_ARQUIVO).dados == core.Save.abrir(COMPLETO).dados
        assert preparado.is_dir()
        assert core.recuperar_restauracoes_interrompidas([tmp]) == ([], [])


@teste
def recuperacao_com_duas_copias_espera_a_escolha():
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        docs = Path(tmp)
        pasta = docs / 'Avalanche Studios'
        pasta.mkdir()
        save = pasta / '76561198000000000'
        copias = []
        for segundos, origem in ((1, COMPLETO), (2, ZERADO)):
            marca = f'20261201-100000-{segundos:06d}'
            copia = pasta / f'{save.name}.anterior_tmp_{marca}'
            copia.mkdir()
            shutil.copyfile(origem, copia / core.NOME_ARQUIVO)
            (pasta / f'{save.name}.restaurando_tmp_{marca}').mkdir()
            copias.append(copia)
        auto, pendentes = core.recuperar_restauracoes_interrompidas([tmp])
        assert not auto and len(pendentes) == 1 and not save.exists()
        core.recuperar_copia_anterior(pendentes[0], copias[0])
        assert save.is_dir() and copias[1].is_dir()
        assert core.Save.abrir(save / core.NOME_ARQUIVO).dados == core.Save.abrir(COMPLETO).dados
        try:
            core.recuperar_copia_anterior(pendentes[0], copias[1])
        except core.ErroSave:
            pass
        else:
            raise AssertionError('um save ativo nunca pode ser sobrescrito pela recuperação')
        assert copias[1].is_dir()


@teste
def achados_raros_ficam_guardados_e_aparecem_no_hall():
    import cotw_app, zoeira
    idiomas.salvar_config(achados_raros=[], zoeira=True)
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            for agendado in app._agendados:          # sem o balão de boas-vindas no meio do teste
                app.after_cancel(agendado)
            app.baloes_ligados = True
            total = len(zoeira.TODOS_RAROS)
            app.falar(app.zoeira.achar('R13'))
            app.update()
            assert app.balao.fala.selo == f'Novo · 1 de {total}' and app.balao.link_colecao is not None
            assert app.balao.fila[0].codigo == 'Q01'               # depois vem o aviso que explica os achados
            app.balao.fechar()
            app.balao._proximo()
            fim = time.monotonic() + 2
            while not app.balao.aberto() and time.monotonic() < fim:
                app.update()
                time.sleep(0.02)
            assert app.balao.fala.codigo == 'Q01' and f'1 de {total}' in app.balao.fala.texto
            app.balao.fechar()
            assert app.zoeira.achar('R13') is None                 # o mesmo de novo: nada
            app.falar(app.zoeira.achar('R14'))
            assert app.balao.fala.selo == f'Novo · 2 de {total}' and zoeira.achados() == ['R13', 'R14']
            app.balao.fechar()
            app.abrir_hall()
            (hall,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaHall)]
            assert hall.contagem.cget('text') == f'2 de {total}' and not hasattr(hall.ovos['R14'], 'dica')
            assert hall.ovos['R01'].dica == idiomas.t('achado_dica_01')       # escondido: cadeado com a dica
            hall.abrir_achado('R14')
            assert 'Clicando rápido' in hall.textos_abertos['R14'].texto
            hall.abrir_achado('R14')
            assert hall.textos_abertos == {}
            hall.destroy()
            zoeira.definir(False)                                  # zoeira desligada: explica como ligar
            app.abrir_hall()
            (hall,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaHall)]
            assert 'zoeira está desligada' in hall.texto_achados
            hall.destroy()
            zoeira.definir(True)
            app.destroy()
    idiomas.salvar_config(achados_raros=[])


@teste
def achado_do_zanella_requer_botao_dos_detalhes_sem_onedrive():
    import cotw_app, diagnostico, zoeira
    from unittest import mock
    idiomas.salvar_config(achados_raros=[], zoeira=True)
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha, mock.patch.object(diagnostico, 'verificar', return_value=diagnostico.Resultado()):
            app.verificar_de_novo()
            assert 'R15' not in zoeira.achados()
            app.primeira_abertura = True               # na 1ª abertura do programa ainda não
            app.abrir_verificacao()
            assert 'R15' not in zoeira.achados()
            for w in app.winfo_children():
                if isinstance(w, cotw_app.JanelaVerificacao):
                    w.destroy()
            app.primeira_abertura = False
            app.abrir_verificacao()
            assert zoeira.achados() == ['R15']
            app.destroy()
    idiomas.salvar_config(achados_raros=[])


@teste
def assinatura_sherpa_requer_tres_cliques_e_abre_achado_no_hall():
    import cotw_app, zoeira
    idiomas.salvar_config(achados_raros=[], zoeira=True)
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            sobre = cotw_app.JanelaSobre(app)
            sobre._clicar_versao()
            sobre._clicar_versao()
            assert 'R19' not in zoeira.achados()
            sobre._clicar_versao()
            assert 'R19' in zoeira.achados()
            sobre.destroy()
            app.abrir_hall('R19')
            app.update()
            achado = next(w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaHall))
            assert achado.achado_aberto == 'R19' and 'Grindômetro' in achado.textos_abertos['R19'].texto
            app.destroy()
    idiomas.salvar_config(achados_raros=[])


@teste
def sugestao_e_erro_vao_pelo_formulario_e_log_so_com_a_caixinha():
    import cotw_app, envio
    from unittest import mock
    abertos, enviados, falas = [], [], []
    assert envio.ligado() and envio.CAMPOS['texto']          # o formulário de verdade está configurado
    idiomas.apagar_config('sugestao_rascunho')
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save, [mock.patch('webbrowser.open', lambda url, *a, **k: abertos.append(url))])
        with pilha:
            for tarefa in app._agendados:
                app.after_cancel(tarefa)
            app.falar = lambda fala, *a, **k: falas.append(fala)
            # formulário não configurado: copia o texto e abre o GitHub
            with mock.patch.object(envio, 'FORMULARIO', ''):
                app.link_sugestao.invoke()
                (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaSugestao)]
                j.enviar()
                assert 'Escreva' in j.aviso.cget('text')               # vazio: não envia
                j._tirar_dica()
                j.texto.insert('1.0', 'Ideia boa')
                j.enviar()
            assert abertos[-1].endswith('/issues/new') and 'Ideia boa' in app.clipboard_get()
            # formulário ligado
            with mock.patch.object(envio, 'FORMULARIO', 'ABC'), \
                 mock.patch.dict(envio.CAMPOS, {'tipo': '1', 'texto': '2', 'contato': '3', 'versao': '4', 'log': '5'}), \
                 mock.patch.object(envio, 'enviar', lambda *a, **k: enviados.append((a, k))):
                campos = envio.montar('erro', 'em ' + os.environ['USERPROFILE'] + '\\x', 'eu@x', '1.0', '')
                assert '%USERPROFILE%' in campos['entry.2'] and 'entry.5' not in campos
                j = cotw_app.JanelaSugestao(app, 'elogio')
                j._tirar_dica()
                j.texto.insert('1.0', 'Muito bom')
                j.enviar()
                for _ in range(30):
                    app.update()
                    if falas:
                        break
                    time.sleep(0.05)
                (args, _), = enviados
                assert args[0] == 'elogio' and args[1] == 'Muito bom' and args[4] == ''   # sem log
                assert [f.codigo for f in falas] == ['S03']
            # falhou: o texto fica guardado e volta na próxima vez
            with mock.patch.object(envio, 'FORMULARIO', 'ABC'), mock.patch.dict(envio.CAMPOS, {'texto': '2'}), \
                 mock.patch.object(envio, 'enviar', mock.Mock(side_effect=OSError('sem rede'))):
                j = cotw_app.JanelaSugestao(app)
                j._tirar_dica()
                j.texto.insert('1.0', 'Guarda isso')
                j.com_log.set(True)
                j.enviar()
                for _ in range(30):
                    app.update()
                    if j.bt_enviar.instate(['!disabled']):
                        break
                    time.sleep(0.05)
                assert j.aviso.cget('text') == app.zoeira.texto('S02')
                j.destroy()
                j = cotw_app.JanelaSugestao(app)
                assert j.escrito() == 'Guarda isso'
                j.destroy()
            # janela de erro: "Enviar este erro" leva os detalhes, sem o log
            erro = core.ErroSave('Não deu.', original=PermissionError(13, 'negado'))
            je = app.mostrar_erro(erro, 'Teste', prefixo='nao_foi_possivel_restaurar')
            assert '----- log -----' not in je.detalhes_sem_log and 'Não deu.' in je.detalhes_sem_log
            je.bt_enviar_erro.invoke()
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaSugestao)] or \
                [w for w in je.winfo_children() if isinstance(w, cotw_app.JanelaSugestao)]
            assert j.tipo == 'erro' and j.detalhes == je.detalhes_sem_log and j.escrito() == ''
            assert 'Não deu.' in j._conteudo()
            j.destroy()
            je.destroy()
            app.destroy()
    idiomas.apagar_config('sugestao_rascunho')



@teste
def log_mostra_como_fechou_travamento_e_envia_os_ultimos_5():
    import registro
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        antes = registro._arquivo, registro.PASTA
        try:
            # 1ª abertura: fecha normalmente
            registro.iniciar('1.1-teste', base=tmp)
            registro.log('abriu')
            registro.fechar('pelo X da janela')
            # 2ª abertura: trava e some sem fechar (como o Gerenciador de Tarefas)
            time.sleep(1.1)
            registro.iniciar('1.1-teste', base=tmp)
            assert 'fechou normalmente' in registro.resumo_anterior(), registro.resumo_anterior()

            class Parada:                     # janela que não volta a bater (travada)
                def after(self, *a):
                    pass
            with mock.patch.object(registro, 'LIMITE_TRAVA', 1):
                registro.vigiar_travamentos(Parada())
                for _ in range(40):
                    time.sleep(0.1)
                    if registro.TRAVOU in registro.conteudo_atual():
                        break
                texto = registro.conteudo_atual()
                assert registro.TRAVOU in texto, texto
                assert 'Parada em' in texto and 'log_mostra_como_fechou' in texto, texto   # mostra onde parou
                registro._fechado = True          # para o vigia sem escrever o fim (o processo "morreu")
                time.sleep(1.2)
            segunda = registro.arquivo_atual()
            assert registro.analisar(open(segunda, encoding='utf-8').read())[0] == 'travado'
            # 3ª abertura: percebe que a anterior não fechou e anota nos dois logs
            time.sleep(1.1)
            registro.iniciar('1.1-teste', base=tmp)
            assert 'NÃO fechou normalmente' in registro.resumo_anterior() and 'TRAVADA' in registro.resumo_anterior()
            assert registro.SEM_FIM in open(segunda, encoding='utf-8').read()
            registro.log(f'Save em {os.environ["USERPROFILE"]}\\x 76561198000004881')
            # os últimos 5: do mais novo para o mais antigo, mascarados e dentro do limite
            junto = registro.ultimos()
            assert junto.index('(esta abertura)') < junto.index('(TRAVOU)') < junto.index('(fechou normalmente)'), junto
            assert '7656…4881' in junto and os.environ['USERPROFILE'].lower() not in junto.lower()
            registro.log('x' * 100000)
            junto = registro.ultimos(limite=20000)
            assert len(junto) <= 20000 and 'Mission Rewind 1.1-teste' in junto and '(TRAVOU)' in junto
        finally:
            registro._arquivo, registro.PASTA = antes
            registro._fechado = False

# ---------------------------------------------------------------------------
# 1.0: nome Mission Rewind e modo dev (avançar missões)
# ---------------------------------------------------------------------------

@teste
def versao_1_0_e_nome_antigo_do_repositorio():
    import atualizacao, cotw_app
    assert cotw_app.VERSAO == '1.2.0' and cotw_app.TITULO == 'Mission Rewind'
    assert not atualizacao.mais_nova('v1.0.0', '1.0') and atualizacao.mais_nova('v1.0.1', '1.0')
    assert atualizacao.mais_nova('v1.1', '1.0') and not atualizacao.mais_nova('v0.9.9-beta', '1.0')
    assert atualizacao.link_seguro('https://github.com/Sheeerpha/ResetMissionsCOTW/releases') != atualizacao.PAGINA
    for idioma in ('pt', 'en', 'es'):
        idiomas.definir(idioma)
        assert idiomas.t('cabecalho') == 'Mission Rewind' and idiomas.t('subtitulo')
    idiomas.definir('pt')


@teste
@so_com_amostras
def modo_dev_avanca_so_a_historia_escolhida():
    import struct
    import avancar, voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antes = core.Save.abrir(save.arquivo)
        md5_antes = md5(save.arquivo)
        falta = avancar.maximo(antes, 11)
        assert falta >= 1, falta
        n = min(2, falta)
        ids = set(avancar.alvos(antes, 11, n))
        historia = avancar.historia_que_avanca(antes, 11, n)
        assert len(historia) == n and all(m.id in ids for m in historia)
        plano = voltar.planejar(antes, 11)
        assert all(not plano.missoes[i].visivel or i in {m.id for m in historia} for i in ids)
        avancar.avancar_missoes(save, 11, n, raiz)
        depois = core.Save.abrir(save.arquivo)
        assert len(depois.raw) == len(antes.raw) and depois.chaves == antes.chaves
        mudou = set()
        for k in antes.chaves:
            a, d = voltar.missoes_no_save(antes, k), voltar.missoes_no_save(depois, k)
            for mid, pos in a.items():
                ra = [bytes(antes.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(antes.raw, pos)]
                rd = [bytes(depois.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(depois.raw, d[mid])]
                if ra != rd:
                    mudou.add((k, mid))
        assert mudou and all(k == 11 and mid in ids for k, mid in mudou), mudou
        for m in historia:                           # a raiz de cada missão avançada ficou concluída
            q = voltar.missoes_no_save(depois, 11)[m.id]
            assert struct.unpack_from('<B', depois.raw, q + 9)[0] == 4, m.id
        assert avancar.maximo(depois, 11) == falta - n
        (bk,) = core.listar_backups(save, raiz)
        assert bk.tipo == 'avancar' and bk.n == n and bk.titulo == f'Antes de avançar missões em Rancho del Arroyo ({n})'
        hist, _ = core.ler_historico(save, raiz)
        assert any(h['acao'] == 'avancar' and h['n'] == n and 'Rancho del Arroyo' in core.texto_do_historico(h) for h in hist), hist
        core.restaurar_backup(save, bk, raiz)
        assert md5(save.arquivo) == md5_antes


@teste
@so_com_amostras
def modo_dev_altera_secundarias_e_abre_reserva_resetada():
    import avancar
    import voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        original = core.Save.abrir(save.arquivo)
        chave = 21
        antes = voltar.planejar(original, chave)
        alvos = avancar.secundarias_disponiveis(original, chave, experimental=True)
        assert len(alvos) + sum(m.estado == core.CONCLUIDA for m in antes.missoes.values()
                                if m.tipo == 'S' and m.visivel) == 54
        avancar.avancar_missoes(save, chave, len(alvos), raiz, secundarias=True, experimental=True)
        depois = core.Save.abrir(save.arquivo)
        plano = voltar.planejar(depois, chave)
        assert not avancar.secundarias_disponiveis(depois, chave, experimental=True)
        assert [m.estado for m in antes.historia] == [m.estado for m in plano.historia]
        avancar.desfazer_progresso(save, chave, 1, raiz, secundarias=True)
        assert len(avancar.secundarias_disponiveis(core.Save.abrir(save.arquivo), chave, experimental=True)) == 1
        core.resetar_mapas(save, [chave], raiz)
        assert chave not in core.Save.abrir(save.arquivo).chaves
        avancar.avancar_missoes(save, chave, 1, raiz, experimental=True)
        final = core.Save.abrir(save.arquivo)
        assert final.chaves == original.chaves
        assert [m for m in final.mapas() if m.chave != chave] == [m for m in original.mapas() if m.chave != chave]


@teste
@so_com_amostras
def palavra_secreta_abre_o_modo_dev():
    import types
    from unittest import mock
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            for c in 'xsherpade':
                app._digitou(types.SimpleNamespace(char=c))
            assert not [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaDev)]
            app._digitou(types.SimpleNamespace(char='V'))       # maiúscula também vale
            app.update()
            (j,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaDev)]
            for c in 'sherpadev':                                 # não abre duas
                app._digitou(types.SimpleNamespace(char=c))
            assert len([w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaDev)]) == 1
            assert j.mapas and j.bt_avancar.instate(['!disabled'])
            assert j.lista.size() > 0
            j.destroy()
            app.update()
            # também abre no .exe (instalador e portátil)
            with mock.patch.object(cotw_app.sys, 'frozen', True, create=True):
                for c in 'sherpadev':
                    app._digitou(types.SimpleNamespace(char=c))
                app.update()
                assert [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaDev)],                     'o modo dev não abriu no .exe'
            app.destroy()


@teste
def mensagens_de_varios_mapas_por_faixa_e_historias_completas():
    import random
    import zoeira
    idiomas.salvar_config(zoeira=True)
    z = zoeira.Zoeira(random.Random(1))
    z.raro_nesta_abertura = True          # sem achados raros no meio
    assert [z.faixa_de_mapas(n, 19) for n in (1, 2, 5, 6, 10, 11, 18, 19)] == \
        [1, '2-5', '2-5', '6-10', '6-10', '11+', '11+', 'todos']
    assert z.mapas_marcados(12, 19).codigo == 'H12'
    assert z.mapas_marcados(13, 19) is None            # uma vez por faixa, por abertura
    assert z.mapas_marcados(4, 19, completas=3).codigo == 'H16'
    assert z.mapas_marcados(8, 19, completas=7).codigo == 'H17'
    assert z.mapas_marcados(9, 19, completas=8).codigo != 'H17'
    z2 = zoeira.Zoeira(random.Random(2))
    z2.raro_nesta_abertura = True
    f = z2.mapa_escolhido(3, completa=True)
    assert f.codigo in ('H03', 'H13', 'H14', 'H15')
    assert z2.mapa_escolhido(4, completa=True) is None  # história completa: uma vez por abertura


@teste
def limpar_cache_faz_parecer_a_primeira_vez():
    import cotw_app
    idiomas.salvar_config(aberturas=7, backup_todos_oferecido=True, visto_intro_1_1=True, visto_modos_1_1=True,
                          fechamentos=4, achados_raros=['R01'], tema='escuro')
    try:
        cotw_app.limpar_cache()
        cfg = idiomas.ler_config()
        for k in ('aberturas', 'backup_todos_oferecido', 'visto_intro_1_1', 'visto_modos_1_1', 'fechamentos'):
            assert k not in cfg, k
        assert cfg.get('achados_raros') == ['R01'] and cfg.get('tema') == 'escuro'   # coleção e tema ficam
    finally:
        idiomas.salvar_config(backup_todos_oferecido=True, visto_intro_1_1=True, visto_modos_1_1=True,
                              visto_desfazer_1_1=True, achados_raros=[], tema='claro')


@teste
def chuva_de_coracoes_tem_limite_e_camada_transparente():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.deiconify()
            app.geometry('900x700+0+0')
            app.update()
            cotw_app._chuva.update(ativa=False, camada=None)
            app._no_coracao = True                                # mouse em cima do ♥
            camada = cotw_app.chover_coracoes(app)
            assert camada is not None and camada.attributes('-transparentcolor')
            assert cotw_app.chover_coracoes(app) is None          # uma camada por vez
            cv = camada.winfo_children()[0]
            for _ in range(130):                                  # ~6 s com o mouse parado em cima
                app.update()
                time.sleep(0.045)
                assert len(cv.find_all()) <= cotw_app.CORACOES_POR_CHUVA + cotw_app.BRILHOS_POR_CHUVA
            assert camada.winfo_exists() and cv.find_all(), 'parou de chover com o mouse em cima'
            app._no_coracao = False                               # tirou o mouse: termina e some
            for _ in range(160):
                app.update()
                time.sleep(0.03)
            assert not camada.winfo_exists() and not cotw_app._chuva['ativa']
            app._no_coracao = True                                # voltou o mouse: chove de novo na hora
            camada = cotw_app.chover_coracoes(app)
            assert camada is not None
            app._no_coracao = False
            for _ in range(160):
                app.update()
                time.sleep(0.03)
            assert not cotw_app._chuva['ativa']
            app.destroy()



@teste
def pulso_vai_para_o_botao_do_proximo_passo():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.deiconify()
            app.geometry('1180x900+0+0')
            app.update()
            # sem verificação ainda: nada pulsa
            app.verificacao = None
            app.atualizar_passos()
            app.update()
            assert app._alvo_do_pulso() is None
            app.verificar_agora()
            app.update()
            if app.verificacao is not None and app.verificacao.avisos and not app.avisos_aceitos:
                assert app._alvo_do_pulso() in (app.bt_li_aviso, app.link_detalhes)
                app.aceitar_avisos()
                app.update()
            if not app._verif_ok():
                app.destroy()
                return          # algo impede (ex.: o jogo aberto no PC dos testes): não dá para seguir
            app.save_confirmado = False
            app.atualizar_passos()
            app.update()
            assert app._alvo_do_pulso() is app.bt_e_este, app._alvo_do_pulso()
            # a moldura aparece em volta do botão
            app.pulso.ligar()
            for _ in range(4):
                app.update()
                time.sleep(0.07)
            assert app.pulso.alvo is app.bt_e_este and all(l.winfo_ismapped() for l in app.pulso.linhas)
            app.confirmar_save()                         # passo pronto: o pulso vai para o backup
            app.update()
            alvo = app._alvo_do_pulso()
            assert alvo in (app.bt_backup_save, app.bt_novo_backup, app.cartoes_modo), alvo
            if alvo is not app.cartoes_modo:
                app.backup_velho_aceito = True
                core.fazer_backup_save_completo(app.save_atual, app.raiz)
                app.atualizar_passos()
                app.update()
            # backup feito: antes dos mapas, a escolha "Resetar tudo / Voltar missões"
            if app.liberado(4):
                assert app._alvo_do_pulso() is app.cartoes_modo, app._alvo_do_pulso()
                app.trocar_modo('resetar')               # escolheu (mesmo o que já estava)
                app.update()
                assert app._alvo_do_pulso() is app.cartao_mapas, app._alvo_do_pulso()
                # Voltar missões: escolhido o mapa, primeiro a linha do tempo; depois o botão laranja
                app.trocar_modo('voltar')
                app.update()
                for chave in sorted(app.mapas):
                    app.ao_focar(chave)
                    app.update()
                    if cotw_app._visivel(getattr(app, 'tl', None)) and app.cartoes[3].estado == 'feito':
                        break
                if cotw_app._visivel(getattr(app, 'tl', None)) and app.cartoes[3].estado == 'feito':
                    assert app._alvo_do_pulso() is app.tl, app._alvo_do_pulso()
                    app.mudar_n(app.n_voltar + 1)
                    app.update()
                    alvo = app._alvo_do_pulso()
                    assert alvo is app.bt_voltar or alvo is None, alvo
            # com uma janela na frente ou "Reduzir animações", some
            cotw_app.temas.definir_acessibilidade(salvar=False, menos_animacoes=True)
            try:
                for _ in range(3):
                    app.update()
                    time.sleep(0.07)
                assert not any(l.winfo_ismapped() for l in app.pulso.linhas)
            finally:
                cotw_app.temas.definir_acessibilidade(salvar=False, menos_animacoes=False)
            app.destroy()



@teste
def passo_do_save_aceita_clique_em_qualquer_parte():
    """O selo MAIS RECENTE e o nível ficam em cima do passo: clicar neles também abre/fecha o passo."""
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.deiconify()
            app.avisos_aceitos = True          # a Steam aberta no PC deixaria o passo 1 com aviso
            app.confirmar_save()
            app.update()
            passo = app.cartoes[1]
            app.chip_nivel.configure(text='Nível 60')
            for w in (app.selo, app.chip_nivel, passo.valor, passo.titulo, passo.circulo, passo.chip):
                antes = passo.corpo.winfo_ismapped()
                w.event_generate('<Button-1>', x=2, y=2)
                for _ in range(5):
                    app.update()
                assert passo.corpo.winfo_ismapped() != antes, f'clique em {w} não abriu/fechou o passo'


@teste
def faixa_nao_pisca_ao_marcar_varios_mapas():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.deiconify()
            app.geometry('1300x900+0+0')
            app.avisos_aceitos = app.save_confirmado = app.backup_velho_aceito = True
            core.fazer_backup_save_completo(app.save_atual, app.raiz)
            app.trocar_modo('resetar')
            app.update()
            chaves = [k for k in app.mapas][:3]
            app.lista.selection_set([str(chaves[0])])
            for _ in range(15):          # tela pequena: a faixa pode mudar de altura e se redesenhar (60 ms)
                app.update()
                time.sleep(0.015)
            foto = app.banner.imagem
            for n in (2, 3):
                visivel_antes = app._banner_visivel
                app.lista.selection_set([str(k) for k in chaves[:n]])
                # logo depois de marcar: a tela continua mostrando a faixa de antes (e esmaece dela)
                from PIL import ImageChops, ImageStat
                def dif(x, y):
                    return sum(ImageStat.Stat(ImageChops.difference(x.convert('RGB'), y.convert('RGB'))).mean)
                agora = app._banner_visivel
                assert dif(agora, visivel_antes) < dif(agora, app._banner_base),                     'mostrou a faixa nova e voltou para a antiga'
                assert app.banner.imagem is foto, 'refez a imagem da faixa (pisca)'
                antes_texto = len(app.banner.find_withtag('foto'))
                app.atualizar_passos()                       # redesenho sem mudança: não mexe na foto
                assert len(app.banner.find_withtag('foto')) == antes_texto == 1
                for _ in range(30):
                    app.update()
                    time.sleep(0.015)
                assert app._banner_visivel is app._banner_base
            app.destroy()



@teste
def recado_do_modo_aparece_e_nao_tampa_os_botoes():
    import zoeira
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.deiconify()
            app.geometry('1180x900+0+0')
            for ag in app._agendados:
                app.after_cancel(ag)
            app.avisos_aceitos = app.save_confirmado = app.backup_velho_aceito = True
            core.fazer_backup_save_completo(app.save_atual, app.raiz)
            app.atualizar_passos()
            app.update()
            # clicar num modo (mesmo o que já está) dá um recado, uma vez por modo, perto do controle
            ditos = []
            falar = app.falar
            app.falar = lambda fala, **k: ditos.append((k.get('perto'), k.get('acima')))
            with mock.patch.object(zoeira, 'ligada', lambda: True):
                app.trocar_modo(app.modo)
                app.trocar_modo('voltar' if app.modo == 'resetar' else 'resetar')
                app.trocar_modo('resetar')
                app.trocar_modo('voltar')
            app.falar = falar
            assert sorted(id(p) for p, _ in ditos) == sorted([id(app.modo_resetar), id(app.modo_voltar)]) and                 all(a for _, a in ditos), ditos
            # o recado do modo fica logo ACIMA do botão clicado (não em cima da lista de mapas)
            app.baloes_ligados = True
            app.abrindo = False
            app.update()
            app.falar(zoeira.Fala('X01', 'Resetar tudo: como se você nunca tivesse pisado aqui.', 'comum'),
                      perto=app.modo_voltar, acima=True)
            for _ in range(20):
                app.update()
                time.sleep(0.02)
            bx, by, bw, bh = (app.balao.canvas.winfo_rootx(), app.balao.canvas.winfo_rooty(),
                              app.balao.canvas.winfo_width(), app.balao.canvas.winfo_height())
            assert by + bh <= app.modo_voltar.winfo_rooty(), (by, bh)
            lst = app.lista
            assert not (bx < lst.winfo_rootx() + lst.winfo_width() and lst.winfo_rootx() < bx + bw and
                        by < lst.winfo_rooty() + lst.winfo_height() and lst.winfo_rooty() < by + bh), 'na lista'
            app.balao.fechar()
            # o balão fica fora dos botões "Resetar tudo / Voltar missões" e fora da faixa do mapa
            app.baloes_ligados = True
            app.abrindo = False
            app.update()
            app.falar(zoeira.Fala('X01', 'Resetar tudo: como se você nunca tivesse pisado aqui.', 'comum'),
                      perto=app.cartoes_modo)
            for _ in range(20):
                app.update()
                time.sleep(0.02)
            def caixa(w):
                return (w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height())
            def sobrepoe(a, b):
                return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]
            bal = caixa(app.balao.canvas)
            assert not sobrepoe(bal, caixa(app.cartoes_modo)), (bal, caixa(app.cartoes_modo))
            assert not sobrepoe(bal, caixa(app.banner)), (bal, caixa(app.banner))
            # balão sem lugar certo (ex.: o do perfil, depois que "Sim, é este save" some) e o do passo 2
            for perto in (None, app.cartoes[1]):
                app.balao.fechar()
                app._ultimo_clique = (None, 0)
                app.falar(zoeira.Fala('X02', 'Nível 60? Respeito.', 'comum'), perto=perto)
                for _ in range(20):
                    app.update()
                    time.sleep(0.02)
                bal = caixa(app.balao.canvas)
                for w in (app.cartoes_modo, app.banner, app.bt_reset):
                    if w.winfo_ismapped():
                        assert not sobrepoe(bal, caixa(w)), (perto, bal, caixa(w))
            app.destroy()



@teste
def recados_em_espera_saem_um_de_cada_vez():
    import zoeira
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.deiconify()
            app.geometry('1180x900+0+0')
            for ag in app._agendados:
                app.after_cancel(ag)
            app.baloes_ligados = True
            app.abrindo = True                       # como na abertura: os dois ficam esperando
            app.falar(zoeira.Fala('X01', 'Boas-vindas.', 'comum'), livre=True)
            app.falar(zoeira.Fala('E08', 'Steam e Epic no mesmo PC?', 'comum'), livre=True)
            app.update()
            assert app.balao.janela is None
            app.abrindo = False
            vistos = []
            fim = time.monotonic() + 3
            while time.monotonic() < fim:
                app.update()
                f = app.balao.fala if app.balao.janela is not None else None
                if f is not None and (not vistos or vistos[-1] != f.codigo):
                    vistos.append(f.codigo)
                if len(vistos) == 1 and time.monotonic() > fim - 1.5:
                    break
                time.sleep(0.02)
            assert vistos == [vistos[0]] and vistos[0] in ('X01', 'E08'), ('o 1º foi trocado na hora', vistos)
            (app.balao.fechar(), app.balao._proximo())                        # o primeiro acabou: agora vem o outro
            fim = time.monotonic() + 3
            while time.monotonic() < fim and app.balao.janela is None:
                app.update()
                time.sleep(0.02)
            assert app.balao.janela is not None and app.balao.fala.codigo != vistos[0], 'o 2º não apareceu'
            # Nem uma resposta a clique substitui o recado que ainda está em exibição.
            app.falar(zoeira.Fala('X09', 'Depois do anterior.', 'comum'), livre=True)
            app.update()
            assert app.balao.fala.codigo != 'X09'
            (app.balao.fechar(), app.balao._proximo())
            fim = time.monotonic() + 2
            while app.balao.janela is None and time.monotonic() < fim:
                app.update()
                time.sleep(0.02)
            assert app.balao.fala.codigo == 'X09'
            app.destroy()



@teste
def recado_steam_e_epic_so_ao_confirmar_o_save():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        s1 = core.descrever_pasta(save_falso(tmp))
        s2 = core.descrever_pasta(save_falso(tmp, sub=('Avalanche Studios', 'Epic Games Store', 'COTW',
                                                       'Saves', 'abc123')))
        ditos = []
        with mock.patch.object(core, 'encontrar_saves', lambda: [s1, s2]),              mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')),              mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None),              mock.patch.object(cotw_app.zoeira, 'ligada', lambda: True),              mock.patch.object(cotw_app.App, 'falar', lambda self, fala, **k: ditos.append(fala and fala.codigo)):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            app.update()
            assert 'E08' not in ditos, ('apareceu na abertura', ditos)
            app.save_confirmado = False
            app.confirmar_save()
            assert ditos.count('E08') == 1, ditos
            app.confirmar_save()                    # uma vez só em cada abertura
            assert ditos.count('E08') == 1, ditos
            app.destroy()



@teste
def tempo_do_balao_acompanha_o_tamanho_do_texto():
    import cotw_app, zoeira
    B = cotw_app.Balao
    f = lambda n: B.duracao_de(zoeira.Fala('X01', 'a' * n, 'comum'))
    assert f(5) == B.MINIMO and f(50) == 6000 and f(5000) == B.MAXIMO and f(40) < f(90)



@teste
def limpar_cache_fecha_e_orienta_reabrir_pelo_atalho():
    import cotw_app, atualizacao
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.reiniciar_ao_limpar_cache = True
            with mock.patch.object(atualizacao.subprocess, 'Popen') as abre, \
                 mock.patch.object(cotw_app.messagebox, 'showinfo') as mensagem:
                janela = cotw_app.JanelaLimparCache(app)
                app.update()
                janela.limpar()
            abre.assert_not_called()
            assert 'atalho' in mensagem.call_args.args[1]


@teste
def trocar_daltonismo_sempre_da_um_recado():
    import cotw_app, zoeira
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            ditos = []
            with mock.patch.object(cotw_app.App, 'falar', lambda self, fala, **k: ditos.append(fala and fala.codigo)), \
                 mock.patch.object(zoeira, 'achados', lambda: ['R16']):
                try:
                    app.mudar_acessibilidade(daltonismo='deutan')
                    app.mudar_acessibilidade(daltonismo='tritan')
                    app.mudar_acessibilidade(daltonismo='nenhum')
                finally:
                    cotw_app.temas.definir_acessibilidade(salvar=False, daltonismo='nenhum')
            assert ditos == ['L16', 'L16', 'L17'], ditos
            assert '{tipo}' not in app.zoeira.daltonismo_mudou('deutan', 'Deuteranopia').texto
            app.destroy()


@teste
def logs_tem_o_nome_novo_e_apagam_os_antigos_primeiro():
    import registro
    with tempfile.TemporaryDirectory() as tmp:
        for nome in ('ResetMissionsCOTW_2026-11-01_10-00-00.log', 'ResetMissionsCOTW_2026-11-02_10-00-00.log',
                     'MissionRewind_2026-11-20_10-00-00.log', 'MissionRewind_2026-11-21_10-00-00.log',
                     'MissionRewind_2026-11-22_10-00-00.log'):
            open(os.path.join(tmp, nome), 'w').close()
        antes = registro._arquivo, registro.PASTA
        try:
            novo = registro.iniciar('1.0', base=tmp)
        finally:
            registro._arquivo, registro.PASTA = antes
        assert os.path.basename(novo).startswith('MissionRewind_'), novo
        sobra = sorted(os.listdir(tmp))
        assert len(sobra) == registro.MAXIMO, sobra
        assert 'ResetMissionsCOTW_2026-11-01_10-00-00.log' not in sobra, sobra       # o mais antigo saiu
        assert all(n in sobra for n in ('MissionRewind_2026-11-20_10-00-00.log',
                                        'MissionRewind_2026-11-22_10-00-00.log')), sobra


@teste
def dados_dentro_do_exe_seguem_a_versao_e_as_pecas_tem_o_mesmo_nome():
    import dados_exe, cotw_app as app
    texto = dados_exe.texto(dados_exe.versao_do_programa())
    assert dados_exe.versao_do_programa() == app.VERSAO
    assert "'CompanyName', 'Sheeerpha (Sherpa)'" in texto and f"'FileVersion', '{app.VERSAO}'" in texto
    assert 'filevers=(1, 2, 0, 0)' in dados_exe.texto('1.2 (Beta)')
    aqui = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(aqui, 'gerar_exe.ps1'), encoding='utf-8-sig') as f:
        gerar = f.read()
    with open(os.path.join(aqui, 'instalador.iss'), encoding='utf-8-sig') as f:
        instalador = f.read()
    assert '--onefile' in gerar, 'o portatil precisa continuar num .exe so (a 1.0 se atualiza por ele)'
    assert '--contents-directory arquivos_do_app' in gerar and '#define Pecas "arquivos_do_app"' in instalador


@teste
def janela_voltou_tem_aviso_de_backup_e_link_do_canal():
    import cotw_app
    from unittest import mock
    abertos, chamadas = [], []
    idiomas.salvar_config(zoeira=True, aviso_visto=cotw_app.VERSAO)

    def janela(app):
        app.onde_canal, app.segundos_das_aberturas, app.dias_sem_abrir = 'abrir', [], 0
        return cotw_app.JanelaAviso(app, depois=lambda: chamadas.append('depois'), primeira_vez=False)
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save, [mock.patch('webbrowser.open', lambda url, *a, **k: abertos.append(url))])
        with pilha:
            app.deiconify()
            j = janela(app)
            app.update()
            j.fala_volta.event_generate('<Button-1>')
            assert abertos == [cotw_app.LINK_YOUTUBE], abertos
            assert 'sem backup' in j.texto_backup.cget('text')
            j.renovar_backups()
            assert not j.pendentes_backup and core.listar_backups_save(save, app.raiz)
            j.fechar()
            j = janela(app)
            assert j.aviso_backup is None              # tudo em dia: so a mensagem
            j.fechar()
            # o balao inteiro do canal abre o YouTube
            abertos.clear()
            app.balao = getattr(app, 'balao', None) or cotw_app.Balao(app)
            app.balao.mostrar(app.zoeira.canal())
            app.update()
            app.balao.canvas.event_generate('<Button-1>', x=3, y=3)
            assert abertos == [cotw_app.LINK_YOUTUBE], abertos


@teste
def versao_nova_espera_a_janela_de_abertura_fechar():
    import atualizacao, cotw_app
    from unittest import mock
    idiomas.salvar_config(aviso_visto=cotw_app.VERSAO, aberturas=5)
    nova = atualizacao.Novidade('v99.0.0', atualizacao.PAGINA, 'x')
    vistas, erros = set(), []
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        classe = cotw_app.App
        app, pilha = _app_de_teste(tmp, save, [
            mock.patch.object(atualizacao, 'verificar', lambda *a, **k: nova),
            mock.patch.object(classe, 'verificar_atualizacao_ao_abrir', True),
            mock.patch.object(classe, 'mostrar_aviso_ao_abrir', True)])
        with pilha:
            app.deiconify()

            def rodar(segundos, ate=None):
                fim = time.time() + segundos
                while time.time() < fim:
                    app.update()
                    abertas = [type(w).__name__ for w in app.winfo_children()
                               if isinstance(w, (cotw_app.JanelaAviso, cotw_app.JanelaAtualizacao))]
                    vistas.update(abertas)
                    if len(abertas) > 1:
                        erros.append(abertas)
                    if ate and ate in abertas:
                        return
                    time.sleep(0.01)
            rodar(2.5)
            assert vistas == {'JanelaAviso'}, vistas
            (aviso,) = [w for w in app.winfo_children() if isinstance(w, cotw_app.JanelaAviso)]
            aviso.fechar()
            rodar(6, 'JanelaAtualizacao')
            assert 'JanelaAtualizacao' in vistas and not erros, (vistas, erros)


@teste
def saudacoes_se_completam_e_seguem_a_ordem_dos_momentos():
    import datetime
    import saudacoes as sd, zoeira
    m = sd.momento
    agora = datetime.datetime(2026, 12, 3, 20)
    for esperado, campos in (('insistiu', dict(segundos=[800, 60], canal=True)), ('rapidinho', dict(segundos=[5000, 899], mesmo_dia=True)),
                             ('sumiu_muito', dict(dias=31, canal=True)), ('sumiu', dict(dias=3, canal=True)),
                             ('sumiu', dict(dias=30)), ('canal', dict(canal=True, mesmo_dia=True)),
                             ('mesmo_dia', dict(segundos=[901], mesmo_dia=True)), ('sorteio', dict(dias=2)),
                             ('sorteio', dict(segundos=[-50]))):
        assert m(agora, **campos) == esperado, (esperado, campos)
    assert sum(len(g) for g in sd.PARES.values()) == 68
    for grupo, pares in sd.PARES.items():
        for par in pares:
            assert len(par) == 3 and all(len(x) == 2 and all(x) for x in par), (grupo, par)
            for x in par:
                assert len(x[0]) <= 45, x[0]
    # cada horario so pode sortear o que e dele
    quinta = sd._do_sorteio(datetime.datetime(2026, 12, 3, 3))
    assert any(c.startswith('madrugada') for c in quinta) and not any(c.startswith(('noite', 'manha', 'fim')) for c in quinta)
    assert any(c.startswith('fim_de_semana') for c in sd._do_sorteio(datetime.datetime(2026, 12, 5, 14)))
    zo = zoeira.Zoeira()
    zo.baralhos = {}
    antes = idiomas.atual()
    try:
        for lingua in ('pt', 'en', 'es'):
            idiomas.definir(lingua)
            vistos = [sd.escolher(zo, True, agora=agora, dias=40) for _ in range(5)]
            assert len({v.codigo for v in vistos}) == 5, 'nao repete ate acabar'
            assert not any('{' in v.titulo + v.frase for v in vistos) and any('40' in v.titulo for v in vistos)
            for _ in range(30):
                v = sd.escolher(zo, True, agora=agora)
                assert v.titulo and v.frase and '{' not in v.frase
            for _ in range(3):
                assert '{' not in sd.escolher(zo, True, agora=agora, segundos=[1, 2]).frase
            assert sd.escolher(zo, True, agora=agora, canal=True).canal
            assert sd.escolher(zo, False, agora=agora, canal=True).titulo in sd.TITULO_SERIO
    finally:
        idiomas.definir(antes)


@teste
def canal_que_perde_a_vez_sai_na_proxima_abertura():
    with tempfile.TemporaryDirectory() as tmp:
        app, pilha = _app_de_teste(tmp, core.descrever_pasta(save_falso(tmp)))
        with pilha:
            idiomas.salvar_config(zoeira=True, canal_pendente=False)
            app.onde_canal, app.dias_sem_abrir, app.abriu_hoje, app.segundos_das_aberturas = 'abrir', 0, True, [10]
            assert app.saudacao().codigo.startswith('rapidinho')
            app.onde_canal, app.segundos_das_aberturas = None, []
            assert app.saudacao().canal
            assert app.saudacao().codigo.startswith('mesmo_dia')
            app._anotar_abertura()
            app._anotar_abertura()
            assert len(app.segundos_das_aberturas) >= 1 and app.abriu_hoje



@teste
def video_tutorial_aparece_nas_boas_vindas():
    import cotw_app
    from unittest import mock
    abertos = []
    antes = idiomas.atual()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            save = core.descrever_pasta(save_falso(tmp))
            app, pilha = _app_de_teste(tmp, save, [mock.patch('webbrowser.open', lambda url, *a, **k: abertos.append(url))])
            with pilha:
                for idioma in ('pt', 'en'):
                    idiomas.definir(idioma)
                    j = cotw_app.JanelaIntro(app)
                    app.update()
                    assert j.video.winfo_manager(), idioma                 # boas-vindas: link do vídeo
                    j.link_video.invoke()
                    assert abertos[-1] == cotw_app.LINK_VIDEO
                    avisos = [w for w in j.video.winfo_children() if w is not j.link_video]
                    assert bool(avisos) == (idioma != 'pt'), avisos           # faixa de áudio só fora do pt
                    j.proximo()
                    assert not j.video.winfo_manager()                       # só na 1ª página
                    j.destroy()
                app.destroy()
    finally:
        idiomas.definir(antes)


@teste
@so_com_amostras
def resetar_secundarias_volta_so_as_secundarias():
    import struct
    import voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antes = core.Save.abrir(save.arquivo)
        assert voltar.situacao_secundarias(antes, 9)[0] == 'sem'          # Silver Ridge: sem secundárias
        com = [k for k in antes.chaves if voltar.situacao_secundarias(antes, k)[0] == 'ok']
        assert com, [(k, voltar.situacao_secundarias(antes, k)) for k in antes.chaves]
        alvo = com[0]
        ids = set(voltar.secundarias_do_mapa(antes, alvo))
        plano = voltar.planejar(antes, alvo)
        assert all(plano.missoes[i].tipo == 'S' or not plano.missoes[i].visivel for i in ids)
        voltar.resetar_secundarias(save, [alvo], raiz)
        depois = core.Save.abrir(save.arquivo)
        assert len(depois.raw) == len(antes.raw) and depois.chaves == antes.chaves
        mudou = set()
        for k in antes.chaves:
            a, d = voltar.missoes_no_save(antes, k), voltar.missoes_no_save(depois, k)
            for mid, pos in a.items():
                ra = [bytes(antes.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(antes.raw, pos)]
                rd = [bytes(depois.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(depois.raw, d[mid])]
                if ra != rd:
                    mudou.add((k, mid))
        assert mudou and all(k == alvo and mid in ids for k, mid in mudou), mudou
        modelo = voltar.dados()[str(alvo)]['modelos']
        for mid in ids:
            arv = voltar.arvore(depois.raw, voltar.missoes_no_save(depois, alvo)[mid])
            if str(mid) in modelo:
                estados = [list(struct.unpack_from('<iBB', depois.raw, q + 4)) for q, _i, _n in arv]
                assert estados == [modelo[str(mid)][5 * k + 1:5 * k + 4] for k in range(len(arv))], mid
        assert voltar.situacao_secundarias(depois, alvo)[0] == 'nada'
        (bk,) = core.listar_backups(save, raiz)
        assert bk.tipo == 'secundarias' and core.nome_do_mapa(alvo) in bk.titulo, bk.titulo
        assert md5(bk.arquivo) == md5(COMPLETO)
        hist, _ = core.ler_historico(save, raiz)
        assert hist[0]['acao'] == 'secundarias' and any(core.nome_do_mapa(alvo) in core.texto_do_historico(h) for h in hist), hist
        try:
            voltar.resetar_secundarias(save, [9], raiz)
            assert False, 'deveria recusar mapa sem secundárias'
        except core.ErroSave:
            pass
        core.restaurar_backup(save, bk, raiz)
        assert md5(save.arquivo) == md5(COMPLETO)


@teste
@so_com_amostras
def modo_secundarias_na_janela_mantem_os_mapas_marcados():
    import voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        core.fazer_backup_save_completo(save, os.path.join(tmp, 'b'))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.avisos_aceitos = app.save_confirmado = True
            app.atualizar_passos()
            assert app.liberado(4)
            antes = core.Save.abrir(save.arquivo)
            com = [k for k in antes.chaves if voltar.situacao_secundarias(antes, k)[0] == 'ok']
            app.trocar_modo('resetar')
            app.lista.selection_set((str(com[0]), '9'))
            app.update()
            app.trocar_modo('secundarias')
            app.update()
            assert app.com_caixinhas() and set(app.marcados()) == {com[0], 9}, app.marcados()
            assert (9, 'sem') in app.avisos_secundarias, app.avisos_secundarias
            assert str(app.bt_reset.cget('state')) != 'disabled'
            app.resetar()                                       # o mapa sem secundárias é ignorado
            app.update()
            import voltar as _v
            assert _v.situacao_secundarias(core.Save.abrir(save.arquivo), com[0])[0] == 'nada'
            assert core.listar_backups(save, os.path.join(tmp, 'b'))[0].tipo == 'secundarias'
            app.lista.selection_set((str(com[0]), '9'))
            app.trocar_modo('resetar')
            assert set(app.marcados()) == {com[0], 9}
            app.trocar_modo('voltar')
            assert not app.com_caixinhas()
            app.destroy()
        idiomas.salvar_config(locais_saves=[])


@teste
@so_com_amostras
def escolher_secundarias_leva_junto_as_que_dependem():
    import voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        raiz = os.path.join(tmp, 'b')
        antes = core.Save.abrir(save.arquivo)
        # em todos os mapas: nada da lista leva junto uma missão da história
        escolhido = None
        for k in antes.chaves:
            plano = voltar.planejar(antes, k)
            for g in voltar.lista_secundarias(antes, k):
                for item in g:
                    assert item.missao.tipo == 'S' and item.missao.visivel
                    if not item.pode:
                        continue
                    ids = voltar.secundarias_do_mapa(antes, k, [item.id])
                    assert not any(plano.missoes[i].tipo == 'M' and plano.missoes[i].visivel for i in ids)
                    assert set(item.junto) <= set(ids)
                    if escolhido is None and item.junto:
                        escolhido = (k, item)
        assert escolhido, 'o save de exemplo deveria ter uma corrente de secundárias'
        k, item = escolhido
        ids = set(voltar.secundarias_do_mapa(antes, k, [item.id]))
        voltar.resetar_secundarias(save, {k: {item.id}}, raiz)
        depois = core.Save.abrir(save.arquivo)
        mudou = set()
        for kk in antes.chaves:
            a, d = voltar.missoes_no_save(antes, kk), voltar.missoes_no_save(depois, kk)
            for mid, pos in a.items():
                ra = [bytes(antes.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(antes.raw, pos)]
                rd = [bytes(depois.raw[q:q + core.NODE]) for q, _i, _n in voltar.arvore(depois.raw, d[mid])]
                if ra != rd:
                    mudou.add((kk, mid))
        assert mudou and all(kk == k and mid in ids for kk, mid in mudou), mudou
        assert (k, item.id) in mudou
        restantes = {i.id for g in voltar.lista_secundarias(depois, k) for i in g}
        assert item.id not in restantes and not (set(item.junto) & restantes)
        # outras secundárias com progresso continuam lá
        outras = {i.id for g in voltar.lista_secundarias(antes, k) for i in g} - ids
        assert outras <= restantes
        itens, _ = core.ler_historico(save, raiz)
        n = len(voltar.secundarias_com_progresso(antes, k, ids))
        assert itens[0]['n'] == n and core.texto_do_historico(itens[0]) == idiomas.t(
            'hist_secundarias_algumas', n=n, mapas=core.nome_do_mapa(k))
        try:
            voltar.resetar_secundarias(save, {k: set()}, raiz)
            assert False, 'escolha vazia deveria ser recusada'
        except core.ErroSave:
            pass


@teste
@so_com_amostras
def janela_escolher_secundarias_trava_as_que_vao_junto():
    import cotw_app
    import voltar
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        core.fazer_backup_save_completo(save, os.path.join(tmp, 'b'))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            app.avisos_aceitos = app.save_confirmado = True
            app.atualizar_passos()
            s = core.Save.abrir(save.arquivo)
            k, item = next((k, i) for k in s.chaves for g in voltar.lista_secundarias(s, k) for i in g
                           if i.pode and i.junto)
            app.trocar_modo('secundarias')
            app.lista.selection_set((str(k),))
            app.update()
            assert k in app.links_escolher
            j = app.abrir_escolha_secundarias(k)
            app.update()
            assert all(v.get() for i, v in j.vars.items() if j.itens[i].pode)      # começa com todas
            j.desmarcar_todas()
            assert not any(v.get() for v in j.vars.values()) and j.bt_usar.instate(['disabled'])
            j.vars[item.id].set(True)
            j.clicou(item.id)
            for d in item.junto:
                assert j.vars[d].get() and j.caixas[d].instate(['disabled']), d
                assert j.nomes[item.id] in j.notas[d].nota.cget('text')
            j.vars[item.junto[0]].set(False)            # tentar desmarcar uma que vai junto: não deixa
            j.clicou(item.junto[0])
            assert j.vars[item.junto[0]].get()
            esperado = {item.id, *item.junto}
            j.usar()
            app.update()
            assert app.sec_escolha[k] == esperado, app.sec_escolha
            assert str(len(esperado)) in app.texto_chip_secundarias(k, app.situacao_secundarias(k))
            botoes = app.links_escolher[k]
            assert botoes.bt_escolher.aceso and not botoes.bt_todas.aceso
            assert str(len(esperado)) in botoes.bt_escolher.cget('text')
            botoes.bt_todas.invoke()                    # "Todas as secundárias" desfaz a escolha
            app.update()
            assert k not in app.sec_escolha and app.links_escolher[k].bt_todas.aceso
            app.escolher_secundarias(k, esperado)
            assert '(teste)' in app.modo_secundarias.titulo.cget('text')
            assert app.aviso_teste_sec.winfo_exists()
            app.resetar()
            app.update()
            assert k not in app.sec_escolha
            depois = core.Save.abrir(save.arquivo)
            restantes = {i.id for g in voltar.lista_secundarias(depois, k) for i in g}
            assert not (esperado & restantes)
            app.destroy()
        idiomas.salvar_config(locais_saves=[])


@teste
def caixinha_que_remonta_a_janela_nao_da_erro_e_modos_na_ordem_nova():
    import cotw_app
    with tempfile.TemporaryDirectory() as tmp:
        save = core.descrever_pasta(save_falso(tmp))
        app, pilha = _app_de_teste(tmp, save)
        with pilha:
            # o aviso de log de uma caixinha já apagada chega com o nome dela (texto), não com ela
            evento = cotw_app.tk.Event()
            evento.widget = '.!frame.!checkbutton'
            cotw_app.App._anotar_opcao(evento)
            # ordem dos modos: Resetar tudo, Voltar missões da história, Resetar secundárias
            colunas = [int(m.grid_info()['column']) for m in (app.modo_resetar, app.modo_voltar,
                                                               app.modo_secundarias)]
            assert colunas == [0, 1, 2], colunas
            # fundo com curvas de nível: atrás de tudo e some com o alto contraste
            assert app.topo_cv is not None and app.topo_cv.winfo_manager() == 'place'
            img = cotw_app.topografia.imagem(300, 200, '#121314', 'escuro')
            assert img.size == (300, 200) and img.getextrema() != ((18, 18), (19, 19), (20, 20))
            faixa = cotw_app.faixa_mapa.montar(None, 400, 120)
            lisa = cotw_app.faixa_mapa.montar(None, 400, 120, curvas=False)
            assert faixa.size == lisa.size and faixa.tobytes() != lisa.tobytes()
            app.mudar_acessibilidade(contraste=True)
            try:
                assert app.topo_cv is None
            finally:
                app.mudar_acessibilidade(contraste=False)
            app.destroy()


@teste
def esquecer_pasta_escolhida_tira_da_lista_sem_apagar_nada():
    import cotw_app
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        tres_saves(tmp)
        docs = os.path.join(tmp, 'Documentos')
        achados = {'lista': core.encontrar_saves([docs])}
        perguntas = []
        with mock.patch.object(core, 'encontrar_saves', lambda: achados['lista']),              mock.patch.object(core, 'pasta_do_programa_padrao', lambda: os.path.join(tmp, 'b')),              mock.patch.object(core, 'migrar_pasta_antiga', lambda raiz: None),              mock.patch.object(cotw_app.messagebox, 'showinfo', lambda *a, **k: None),              mock.patch.object(cotw_app.messagebox, 'askyesno', lambda *a, **k: perguntas.append(a) or True):
            app = cotw_app.App()
            app.withdraw()
            app.iniciar()
            app.update()
            outra = save_falso(tmp, sub=('OutroLugar', 'Avalanche Studios', 'COTW', 'Saves', '76561190000000009'))
            escolher = lambda: mock.patch.object(cotw_app.filedialog, 'askdirectory',
                                                 lambda **k: os.path.join(tmp, 'Documentos', 'OutroLugar'))
            with escolher():
                app.escolher_pasta()
            app.alternar_trocar(True)
            # só o save escolhido à mão tem o botão "Esquecer pasta"
            assert [s.pasta for s, _ in app.links_esquecer] == [app.save_atual.pasta], app.links_esquecer
            assert len(app.saves) == 4
            s, link = app.links_esquecer[0]
            assert 'Esquecer pasta' in link.cget('text')
            app.esquecer_save(s)
            assert perguntas and 'Nada é apagado' in perguntas[0][1]
            assert len(app.saves) == 3 and all(x.pasta != outra for x in app.saves)
            assert app.save_atual is not None and app.save_atual.pasta != outra
            assert all(l['pasta'] != outra for l in app._locais_lembrados())
            assert os.path.isfile(os.path.join(outra, core.NOME_ARQUIVO))      # nada apagado
            assert not app.links_esquecer and len(app.linhas_saves) == 3
            # mesmo se a busca automática achar a pasta, ela continua esquecida
            achados['lista'] = achados['lista'] + [core.descrever_pasta(outra)]
            app.atualizar_saves()
            assert len(app.saves) == 3
            # escolher a pasta de novo traz o save de volta
            with escolher():
                app.escolher_pasta()
            assert os.path.normcase(app.save_atual.pasta) == os.path.normcase(outra) and len(app.saves) == 4
            assert app._pastas_esquecidas() == []
            app.destroy()


print()
if pulados:
    print(f'{pulados} teste(s) pulado(s) por falta dos saves de exemplo')
print('TUDO CERTO' if falhas == 0 else f'{falhas} TESTE(S) FALHARAM')
sys.exit(1 if falhas else 0)
