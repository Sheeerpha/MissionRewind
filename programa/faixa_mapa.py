r"""Faixa do topo do painel do mapa: foto do mapa tirada pelo Sheeerpha no jogo, escurecida
da esquerda para a direita para o texto branco ficar legível, com o brasão do mapa à direita.

As imagens ficam em mapas\mapa_<chave>.jpg (1600x600) e mapas\brasao_<chave>.png (branco,
fundo transparente), geradas a partir de imagensmapas\ (fotos 2560x1440 e brasões 512x512).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageTk

import topografia

# Cor de cada mapa (quadradinho da lista e fundo quando não há imagem)
CORES = {0: '#6e9a55', 1: '#3f7a6a', 2: '#566a6e', 3: '#c98f48', 4: '#9a7b4c', 6: '#7d9bb3', 8: '#b59a5a',
         9: '#8a8f6a', 10: '#3e7f5c', 11: '#c08a52', 12: '#6f8f4e', 13: '#2c5468', 14: '#a0623f', 16: '#4b9a7e',
         17: '#8e8ca8', 18: '#7a9a6a', 19: '#9aa4ae', 20: '#6e7f62', 21: '#7f9a52',
          22: '#a8553a'}
COR_PADRAO = '#5f7f70'

_originais = {}


def _pasta():
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, 'mapas')


def cor(chave):
    return CORES.get(chave, COR_PADRAO)


def _abrir(nome):
    if nome not in _originais:
        try:
            _originais[nome] = Image.open(os.path.join(_pasta(), nome)).convert('RGB')
        except OSError:
            _originais[nome] = None
    return _originais[nome]


def _original(chave):
    return _abrir(f'mapa_{chave}.jpg')


_brasoes = {}


def _brasao(chave):
    """Brasão do mapa (branco, com transparência)."""
    if chave not in _brasoes:
        try:
            _brasoes[chave] = Image.open(os.path.join(_pasta(), f'brasao_{chave}.png')).convert('RGBA')
        except OSError:
            _brasoes[chave] = None
    return _brasoes[chave]


def _tamanho_brasao(b, altura):
    # mesma proporção do original: cabe em 72% da altura e, se for largo, em 125% da altura de largura
    escala = min(altura * 0.72 / b.height, altura * 1.25 / b.width)
    return max(1, round(b.width * escala)), max(1, round(b.height * escala))


def largura_da_foto(chave, altura):
    """Quanto da direita da faixa o brasão ocupa (para o texto não passar por cima)."""
    b = _brasao(chave) if chave is not None else None
    if b is None:
        return 0
    return _tamanho_brasao(b, altura)[0] + round(altura * 0.26)


def _cobrir(img, largura, altura):
    """Redimensiona cobrindo a área toda (corta o que sobrar, centralizado)."""
    w, h = img.size
    escala = max(largura / w, altura / h)
    nova = img.resize((max(1, round(w * escala)), max(1, round(h * escala))), Image.LANCZOS)
    x = (nova.width - largura) // 2
    y = (nova.height - altura) // 2
    return nova.crop((x, y, x + largura, y + altura))


def _rgb(cor_hex):
    cor_hex = cor_hex.lstrip('#')
    return tuple(int(cor_hex[i:i + 2], 16) for i in (0, 2, 4))


def _lista(chaves):
    """Aceita uma chave, None ou uma lista de chaves; devolve a lista (sem None)."""
    if chaves is None:
        return []
    if isinstance(chaves, (list, tuple)):
        return [k for k in chaves if k is not None]
    return [chaves]


def area_do_texto(chaves, largura, altura):
    """Largura livre para o texto na esquerda da faixa."""
    ks = _lista(chaves)
    if len(ks) > 1:
        return round(largura * 0.40)
    foto = largura_da_foto(ks[0], altura) if ks else 0
    return largura - (foto if foto < largura * 0.5 else 0)


def _grade(n, largura, altura):
    """Linhas e colunas para n mapas na área dos mapas: o arranjo que deixa o brasão maior."""
    melhor = None
    for lin in range(1, min(n, 4) + 1):
        col = -(-n // lin)
        lado = min(largura / col * 0.78, altura / lin * 0.74)
        nota = lado - (col * lin - n) * 2
        if melhor is None or nota > melhor[0]:
            melhor = (nota, lin, col)
    return melhor[1], melhor[2]


def celulas(chaves, largura, altura):
    """Uma célula por mapa: (chave, x, y, w, h, primeira, ultima, topo, base).

    Com 1 mapa, a célula é a faixa inteira. Com mais, a esquerda (40%) fica para o texto e a área
    dos mapas é dividida em partes iguais; se não couber lado a lado, também em linhas."""
    ks = _lista(chaves)
    n = len(ks)
    if n <= 1:
        return [(k, 0, 0, largura, altura, True, True, True, True) for k in ks]
    texto = largura * 0.40
    area = largura - texto
    lin, col = _grade(n, area, altura)
    ch = altura / lin
    saida = []
    for i, k in enumerate(ks):
        li = i // col
        na_linha = n - col * (lin - 1) if li == lin - 1 else col     # a última linha pode ter menos
        cw = area / na_linha
        ci = i - li * col
        saida.append((k, texto + ci * cw, li * ch, cw, ch, ci == 0, ci == na_linha - 1, li == 0, li == lin - 1))
    return saida


def caixa_do_brasao(celula, n, altura):
    """(x, y, w, h) do brasão dentro da célula: inteiro, centralizado e sem esticar."""
    k, x, y, w, h = celula[:5]
    b = _brasao(k)
    if b is None:
        return None
    if n == 1:
        bw, bh = _tamanho_brasao(b, altura)
        return (round(x + w - bw - altura * 0.13), round(y + (h - bh) / 2), bw, bh)
    escala = min(h * 0.74 / b.height, w * 0.78 / b.width)
    bw, bh = max(1, int(b.width * escala)), max(1, int(b.height * escala))
    return (round(x + (w - bw) / 2), round(y + (h - bh) / 2), bw, bh)


def _degrade(comprimento, emenda, cheio_no_inicio, cheio_no_fim):
    """Máscara 1D: some (fade) nas emendas e fica cheia no meio."""
    valores = []
    for i in range(comprimento):
        v = 255
        if not cheio_no_inicio and i < emenda:
            v = round(255 * i / max(1, emenda))
        if not cheio_no_fim and i > comprimento - emenda:
            v = min(v, round(255 * (comprimento - i) / max(1, emenda)))
        valores.append(v)
    linha = Image.new('L', (max(1, comprimento), 1))
    linha.putdata(valores)
    return linha


def _foto_na_celula(img, celula, largura, altura):
    """Recorte da foto que cobre a área da célula (com as emendas), centrado no brasão, e a máscara."""
    from PIL import ImageChops
    k, x, y, w, h, primeira, ultima, topo, base = celula
    eh = min(w * 0.35, altura * 0.5)
    ev = min(h * 0.35, altura * 0.25)
    x0 = 0 if primeira else int(x - eh / 2)
    x1 = largura if ultima else int(round(x + w + eh / 2))
    y0 = 0 if topo else int(y - ev / 2)
    y1 = altura if base else int(round(y + h + ev / 2))
    cx, cy = x + w / 2, y + h / 2
    # a foto cobre a área INTEIRA (inclusive embaixo do texto): nunca sobra canto vazio
    esc = max(2 * max(cx - x0, x1 - cx) / img.width, 2 * max(cy - y0, y1 - cy) / img.height)
    esq, top = cx - img.width * esc / 2, cy - img.height * esc / 2
    caixa = (max(0.0, (x0 - esq) / esc), max(0.0, (y0 - top) / esc),
             min(float(img.width), (x1 - esq) / esc), min(float(img.height), (y1 - top) / esc))
    tam = (x1 - x0, y1 - y0)
    pedaco = img.resize(tam, Image.LANCZOS, box=caixa)
    mascara = _degrade(tam[0], round(eh), primeira, ultima).resize(tam)
    if not (topo and base):
        vertical = _degrade(tam[1], round(ev), topo, base).rotate(-90, expand=True)   # de cima para baixo
        mascara = ImageChops.multiply(mascara, vertical.resize(tam))
    return pedaco, mascara, (x0, y0)


def _escurecer(img, varios):
    largura, altura = img.size
    valores = []
    for x in range(largura):
        f = x / max(1, largura - 1)
        if varios:      # esquerda escura (texto), meio claro, direita um pouco escura (brasões)
            alfa = 0.72 - 0.42 * f / 0.38 if f < 0.38 else 0.30 + 0.10 * (f - 0.38) / 0.62
        elif f < 0.6:
            alfa = 0.70 - 0.50 * f / 0.6
        else:
            alfa = 0.20 + 0.22 * (f - 0.6) / 0.4
        valores.append(round(255 * alfa))
    sombra = Image.new('L', (largura, 1))
    sombra.putdata(valores)
    sombra = sombra.resize((largura, altura))
    return Image.composite(Image.new('RGB', (largura, altura), (0, 0, 0)), img, sombra)


def _por_brasao(img, b, caixa, altura):
    from PIL import ImageFilter
    x, y, bw, bh = caixa
    br = b.resize((bw, bh), Image.LANCZOS)
    # sombra suave atrás do brasão, para ele aparecer em fotos claras
    sombra_b = Image.new('RGBA', br.size, (0, 0, 0, 0))
    sombra_b.putalpha(br.getchannel('A').point(lambda v: v * 0.55))
    pad = max(2, round(min(altura * 0.06, bh * 0.1)))
    camada = Image.new('RGBA', (bw + pad * 2, bh + pad * 2), (0, 0, 0, 0))
    camada.paste(sombra_b, (pad, pad))
    camada = camada.filter(ImageFilter.GaussianBlur(pad / 2))
    img.alpha_composite(camada, (x - pad, y - pad + 1))
    img.alpha_composite(_opacidade(br, 0.92), (x, y))


def montar(chaves, largura, altura, escurecer=True, curvas=True):
    """Imagem (PIL) da faixa: 1 mapa, vários mapas em grade, ou degradê neutro (nenhum).
    Sem mapa, o degradê ganha curvas de nível (curvas=False tira, ex.: alto contraste)."""
    largura, altura = max(1, int(largura)), max(1, int(altura))
    ks = _lista(chaves)
    fotos = [_original(k) for k in ks]
    if not ks or any(f is None for f in fotos):
        chave = ks[0] if ks else None
        a, b = _rgb(cor(chave) if chave is not None else COR_PADRAO), (30, 40, 38)
        img = Image.new('RGB', (largura, altura))
        d = ImageDraw.Draw(img)
        for x in range(largura):
            f = x / max(1, largura - 1)
            d.line([(x, 0), (x, altura)], fill=tuple(round(a[i] + (b[i] - a[i]) * f) for i in range(3)))
        if not ks:
            img = _escurecer(img, False) if escurecer else img
            return topografia.sobre(img) if curvas else img
    elif len(ks) == 1:
        img = _cobrir(fotos[0], largura, altura)
    else:
        img = Image.new('RGB', (largura, altura), (0, 0, 0))
        for cel, foto in zip(celulas(ks, largura, altura), fotos):
            pedaco, mascara, pos = _foto_na_celula(foto, cel, largura, altura)
            img.paste(pedaco, pos, mascara)
    if escurecer:
        img = _escurecer(img, len(ks) > 1)
    img = img.convert('RGBA')
    for cel in celulas(ks, largura, altura):
        b = _brasao(cel[0])
        if b is None:
            continue
        if len(ks) == 1 and largura_da_foto(cel[0], altura) >= largura * 0.5:
            continue      # faixa estreita demais: só a foto
        _por_brasao(img, b, caixa_do_brasao(cel, len(ks), altura), altura)
    return img.convert('RGB')


def imagem(chaves, largura, altura, escurecer=True, mestre=None):
    """PhotoImage da faixa (aceita uma chave, None ou uma lista de chaves)."""
    return ImageTk.PhotoImage(montar(chaves, largura, altura, escurecer), master=mestre)


def _opacidade(img, fator):
    r, g, b, a = img.split()
    return Image.merge('RGBA', (r, g, b, a.point(lambda v: round(v * fator))))


# ------------------------------------------------------------------ brilho
DURACAO_BRILHO = 7000              # ms para atravessar a faixa
INTERVALO_BRILHO = (10000, 18000)  # ms entre um brilho e outro (sorteado)
COR_BRILHO = (255, 245, 220)


class Brilho:
    """Faixa de luz que atravessa a imagem da direita para a esquerda, com rastro "fantasma"
    (ecos mais fracos e um brilho longo que vai sumindo, atrás dela)."""

    def __init__(self, largura, altura):
        self.largura, self.altura = largura, altura
        self.larg = altura * 0.9
        self.rastro = largura * 0.55
        n = int(self.larg * 4 + self.rastro) + 2
        perfil = [0.0] * n

        def faixa(fim, larg, forca):
            # faixa de [fim - larg, fim], mais forte a 55% dela
            for i in range(int(fim - larg), int(fim) + 1):
                if 0 <= i < n:
                    f = (i - (fim - larg)) / larg
                    v = f / 0.55 if f < 0.55 else (1 - f) / 0.45
                    perfil[i] += max(0.0, v) * forca
        base = self.larg              # onde fica o x da faixa principal dentro do perfil
        faixa(base, self.larg, 0.20)
        for i in range(1, 4):         # ecos fracos que ficam para trás
            faixa(base + i * self.larg * 0.9, self.larg * 0.6, 0.20 * 0.45 / i)
        for i in range(int(base), min(n, int(base + self.rastro))):
            perfil[i] += 0.10 * (1 - (i - base) / self.rastro)
        linha = Image.new('L', (n, 1))
        linha.putdata([min(255, round(255 * v)) for v in perfil])
        self.tira = linha.resize((n, altura))
        self.luz = Image.new('RGB', (largura, altura), COR_BRILHO)

    def aplicar(self, base, progresso):
        """Imagem com o brilho na posição `progresso` (0 = entra pela direita, 1 = saiu pela esquerda)."""
        W, H = self.largura, self.altura
        x = W + self.larg - progresso * (W + self.larg + self.rastro + H)
        # inclinado: em cima a faixa fica mais à direita que embaixo
        mascara = self.tira.transform((W, H), Image.AFFINE, (1, 0.7, self.larg - x - 0.35 * H, 0, 1, 0),
                                      resample=Image.BILINEAR, fillcolor=0)
        return Image.composite(self.luz, base, mascara)
