"""Os ícones do programa, desenhados aqui mesmo (sem depender dos emojis do Windows).

Cada ícone é desenhado grande e reduzido, para as bordas ficarem lisas. As cores vêm do tema,
então acompanham claro/escuro, contraste e daltonismo.

Nos textos, um símbolo no começo da frase (por exemplo "🔒 ") vira o ícone correspondente:
quem faz a troca é 'separar', usada pelos rótulos, botões, links e balões.
"""
import math
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

import registro
import temas

NOMES = ('escudo', 'mapa', 'relogio', 'backup', 'alerta', 'cadeado', 'ovo', 'engrenagem',
         'pasta', 'voltar', 'lupa', 'xicara', 'conversa', 'trofeu', 'muleta', 'lampada', 'tocar', 'sol', 'lua', 'vassoura')
ANIMADOS = ('ovo', 'voltar', 'alerta')

DO_SIMBOLO = {
    '🛡': 'escudo', '🗺': 'mapa', '⏳': 'relogio', '🕘': 'relogio', '💾': 'backup', '🗂': 'backup',
    '⚠': 'alerta', '⛔': 'alerta', '🔒': 'cadeado', '🔐': 'cadeado', '🥚': 'ovo', '⚙': 'engrenagem',
    '🔧': 'engrenagem', '📁': 'pasta', '📄': 'pasta', '↺': 'voltar', '🔄': 'voltar', '⏪': 'voltar', '↩': 'voltar',
    '🔎': 'lupa', '🔍': 'lupa', '👀': 'lupa', '☕': 'xicara', '💬': 'conversa', '📨': 'conversa',
    '🏆': 'trofeu', '🩼': 'muleta', '🦵': 'muleta', '💡': 'lampada', '🛟': 'escudo', '▶': 'tocar', '☀': 'sol', '☾': 'lua', '🧹': 'vassoura',
}
# cor de cada ícone quando ninguém pede outra
COR = {'alerta': 'aviso', 'ovo': 'aviso', 'trofeu': 'aviso', 'xicara': 'quente', 'voltar': 'voltar',
       'lampada': 'aviso', 'cadeado': 'fraco', 'engrenagem': 'fraco', 'pasta': 'fraco', 'lupa': 'fraco',
       'relogio': 'fraco', 'conversa': 'fraco', 'mapa': 'destaque', 'escudo': 'destaque',
       'backup': 'destaque', 'muleta': 'texto', 'tocar': 'erro', 'sol': 'aviso', 'lua': 'fraco', 'vassoura': 'fraco'}

_L = 128          # lado do desenho grande


def separar(texto):
    """('cadeado', 'Texto') quando o texto começa por um símbolo conhecido; senão (None, texto)."""
    if not isinstance(texto, str) or not texto:
        return None, texto
    limpo = texto.lstrip()
    nome = DO_SIMBOLO.get(limpo[0]) if limpo else None
    if nome is None:
        return None, texto
    return nome, limpo[1:].lstrip('️').lstrip()


def _desenhar(nome, cor, vazado):
    """Desenho 128x128. 'vazado' apaga (fica transparente), para detalhes internos."""
    im = Image.new('RGBA', (_L, _L), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, v, g = cor, vazado, 11          # g = grossura das linhas

    def linha(*p, w=g, cor=c):
        d.line(p, fill=cor, width=w, joint='curve')
        r = w / 2
        for x, y in (p[0], p[-1]):
            d.ellipse((x - r, y - r, x + r, y + r), fill=cor)

    if nome == 'escudo':
        d.polygon([(64, 8), (112, 26), (112, 62), (102, 92), (64, 120), (26, 92), (16, 62), (16, 26)], fill=c)
        linha((42, 64), (58, 80), (88, 46), cor=v, w=13)
    elif nome == 'mapa':
        d.polygon([(8, 28), (46, 14), (46, 100), (8, 114)], fill=c)
        d.polygon([(50, 14), (82, 28), (82, 114), (50, 100)], fill=c)
        d.polygon([(86, 28), (120, 14), (120, 100), (86, 114)], fill=c)
        linha((22, 88), (34, 70), cor=v, w=8)
        linha((60, 74), (72, 60), cor=v, w=8)
        linha((95, 42), (110, 60), cor=v, w=8)
        linha((110, 42), (95, 60), cor=v, w=8)
    elif nome == 'relogio':
        d.ellipse((10, 10, 118, 118), outline=c, width=g + 2)
        linha((64, 34), (64, 66), (86, 80))
    elif nome == 'backup':          # caixa de arquivo com seta para baixo
        d.rounded_rectangle((10, 62, 118, 118), 14, fill=c)
        d.rounded_rectangle((36, 62, 92, 82), 6, fill=v)
        linha((64, 10), (64, 60), w=13)
        linha((42, 42), (64, 64), (86, 42), w=13)
        d.ellipse((92, 96, 104, 108), fill=v)
    elif nome == 'alerta':
        d.polygon([(64, 10), (122, 114), (6, 114)], fill=c)
        d.line([(64, 10), (122, 114), (6, 114), (64, 10)], fill=c, width=8, joint='curve')
        linha((64, 46), (64, 78), cor=v, w=13)
        d.ellipse((56, 90, 72, 106), fill=v)
    elif nome == 'cadeado':
        d.arc((34, 8, 94, 88), 180, 360, fill=c, width=14)
        d.rectangle((34, 46, 47, 62), fill=c)
        d.rectangle((81, 46, 94, 62), fill=c)
        d.rounded_rectangle((18, 56, 110, 120), 14, fill=c)
        d.ellipse((54, 74, 74, 94), fill=v)
        linha((64, 88), (64, 104), cor=v, w=9)
    elif nome == 'ovo':
        pts = []
        for i in range(120):
            a = 2 * math.pi * i / 120
            y = math.sin(a)
            larg = 42 if y > 0 else 42 - 10 * abs(y)
            pts.append((64 + larg * math.cos(a), 70 + (46 if y > 0 else 60) * y))
        d.polygon(pts, fill=c)
        for x, y, r in ((48, 60, 8), (80, 52, 6), (76, 88, 9), (52, 96, 5)):
            d.ellipse((x - r, y - r, x + r, y + r), fill=v)
    elif nome == 'engrenagem':
        for i in range(8):
            a = math.pi * i / 4
            x, y = 64 + 48 * math.cos(a), 64 + 48 * math.sin(a)
            d.line((64, 64, x, y), fill=c, width=24)
            d.ellipse((x - 12, y - 12, x + 12, y + 12), fill=c)
        d.ellipse((24, 24, 104, 104), fill=c)
        d.ellipse((46, 46, 82, 82), fill=v)
    elif nome == 'pasta':
        d.rounded_rectangle((8, 22, 60, 60), 10, fill=c)
        d.rounded_rectangle((8, 36, 120, 108), 12, fill=c)
        linha((16, 56), (112, 56), cor=v, w=7)
    elif nome == 'voltar':
        d.arc((18, 18, 110, 110), 300, 220, fill=c, width=15)
        d.polygon([(6, 18), (62, 22), (24, 64)], fill=c)
    elif nome == 'lupa':
        d.ellipse((12, 12, 86, 86), outline=c, width=14)
        linha((78, 78), (112, 112), w=18)
    elif nome == 'xicara':
        d.rounded_rectangle((18, 50, 90, 112), 18, fill=c)
        d.rectangle((18, 50, 90, 70), fill=c)
        d.arc((74, 56, 118, 98), 270, 90, fill=c, width=11)
        for x in (36, 60):
            linha((x, 38), (x + 8, 28), (x, 18), (x + 6, 8), w=7)
        linha((12, 120), (98, 120), w=8)
    elif nome == 'conversa':
        d.rounded_rectangle((8, 14, 120, 92), 22, fill=c)
        d.polygon([(28, 84), (28, 120), (66, 88)], fill=c)
        for x in (40, 64, 88):
            d.ellipse((x - 7, 46, x + 7, 60), fill=v)
    elif nome == 'trofeu':
        d.arc((6, 18, 52, 68), 90, 270, fill=c, width=10)
        d.arc((76, 18, 122, 68), 270, 90, fill=c, width=10)
        d.rounded_rectangle((28, 8, 100, 74), 28, fill=c)
        d.rectangle((28, 8, 100, 36), fill=c)
        d.rectangle((57, 70, 71, 98), fill=c)
        d.rounded_rectangle((34, 96, 94, 120), 6, fill=c)
    elif nome == 'muleta':          # apoio acolchoado, duas hastes, punho no meio e ponta de borracha
        d.rounded_rectangle((32, 2, 96, 19), 8, fill=c)
        linha((40, 14), (54, 72), (64, 84), w=9)
        linha((88, 14), (74, 72), (64, 84), w=9)
        linha((46, 44), (82, 44), w=12)
        linha((64, 80), (64, 116), w=10)
        d.rounded_rectangle((54, 110, 74, 127), 5, fill=c)
    elif nome == 'lampada':
        d.ellipse((24, 6, 104, 86), fill=c)
        d.polygon([(38, 72), (90, 72), (82, 98), (46, 98)], fill=c)
        d.rounded_rectangle((46, 100, 82, 109), 4, fill=c)
        d.rounded_rectangle((52, 113, 76, 122), 4, fill=c)
        linha((52, 48), (64, 60), (76, 48), cor=v, w=7)
        linha((64, 60), (64, 90), cor=v, w=7)
    elif nome == 'tocar':
        d.rounded_rectangle((4, 20, 124, 108), 26, fill=c)
        d.polygon([(50, 42), (50, 86), (88, 64)], fill=v)
    elif nome == 'sol':
        d.ellipse((38, 38, 90, 90), fill=c)
        for i in range(8):
            a = math.pi * i / 4
            linha((64 + 40 * math.cos(a), 64 + 40 * math.sin(a)), (64 + 54 * math.cos(a), 64 + 54 * math.sin(a)), w=10)
    elif nome == 'lua':
        d.ellipse((16, 14, 116, 114), fill=c)
        d.ellipse((48, 2, 128, 88), fill=v)
    elif nome == 'vassoura':
        linha((112, 12), (70, 60), w=12)
        d.polygon([(54, 48), (82, 74), (48, 122), (6, 84)], fill=c)
        linha((60, 58), (76, 72), cor=v, w=6)
        linha((44, 78), (26, 98), cor=v, w=6)
        linha((58, 88), (42, 108), cor=v, w=6)
    return im


def _cor(nome, cor):
    cor = cor or COR.get(nome, 'texto')
    return cor if cor.startswith('#') else temas.cor(cor)


def imagem_pil(nome, tam, cor=None, giro=0, escala=1.0):
    im = _desenhar(nome, _cor(nome, cor), (0, 0, 0, 0))
    if escala != 1.0:
        lado = max(8, round(_L * escala))
        menor = im.resize((lado, lado), Image.LANCZOS)
        im = Image.new('RGBA', (_L, _L), (0, 0, 0, 0))
        im.paste(menor, ((_L - lado) // 2, (_L - lado) // 2))
    if giro:
        im = im.rotate(giro, Image.BICUBIC, center=(64, 110) if nome == 'ovo' else (64, 64))
    return im.resize((tam, tam), Image.LANCZOS)


def imagem(widget, nome, tam=None, cor=None, giro=0, escala=1.0, espaco=0):
    """Imagem do Tk, guardada na janela principal (uma por cor/tamanho). 'espaco' sobra à direita."""
    tam = tam or temas.px(16)
    raiz = widget._root()
    cache = raiz.__dict__.setdefault('_cache_icones', {})
    chave = (nome, tam, _cor(nome, cor), giro, escala, espaco)
    if chave not in cache:
        im = imagem_pil(nome, tam, cor, giro, escala)
        if espaco:
            larga = Image.new('RGBA', (tam + espaco, tam), (0, 0, 0, 0))
            larga.paste(im, (0, 0))
            im = larga
        cache[chave] = ImageTk.PhotoImage(im, master=raiz)
    return cache[chave]


def vestir(widget, texto, cor=None, tam=None):
    """Põe o texto no widget; se começar por um símbolo conhecido, ele vira ícone à esquerda."""
    nome, limpo = separar(texto)
    if nome is None:
        try:
            widget.tk.call(widget._w, 'configure', '-text', texto, '-image', '')
        except tk.TclError:
            widget.tk.call(widget._w, 'configure', '-text', texto)
        return None
    img = imagem(widget, nome, tam or temas.px(16), cor, espaco=temas.px(6) if limpo else 0)
    widget.tk.call(widget._w, 'configure', '-text', limpo, '-image', str(img),
                   '-compound', 'left')
    return nome


class _ComIcone:
    """Mistura para widgets de texto: cada texto novo passa por 'vestir'."""
    cor_do_icone = None
    tam_do_icone = None

    def configure(self, cnf=None, **op):
        if cnf:
            op = {**cnf, **op}
            cnf = None
        texto = op.pop('text', None)
        if not op and texto is None:
            return super().configure()
        r = super().configure(**op) if op else None
        if texto is not None:
            self.texto_original = texto
            vestir(self, texto, self.cor_do_icone, self.tam_do_icone)
        return r

    config = configure

    def cget(self, chave):
        if chave == 'text' and getattr(self, 'texto_original', None) is not None:
            return self.texto_original
        return super().cget(chave)


class Rotulo(_ComIcone, tk.Label):
    def __init__(self, pai, text='', cor_do_icone=None, tam_do_icone=None, **op):
        super().__init__(pai, **op)
        self.cor_do_icone, self.tam_do_icone = cor_do_icone, tam_do_icone
        if text or not op.get('image'):
            self.configure(text=text)


class Botao(_ComIcone, ttk.Button):
    """ttk.Button com ícone. Nos botões coloridos, o ícone fica da cor do texto do botão."""

    def __init__(self, pai=None, text='', **op):
        super().__init__(pai, **op)
        self._cor_pelo_estilo()
        self.configure(text=text)
        if op.get('command'):
            self.configure(command=op['command'])

    def _cor_pelo_estilo(self):
        estilo = str(super().cget('style')) or 'TButton'
        try:
            cor = ttk.Style(self).lookup(estilo, 'foreground')
        except tk.TclError:
            cor = ''
        self.cor_do_icone = str(cor) if str(cor).startswith('#') else None

    def configure(self, cnf=None, **op):
        if cnf:
            op = {**cnf, **op}
        comando = op.get('command')
        if callable(comando):                # cada clique fica no log (mouse ou teclado)
            op['command'] = lambda: (registro.clique(self.cget('text')), comando())[1]
        r = super().configure(**op)
        if 'style' in op and 'text' not in op and getattr(self, 'texto_original', None):
            self._cor_pelo_estilo()
            vestir(self, self.texto_original, self.cor_do_icone)
        return r

    config = configure


class Icone(tk.Label):
    """Ícone solto. Os três animados (ovo, voltar e alerta) se mexem ao aparecer."""

    def __init__(self, pai, nome, tam=None, cor=None, fundo=None, animar=False):
        self.nome, self.tam, self.cor_icone = nome, tam or temas.px(20), cor
        super().__init__(pai, image=imagem(pai, nome, self.tam, cor), bg=fundo or temas.cor('fundo'), bd=0)
        if animar and nome in ANIMADOS and not temas.menos_animacoes():
            self._passo(0)

    QUADROS = 24

    def _passo(self, i):
        try:
            if not self.winfo_exists():
                return
            if i >= self.QUADROS * 2:
                self.configure(image=imagem(self, self.nome, self.tam, self.cor_icone))
                return
            fase = math.sin(2 * math.pi * i / self.QUADROS * 1.5)
            giro, escala = 0, 1.0
            if self.nome == 'ovo':
                giro = round(fase * 14)
            elif self.nome == 'voltar':
                giro = (i * 360 // self.QUADROS) % 360
            else:
                escala = round(0.9 + 0.1 * abs(fase), 2)
            self.configure(image=imagem(self, self.nome, self.tam, self.cor_icone, giro, escala))
            self._root().after(45, lambda: self._passo(i + 1))
        except tk.TclError:
            pass
