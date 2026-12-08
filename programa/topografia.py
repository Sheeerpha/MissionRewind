"""Fundo com curvas de nível (como um mapa topográfico), atrás da janela principal.

Mesmo desenho do tema do Grindômetro: quatro "morros", cada um com anéis ondulados;
um anel em cada cinco é mais grosso. As linhas são bem fracas: aparecem nas margens
e nos espaços entre os quadros (os quadros continuam opacos por cima).
"""
import math

from PIL import Image, ImageDraw

# Área de referência do desenho (os morros ficam em posições relativas a ela).
LARG, ALT = 1200, 800
MORROS = ((0.22, 0.30), (0.75, 0.62), (0.60, 0.15), (0.10, 0.85))
ANEIS = 9
PASSO_ANEL = 34
SEMENTE = 1
# Força da linha sobre o fundo (0 a 1): a mesma do Grindômetro.
ALFA = {'escuro': 0.07, 'claro': 0.09}
COR_LINHA = {'escuro': (160, 190, 165), 'claro': (70, 90, 70)}
SUPER = 2          # desenha maior e reduz: linhas lisas


def _rgb(cor):
    cor = cor.lstrip('#')
    return tuple(int(cor[i:i + 2], 16) for i in (0, 2, 4))


def misturar(fundo, tema):
    """Cor da linha já misturada com o fundo (o Tk não tem transparência)."""
    f, l, a = _rgb(fundo), COR_LINHA.get(tema, COR_LINHA['claro']), ALFA.get(tema, 0.09)
    return tuple(round(f[i] * (1 - a) + l[i] * a) for i in range(3))


def anel(cx, cy, raio, morro, semente=SEMENTE, pontos=64):
    """Um anel ondulado (mesma fórmula do Grindômetro), em coordenadas da área de referência."""
    saida = []
    for i in range(pontos + 1):
        t = i / pontos * math.pi * 2
        onda = 1 + 0.18 * math.sin(3 * t + semente + morro) + 0.1 * math.cos(5 * t + morro * 2 + semente)
        saida.append((cx + math.cos(t) * raio * onda * 1.35, cy + math.sin(t) * raio * onda))
    return saida


def _desenhar(d, largura, altura, cor, semente, s, aneis=ANEIS):
    escala = max(largura / LARG, altura / ALT) * s
    dx = (largura * s - LARG * escala) / 2
    dy = (altura * s - ALT * escala) / 2
    for m, (rx, ry) in enumerate(MORROS):
        for k in range(1, aneis + 1):
            pts = [(dx + x * escala, dy + y * escala)
                   for x, y in anel(LARG * rx, ALT * ry, k * PASSO_ANEL, m, semente)]
            grossura = max(1, round((1.6 if k % 5 == 0 else 0.8) * escala))
            d.line(pts, fill=cor, width=grossura, joint='curve')


def sobre(img, cor=(190, 235, 205), alfa=0.16, semente=4, aneis=7):
    """Põe curvas de nível por cima de uma imagem (a faixa escura do painel do mapa).
    Igual ao topo do Grindômetro: outra semente e menos anéis que o fundo."""
    largura, altura = img.size
    s = SUPER
    camada = Image.new('L', (largura * s, altura * s), 0)
    _desenhar(ImageDraw.Draw(camada), largura, altura, 255, semente, s, aneis)
    mascara = camada.resize((largura, altura), Image.LANCZOS).point(lambda v: round(v * alfa))
    base = img.convert('RGB')
    base.paste(Image.new('RGB', base.size, cor), (0, 0), mascara)
    return base


def imagem(largura, altura, fundo, tema, semente=SEMENTE):
    """Imagem do tamanho pedido: fundo liso + curvas de nível (cobre a área toda, como 'slice')."""
    largura, altura = max(1, int(largura)), max(1, int(altura))
    s = SUPER
    img = Image.new('RGB', (largura * s, altura * s), _rgb(fundo))
    d = ImageDraw.Draw(img)
    _desenhar(d, largura, altura, misturar(fundo, tema), semente, s)
    return img.resize((largura, altura), Image.LANCZOS)
