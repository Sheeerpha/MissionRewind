"""Botão de Emergência: cópia automática do save inteiro no primeiro uso e a cada versão nova do programa.

- Vale para todos os saves, contas e plataformas. Até LIMITE por save.
- A cópia protegida (no começo, a primeira) nunca é apagada. Com mais de DIAS_PROTEGIDA dias, uma
  cópia nova e conferida assume a proteção; a antiga só perde o cadeado.
- Só lê o save. Para devolver, usa a mesma restauração segura do save completo.
"""

import datetime
import json
import os
from dataclasses import dataclass

import cotw_core as core
import perfil
import registro

PASTA = 'Backups_EMERGENCY'
LIMITE = 20
DIAS_PROTEGIDA = 30


@dataclass
class Emergencia(core.BackupSave):
    versao: str = ''
    motivo: str = 'primeira'          # 'primeira', 'atualizacao' ou 'renovacao'
    nivel: int = None
    dinheiro: int = None
    plataforma: str = ''
    pasta_do_save: str = ''
    save_id: str = ''

    def save(self):
        """O save de onde esta cópia veio (mesmo que a pasta dele tenha sumido)."""
        s = core.descrever_pasta(self.pasta_do_save)
        s.plataforma = self.plataforma or s.plataforma
        return s


def pasta(save, raiz):
    return os.path.join(core.pasta_do_save_no_programa(save, raiz), PASTA)


def _ler(base):
    try:
        nomes = os.listdir(base)
    except OSError:
        return []
    lista = []
    for nome in nomes:
        caminho = os.path.join(base, nome)
        try:
            with open(os.path.join(caminho, 'info.json'), encoding='utf-8') as f:
                i = json.load(f)
            lista.append(Emergencia(
                caminho, datetime.datetime.fromisoformat(i['criado_em']), 'emergencia',
                tamanho=int(i.get('tamanho') or 0), arquivos=int(i.get('arquivos') or 0),
                versao=str(i.get('versao') or ''), motivo=str(i.get('motivo') or 'primeira'),
                nivel=i.get('nivel'), dinheiro=i.get('dinheiro'), plataforma=str(i.get('plataforma') or ''),
                pasta_do_save=str(i.get('pasta_do_save') or ''), save_id=str(i.get('save_id') or '')))
        except (OSError, ValueError, KeyError, TypeError):
            continue                  # cópia pela metade ou pasta estranha: não aparece na lista
    lista.sort(key=lambda b: b.quando, reverse=True)
    if lista:
        protegida = lista[-1]
        try:
            with open(os.path.join(base, 'protected.json'), encoding='utf-8') as f:
                nome = json.load(f)
            protegida = next((b for b in lista if os.path.basename(b.pasta) == nome), protegida)
        except (OSError, ValueError):
            pass
        protegida.protegido = True
    return lista


def listar(save, raiz):
    return _ler(pasta(save, raiz))


def listar_tudo(raiz):
    """Cópias de todos os saves (inclusive dos que não aparecem mais no PC), da mais nova para a mais velha."""
    todas = []
    for atual, pastas, _ in os.walk(raiz):
        if PASTA in pastas:
            todas += _ler(os.path.join(atual, PASTA))
            pastas.clear()
        elif os.path.relpath(atual, raiz).count(os.sep) >= 2:
            pastas.clear()
    todas.sort(key=lambda b: b.quando, reverse=True)
    return todas


def motivo_para_fazer(save, raiz, versao, agora=None):
    """'primeira', 'atualizacao', 'renovacao' ou None (não precisa)."""
    lista = listar(save, raiz)
    if not lista:
        return 'primeira'
    if not any(b.versao == versao for b in lista):
        return 'atualizacao'
    protegida = next(b for b in lista if b.protegido)
    if (agora or datetime.datetime.now()) - protegida.quando > datetime.timedelta(days=DIAS_PROTEGIDA):
        return 'renovacao'
    return None


@registro.medir('backup de emergência')
def criar(save, raiz, versao, motivo):
    """Copia a pasta inteira do save, confere a cópia e só então cuida da proteção e do limite."""
    core.preparar_pasta_do_programa(raiz)
    base = pasta(save, raiz)
    os.makedirs(base, exist_ok=True)
    agora = datetime.datetime.now()
    maior = max(core._arquivos_da_pasta(save.pasta), key=len, default=core.NOME_ARQUIVO)
    destino = core._destino_backup(base, agora, 'Emergency', os.path.join(core.PASTA_ARQUIVOS_SAVE, maior))
    os.makedirs(destino)
    copia = os.path.join(destino, core.PASTA_ARQUIVOS_SAVE)
    try:
        core._copiar_pasta(save.pasta, copia)          # já confere byte a byte
        core.Save.abrir(os.path.join(copia, core.NOME_ARQUIVO))
        arquivos = core._arquivos_da_pasta(copia)
        dados = perfil.ler(copia) or {}
        info = {'criado_em': agora.isoformat(timespec='seconds'), 'tipo': 'emergencia', 'motivo': motivo,
                'versao': versao, 'nivel': dados.get('nivel'), 'dinheiro': dados.get('dinheiro'),
                'plataforma': save.plataforma, 'pasta_do_save': save.pasta, 'save_id': save.id,
                'tamanho': sum(os.path.getsize(c) for c in arquivos.values()), 'arquivos': len(arquivos)}
        with open(os.path.join(destino, 'info.json'), 'w', encoding='utf-8') as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
    except Exception as erro:
        registro.log_erro(f'Backup de emergência falhou: {destino}', erro)
        core._apagar_sem_erro(destino)
        raise
    lista = _ler(base)
    protegida = next(b for b in lista if b.protegido)
    nome = os.path.basename(protegida.pasta)
    if agora - protegida.quando > datetime.timedelta(days=DIAS_PROTEGIDA):
        nome = os.path.basename(destino)               # a cópia nova assume; a antiga só perde o cadeado
    marcador = os.path.join(base, 'protected.json')
    with open(marcador + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(nome, f)
    os.replace(marcador + '.tmp', marcador)
    for b in lista:
        b.protegido = os.path.basename(b.pasta) == nome
    core._limpar_backups(lista, LIMITE, manter=(destino, *core._copias_em_uso(raiz)))
    registro.log(f'Backup de emergência criado ({motivo}): {destino} ({info["arquivos"]} arquivos)')
    return next(b for b in _ler(base) if b.pasta == destino)


def garantir(saves, raiz, versao):
    """Faz as cópias que faltam. Devolve (feitas, erros)."""
    feitas, erros = [], []
    for save in saves:
        try:
            motivo = motivo_para_fazer(save, raiz, versao)
            if motivo and not core.jogo_aberto():
                feitas.append(criar(save, raiz, versao, motivo))
            elif motivo:
                erros.append(None)                     # o jogo está aberto: tento na próxima vez
        except Exception as erro:
            registro.log_erro('Backup de emergência', erro)
            erros.append(erro)
    return feitas, erros


@registro.medir('restaurar backup de emergência')
def restaurar(b, raiz):
    """Devolve o save inteiro. Guarda antes o save atual e devolve essa cópia (None se o save não existia)."""
    save = b.save()
    if os.path.isfile(save.arquivo):
        return core.restaurar_save_completo(save, b, raiz)
    if core.jogo_aberto():
        raise core.ErroSave(core.t('erro_jogo_aberto'))
    if os.path.lexists(save.pasta):
        raise core.ErroSave(core.t('rest_reserva_alterada'))      # pasta existe mas não é um save: não mexo
    core.Save.abrir(os.path.join(b.pasta_arquivos, core.NOME_ARQUIVO))
    marca = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    novo = f'{os.path.normpath(save.pasta)}.restaurando_tmp_{marca}'
    os.makedirs(os.path.dirname(novo), exist_ok=True)
    try:
        core._copiar_pasta(b.pasta_arquivos, novo)
        core.renomear(novo, save.pasta)
    except Exception:
        core._apagar_sem_erro(novo)
        raise
    core.registrar_historico(save, raiz, 'restaurar_save', origem=b.quando)
    return None
