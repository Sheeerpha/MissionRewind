"""Envio de sugestões e erros para o Sherpa (etapa 8 da 1.0).

Vai por um Formulário Google (as respostas caem numa planilha do Sherpa). Só é enviado o que a
pessoa escreveu, o tipo, a versão do programa e, SE ela marcar a caixinha, os últimos 5 logs (já mascarados:
sem nome de usuário, nome do PC nem conta). O contato é opcional.

Enquanto o formulário não estiver configurado (FORMULARIO vazio), o programa copia o texto e
abre a página de problemas do GitHub.

Como preencher (o Sherpa faz uma vez, quando criar o formulário):
- FORMULARIO = o pedaço entre /d/e/ e /viewform do link "Enviar" do formulário;
- CAMPOS = os números "entry.NNN" de cada pergunta (aparecem no "link pré-preenchido").
"""

from idiomas import t
import threading
import urllib.parse
import urllib.request

import registro

FORMULARIO = '1FAIpQLScsPc15ghgOaCAtE3uaLxD6faGrqJCCQ8W2Q6RmYiABbnlD9g'
CAMPOS = {'tipo': '1575285179', 'texto': '1137280769', 'contato': '707716746', 'versao': '1874056908',
          'log': '564877638'}
LIMITE_LOG = 45000   # os últimos 5 logs juntos (uma célula da planilha aceita até 50.000 letras)


def ligado():
    return bool(FORMULARIO and CAMPOS.get('texto'))


def url():
    return f'https://docs.google.com/forms/d/e/{FORMULARIO}/formResponse'


def montar(tipo, texto, contato='', versao='', log=''):
    """Campos do formulário (o texto e o log passam pela máscara de dados pessoais)."""
    valores = {'tipo': tipo, 'texto': registro.mascarar(texto or ''), 'contato': (contato or '').strip(),
               'versao': versao, 'log': registro.mascarar(log or '')[:LIMITE_LOG]}
    return {f'entry.{CAMPOS[k]}' if not str(CAMPOS[k]).startswith('entry.') else CAMPOS[k]: v
            for k, v in valores.items() if CAMPOS.get(k) and v}


def enviar(tipo, texto, contato='', versao='', log='', tempo_limite=15):
    """Envia; levanta erro se não deu."""
    if not ligado():
        raise RuntimeError(t('texto_envio_45'))
    dados = urllib.parse.urlencode(montar(tipo, texto, contato, versao, log)).encode('utf-8')
    pedido = urllib.request.Request(url(), data=dados, headers={
        'User-Agent': 'MissionRewind', 'Content-Type': 'application/x-www-form-urlencoded'})
    with urllib.request.urlopen(pedido, timeout=tempo_limite) as resposta:
        if resposta.status >= 400:
            raise RuntimeError(f'HTTP {resposta.status}')


class Envio:
    """Envia numa thread. A janela olha .pronto e .erro."""

    def __init__(self, *args, **kwargs):
        self.pronto = False
        self.erro = None
        threading.Thread(target=self._rodar, args=args, kwargs=kwargs, daemon=True).start()

    def _rodar(self, *args, **kwargs):
        try:
            enviar(*args, **kwargs)
        except Exception as e:
            self.erro = e
        self.pronto = True
