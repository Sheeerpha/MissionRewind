"""Recado do Sherpa: um arquivo pequeno no GitHub, que o programa lê ao abrir e entrega uma vez.

Arquivo recado.json (na raiz do repositório):
    {"id": "2026-12-10", "data": "2026-12-10", "pt": "...", "en": "...", "es": "..."}
- vale por DIAS dias a partir da data; só existe um recado por vez (o mais novo);
- sem internet, com o arquivo errado ou ausente: nada acontece;
- nada da pessoa é enviado; é só uma leitura.
Para testar no PC: COTW_RECADO_ARQUIVO = caminho de um arquivo recado.json.
"""

import datetime
import json
import os
import threading
import urllib.request
from dataclasses import dataclass

import idiomas
import registro

ENDERECO = 'https://raw.githubusercontent.com/Sheeerpha/MissionRewind/main/recado.json'
DIAS = 14
LIMITE = 20_000          # bytes do arquivo
LIMITE_TEXTO = 2_000     # letras do recado


@dataclass
class Recado:
    id: str
    data: datetime.date
    textos: dict

    def texto(self):
        return self.textos.get(idiomas.atual()) or self.textos['pt']

    def valido(self, hoje=None):
        hoje = hoje or datetime.date.today()
        return datetime.timedelta(0) <= hoje - self.data <= datetime.timedelta(days=DIAS)


def de_dados(dados):
    """Recado a partir do conteúdo do arquivo (None se não servir)."""
    try:
        if not isinstance(dados, dict):
            return None
        textos = {k: str(dados[k]).strip()[:LIMITE_TEXTO] for k in ('pt', 'en', 'es') if str(dados.get(k) or '').strip()}
        ident = str(dados.get('id') or '').strip()[:40]
        data = datetime.date.fromisoformat(str(dados.get('data')))
        return Recado(ident, data, textos) if ident and 'pt' in textos else None
    except (ValueError, TypeError):
        return None


def ler():
    arquivo = os.environ.get('COTW_RECADO_ARQUIVO')
    if arquivo:
        with open(arquivo, encoding='utf-8') as f:
            return de_dados(json.loads(f.read(LIMITE)))
    pedido = urllib.request.Request(ENDERECO, headers={'User-Agent': 'MissionRewind', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(pedido, timeout=8) as resposta:
        return de_dados(json.loads(resposta.read(LIMITE).decode('utf-8')))


def para_entregar(recado, hoje=None):
    """O recado que ainda não foi entregue neste PC e está dentro do prazo (ou None)."""
    if recado is None or not recado.valido(hoje) or idiomas.ler_config().get('recado_entregue') == recado.id:
        return None
    return recado


def anotar_entregue(recado):
    idiomas.salvar_config(recado_entregue=recado.id, recado_ultimo={
        'id': recado.id, 'data': recado.data.isoformat(), **recado.textos})


def ultimo():
    """O último recado entregue, para rever em Configurações."""
    return de_dados(idiomas.ler_config().get('recado_ultimo'))


class Consulta:
    """Lê numa thread. A janela olha .pronto e .resultado."""

    def __init__(self):
        self.pronto, self.resultado = False, None
        threading.Thread(target=self._rodar, daemon=True).start()

    def _rodar(self):
        try:
            self.resultado = ler()
        except Exception as erro:
            registro.log(f'Recado do Sherpa não lido: {type(erro).__name__}')
        self.pronto = True
