"""Tema claro e tema escuro da janela (visual minimalista).

Tons neutros + UMA cor de destaque (verde) para "o que fazer agora" e um tom
quente (laranja) só para "Apoiar o projeto".

O tema inicial é o mesmo do Windows (Configurações > Personalização > Cores),
ou o que o usuário escolheu no topo da janela (fica salvo junto com o idioma).
"""
import ctypes
import tkinter as tk
from tkinter import ttk

import idiomas

TEMAS = ('claro', 'escuro')
FONTE_PADRAO = 'Segoe UI'
FONTE = FONTE_PADRAO
# Estilos (Configurações > Aparência): o mesmo layout, com cores e fontes próprias, cada um em claro
# e escuro. As fontes vão junto com o programa, na pasta "fontes" (licença SIL OFL); se não
# carregarem, o programa usa a Segoe UI do Windows.
ESTILOS = ('prancheta', 'minimalista')   # 1.0: Padrão ("prancheta") e Minimalista; Lodge/Rewind/Diário saíram
FONTES_DO_ESTILO = {
    'prancheta': {'claro': 'Nunito', 'escuro': 'Manrope'},
    'minimalista': {'claro': 'Lato Light', 'escuro': 'Lato Light'},   # letra fina (nome que o Windows registra)
    'lodge': {'claro': 'Outfit', 'escuro': 'Outfit'},
    'rewind': {'claro': 'Space Grotesk', 'escuro': 'Space Grotesk'},
    'diario': {'claro': 'Literata 12pt', 'escuro': 'Literata 12pt'},   # nome com que o Windows registra a Literata
}
FONTES_DO_TEMA = FONTES_DO_ESTILO['prancheta']   # nome antigo
_estilo = 'prancheta'
_fontes_carregadas = False


def _pasta_fontes():
    import os
    import sys
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, 'fontes')


def carregar_fontes():
    """Registra as fontes da pasta "fontes" só para este programa (não instala nada no Windows)."""
    global _fontes_carregadas
    if _fontes_carregadas:
        return
    _fontes_carregadas = True
    import os
    pasta = _pasta_fontes()
    if not os.path.isdir(pasta):
        return
    FR_PRIVATE = 0x10
    for nome in os.listdir(pasta):
        if nome.lower().endswith(('.ttf', '.otf')):
            try:
                ctypes.windll.gdi32.AddFontResourceExW(os.path.join(pasta, nome), FR_PRIVATE, 0)
            except Exception:
                pass


def escolher_fonte(raiz):
    """Fonte do tema atual, se ela estiver disponível; senão, a Segoe UI."""
    global FONTE
    from tkinter import font as tkfont
    carregar_fontes()
    desejada = (FONTE_PADRAO if ACESSIBILIDADE['fonte_simples']
                else FONTES_DO_ESTILO.get(_estilo, FONTES_DO_TEMA).get(_atual, FONTE_PADRAO))
    try:
        familias = {f.lower() for f in tkfont.families(raiz)}
    except tk.TclError:
        familias = set()
    FONTE = desejada if desejada.lower() in familias else FONTE_PADRAO

CORES = {
    # Estilo "Prancheta" (1.0): papel claro e quente / grafite esverdeado no escuro
    'claro': {
        'fundo': '#f7f6f2', 'sup': '#ffffff', 'sup2': '#f1efe9', 'borda': '#e6e3db',
        'texto': '#1f211e', 'fraco': '#5c6159', 'fraquinho': '#868a80',
        'destaque': '#2f7d5b', 'destaque_suave': '#e5f1ea', 'destaque_texto': '#ffffff',
        'destaque_hover': '#286b4e',
        'aviso': '#a15c07', 'aviso_suave': '#fdf3e2', 'aviso_borda': '#ecd2a8',
        'erro': '#b42318', 'erro_suave': '#fdecea',
        'trilho': '#e2dfd6',
        'quente': '#c2620a', 'quente_suave': '#fdf1e3', 'quente_borda': '#f3d3ad', 'quente_hover': '#a9550a',
        'hover': '#f1efe9', 'selecao': '#e5f1ea',
        'diferente_fundo': '#fdf3e2',
        'voltar': '#d9711c', 'voltar_hover': '#bf6317', 'voltar_suave': '#fbeadb',
    },
    'escuro': {
        'fundo': '#121413', 'sup': '#191c1a', 'sup2': '#1f2321', 'borda': '#2a2f2c',
        'texto': '#e9ece9', 'fraco': '#aab2ac', 'fraquinho': '#7f8882',
        'destaque': '#5cbf8c', 'destaque_suave': '#1a2b22', 'destaque_texto': '#0d1a13',
        'destaque_hover': '#6fcc9b',
        'aviso': '#e0a84a', 'aviso_suave': '#2a2215', 'aviso_borda': '#4d3b1c',
        'erro': '#ff8a80', 'erro_suave': '#2d1a19',
        'trilho': '#2d322f',
        'quente': '#f0a050', 'quente_suave': '#2b2016', 'quente_borda': '#5a3d1f', 'quente_hover': '#f5b26f',
        'hover': '#1f2321', 'selecao': '#1a2b22',
        'diferente_fundo': '#3a2f17',
        'voltar': '#ee9145', 'voltar_hover': '#f3a463', 'voltar_suave': '#2e2117',
    },
}
_BASE = {nome: dict(cores) for nome, cores in CORES.items()}

# Cores principais de cada estilo; os tons suaves e de "passar o mouse" saem delas (_cores_do_estilo).
# Textos e botões conferidos com contraste WCAG >= 4.5 no fundo (teste `estilos_tem_contraste_bom`).
PALETAS_ESTILO = {
    'minimalista': {   # limpo: branco/cinza e quase preto, um verde discreto como única cor
        'claro': {'fundo': '#fafafa', 'sup': '#ffffff', 'sup2': '#f2f2f2', 'borda': '#ebebeb',
                  'texto': '#151515', 'fraco': '#5b5b5b', 'fraquinho': '#8f8f8f', 'trilho': '#e6e6e6',
                  'destaque': '#2b6650', 'destaque_texto': '#ffffff', 'voltar': '#b0601c',
                  'quente': '#9a5512', 'aviso': '#8a5408', 'erro': '#b42318'},
        'escuro': {'fundo': '#0f0f0f', 'sup': '#161616', 'sup2': '#1d1d1d', 'borda': '#262626',
                   'texto': '#eeeeee', 'fraco': '#a6a6a6', 'fraquinho': '#6e6e6e', 'trilho': '#2a2a2a',
                   'destaque': '#7cc4a4', 'destaque_texto': '#0b1510', 'voltar': '#e39a5c',
                   'quente': '#d9a766', 'aviso': '#e0b057', 'erro': '#ff8a80'},
    },
    'lodge': {   # cabana de caça: creme e latão / quase preto com latão
        'claro': {'fundo': '#f3efe6', 'sup': '#fffcf6', 'sup2': '#ece6d8', 'borda': '#ddd3bf',
                  'texto': '#211d16', 'fraco': '#6e6555', 'fraquinho': '#a79e8c', 'trilho': '#e1d9c8',
                  'destaque': '#376f51', 'destaque_texto': '#ffffff', 'voltar': '#a3530f',
                  'quente': '#835a14', 'aviso': '#955705', 'erro': '#b42318'},
        'escuro': {'fundo': '#0d0f0e', 'sup': '#161a18', 'sup2': '#1c211e', 'borda': '#2a2f2b',
                   'texto': '#efece4', 'fraco': '#a39b8b', 'fraquinho': '#5f5a50', 'trilho': '#2b302c',
                   'destaque': '#5aa982', 'destaque_texto': '#0b1510', 'voltar': '#e39448',
                   'quente': '#d0ab62', 'aviso': '#e0b057', 'erro': '#ff8a80'},
    },
    'rewind': {   # linha do tempo: cinza frio e verde vivo
        'claro': {'fundo': '#f2f4f3', 'sup': '#ffffff', 'sup2': '#e8ecea', 'borda': '#d8dedb',
                  'texto': '#141917', 'fraco': '#5c6862', 'fraquinho': '#9aa59f', 'trilho': '#dbe1de',
                  'destaque': '#1c724d', 'destaque_texto': '#ffffff', 'voltar': '#a84f14',
                  'quente': '#9a4f0a', 'aviso': '#955705', 'erro': '#b42318'},
        'escuro': {'fundo': '#0f1211', 'sup': '#1a201d', 'sup2': '#202824', 'borda': '#2a332f',
                   'texto': '#ecefe9', 'fraco': '#93a097', 'fraquinho': '#5a655f', 'trilho': '#2a332f',
                   'destaque': '#4fae7f', 'destaque_texto': '#0b1a12', 'voltar': '#e08b3e',
                   'quente': '#c9a45c', 'aviso': '#e0a84a', 'erro': '#ff8a80'},
    },
    'diario': {   # diário de campo: papel e tinta / couro escuro
        'claro': {'fundo': '#efe8da', 'sup': '#f8f3e8', 'sup2': '#e9dfcb', 'borda': '#d8cdb6',
                  'texto': '#2a2419', 'fraco': '#6c604c', 'fraquinho': '#a8997e', 'trilho': '#ddd1b9',
                  'destaque': '#3d6b4f', 'destaque_texto': '#ffffff', 'voltar': '#a84f25',
                  'quente': '#9a4c1c', 'aviso': '#865307', 'erro': '#a8321f'},
        'escuro': {'fundo': '#1a1712', 'sup': '#231f19', 'sup2': '#2b261f', 'borda': '#3b342a',
                   'texto': '#efe6d4', 'fraco': '#a89a83', 'fraquinho': '#6d634f', 'trilho': '#3b342a',
                   'destaque': '#86b896', 'destaque_texto': '#13201a', 'voltar': '#e0905e',
                   'quente': '#e0a060', 'aviso': '#e2b15c', 'erro': '#f08a7a'},
    },
}


def _cores_do_estilo(estilo, nome):
    """Cores completas de um estilo/tema (a Prancheta é a base, com os tons originais)."""
    if estilo not in PALETAS_ESTILO:
        return dict(_BASE[nome])
    p = PALETAS_ESTILO[estilo][nome]
    claro = nome == 'claro'
    sup = p['sup']

    def escurecer(c):
        return _misturar(c, '#000000', 0.14) if claro else _misturar(c, '#ffffff', 0.16)
    suave = 0.88 if claro else 0.84
    c = dict(_BASE[nome])
    c.update(p)
    c.update({
        'hover': p['sup2'], 'destaque_hover': escurecer(p['destaque']),
        'destaque_suave': _misturar(p['destaque'], sup, suave), 'selecao': _misturar(p['destaque'], sup, suave),
        'voltar_hover': escurecer(p['voltar']), 'voltar_suave': _misturar(p['voltar'], sup, suave),
        'quente_hover': escurecer(p['quente']), 'quente_suave': _misturar(p['quente'], sup, 0.9 if claro else 0.86),
        'quente_borda': _misturar(p['quente'], sup, 0.62),
        'aviso_suave': _misturar(p['aviso'], sup, 0.9 if claro else 0.86),
        'aviso_borda': _misturar(p['aviso'], sup, 0.65),
        'diferente_fundo': _misturar(p['aviso'], sup, 0.86 if claro else 0.8),
        'erro_suave': _misturar(p['erro'], sup, 0.9 if claro else 0.86),
    })
    return c

# ---- Acessibilidade (Configurações > Acessibilidade; fica salvo no config.json)
# Cores para daltonismo: uma paleta para cada tipo. O programa nunca usa só a cor para avisar algo
# (sempre há ícone e texto junto); as cores só ajudam a separar as coisas de relance.
# Cada paleta foi conferida por simulação (Machado, Oliveira e Fernandes, 2009; acromatopsia = só a
# luminância): as 4 cores importantes ficam bem diferentes entre si (CIEDE2000) para aquele tipo, na
# forma forte e na fraca (protanomalia/deuteranomalia), continuam diferentes para quem vê normal e
# todas têm contraste WCAG >= 4.5 no fundo e com o texto dos botões. O teste
# `paletas_de_daltonismo_passam_na_simulacao` refaz essa conta.
#   protan   = falta/fraqueza dos cones vermelhos (L): vermelho parece escuro, confunde com verde
#   deutan   = falta/fraqueza dos cones verdes (M): o mais comum; confunde verde, vermelho e marrom
#   tritan   = falta/fraqueza dos cones azuis (S): confunde azul com verde e amarelo com rosa/violeta
#   acromato = acromatopsia: vê em tons de cinza; aqui as cores se separam pela claridade
TIPOS_DALTONISMO = ('nenhum', 'protan', 'deutan', 'tritan', 'acromato')
PALETAS_DALTONISMO = {
    'protan': {'claro': ('#1565a8', '#b05a00', '#5a4000', '#6e1b2a'),
               'escuro': ('#3ba9ce', '#e77423', '#e0d985', '#dd7889')},
    'deutan': {'claro': ('#1565a8', '#af4e00', '#544600', '#a31548'),
               'escuro': ('#3ba9ce', '#e0803b', '#e0d985', '#f0758a')},
    'tritan': {'claro': ('#1b6a63', '#b8321e', '#a8197a', '#6a1d1b'),
               'escuro': ('#3bcec2', '#e75023', '#e391e3', '#fc7990')},
    'acromato': {'claro': ('#283324', '#9b6814', '#585415', '#150011'),
                 'escuro': ('#98dac4', '#ca6c46', '#ffffe1', '#e68d8e')},
}   # ordem: destaque, voltar, aviso, erro


def _misturar(a, b, quanto):
    """Mistura a cor a com a cor b (quanto=0 → a, 1 → b)."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(round(x + (y - x) * quanto) for x, y in zip(ca, cb))


def _cores_daltonismo(tipo, nome, base):
    """Cores que mudam para o tipo de daltonismo, com os tons suaves e de 'passar o mouse'."""
    destaque, voltar, aviso, erro = PALETAS_DALTONISMO[tipo][nome]
    sup = base['sup']
    claro = nome == 'claro'
    suave = 0.88 if claro else 0.84
    hover = (lambda c: _misturar(c, '#000000', 0.14)) if claro else (lambda c: _misturar(c, '#ffffff', 0.16))
    return {
        'destaque': destaque, 'destaque_suave': _misturar(destaque, sup, suave),
        'destaque_hover': hover(destaque), 'selecao': _misturar(destaque, sup, suave),
        'destaque_texto': '#ffffff' if claro else '#0d1a13',
        'voltar': voltar, 'voltar_hover': hover(voltar), 'voltar_suave': _misturar(voltar, sup, suave),
        'aviso': aviso, 'aviso_suave': _misturar(aviso, sup, 0.9 if claro else 0.86),
        'aviso_borda': _misturar(aviso, sup, 0.65), 'diferente_fundo': _misturar(aviso, sup, 0.86 if claro else 0.8),
        'erro': erro, 'erro_suave': _misturar(erro, sup, 0.9 if claro else 0.86),
    }
# Alto contraste: textos e bordas mais fortes.
CONTRASTE = {
    'claro': {'texto': '#000000', 'fraco': '#3a3d38', 'fraquinho': '#575a54', 'borda': '#8c8a82',
              'trilho': '#c4c1b8', 'fundo': '#ffffff', 'sup2': '#ecebe6'},
    'escuro': {'texto': '#ffffff', 'fraco': '#d2d8d4', 'fraquinho': '#a9b1ab', 'borda': '#6a726c',
               'trilho': '#4a514c', 'fundo': '#000000', 'sup': '#121413', 'sup2': '#1c1f1d'},
}
TAMANHOS_TEXTO = (100, 125, 150)
BASE_TEXTO = 1.0     # (numa versão de teste foi 1.25; o usuário preferiu voltar ao tamanho de antes)
ACESSIBILIDADE_PADRAO = {'texto': 100, 'daltonismo': 'nenhum', 'contraste': False, 'menos_animacoes': False,
                         'fonte_simples': False}
ACESSIBILIDADE = dict(ACESSIBILIDADE_PADRAO)
TEXTO = BASE_TEXTO   # tamanho real = BASE_TEXTO × opção/100


def _montar_cores():
    """Recalcula CORES a partir das cores base e das opções de acessibilidade."""
    global TEXTO
    tipo = daltonismo()
    for nome in _BASE:
        c = _cores_do_estilo(_estilo, nome)
        if ACESSIBILIDADE['contraste']:
            c.update(CONTRASTE[nome])
            if tipo == 'nenhum':
                c['destaque'] = '#1f6646' if nome == 'claro' else '#7dd8a6'
        if tipo != 'nenhum':
            c.update(_cores_daltonismo(tipo, nome, c))
        # nomes antigos, usados em algumas janelas
        c.update({'texto_fraco': c['fraco'], 'link': c['fraco'], 'erro_texto': c['erro'],
                  'ok_texto': c['destaque'], 'aviso_saves': c['aviso'], 'aviso_texto': c['aviso'],
                  'aviso_fundo': c['aviso_suave'], 'campo': c['sup'], 'campo_texto': c['texto']})
        CORES[nome] = c
    opcao = ACESSIBILIDADE['texto']
    if opcao not in TAMANHOS_TEXTO:          # escolhas da versão de teste (115/130): a opção mais próxima
        try:
            opcao = min(TAMANHOS_TEXTO, key=lambda v: abs(v - float(opcao)))
        except (TypeError, ValueError):
            opcao = 100
        ACESSIBILIDADE['texto'] = opcao
    TEXTO = BASE_TEXTO * opcao / 100


def daltonismo():
    """Tipo de daltonismo escolhido ('nenhum', 'protan', 'deutan', 'tritan' ou 'acromato')."""
    tipo = ACESSIBILIDADE.get('daltonismo')
    if tipo is True:            # versões de teste da 1.0 guardavam só ligado/desligado (azul e laranja)
        return 'deutan'
    return tipo if tipo in TIPOS_DALTONISMO else 'nenhum'


def ler_acessibilidade():
    salvo = idiomas.ler_config().get('acessibilidade') or {}
    ACESSIBILIDADE.clear()
    ACESSIBILIDADE.update(ACESSIBILIDADE_PADRAO)
    if isinstance(salvo, dict):
        ACESSIBILIDADE.update({k: v for k, v in salvo.items() if k in ACESSIBILIDADE_PADRAO})
        ACESSIBILIDADE['daltonismo'] = daltonismo()
    _montar_cores()


def definir_acessibilidade(salvar=True, **opcoes):
    """Muda uma ou mais opções (texto=125, daltonismo='deutan', ...). Reconstrua a janela depois."""
    ACESSIBILIDADE.update({k: v for k, v in opcoes.items() if k in ACESSIBILIDADE_PADRAO})
    ACESSIBILIDADE['daltonismo'] = daltonismo()
    _montar_cores()
    if salvar:
        idiomas.salvar_config(acessibilidade=dict(ACESSIBILIDADE))


def menos_animacoes():
    return bool(ACESSIBILIDADE['menos_animacoes'])


_montar_cores()

_atual = 'claro'


def atual():
    return _atual


def cor(nome):
    return CORES[_atual].get(nome)


def tema_do_windows():
    """'escuro' se o Windows estiver no modo escuro para aplicativos, senão 'claro'."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as chave:
            valor, _ = winreg.QueryValueEx(chave, 'AppsUseLightTheme')
        return 'claro' if valor else 'escuro'
    except OSError:
        return 'claro'


def estilo():
    return _estilo


def definir_estilo(nome, salvar=True):
    """Troca o estilo (Prancheta, Lodge, Rewind, Diário). Reconstrua a janela depois."""
    global _estilo
    _estilo = nome if nome in ESTILOS else 'prancheta'
    _montar_cores()
    if salvar:
        idiomas.salvar_config(estilo=_estilo)


def iniciar():
    global _atual, _estilo
    cfg = idiomas.ler_config()
    escolhido = cfg.get('tema')
    _atual = escolhido if escolhido in TEMAS else 'claro'     # 1ª vez: claro (a pessoa escolhe no "Antes de começar")
    _estilo = cfg.get('estilo') if cfg.get('estilo') in ESTILOS else 'prancheta'
    ler_acessibilidade()


def definir(nome, salvar=True):
    global _atual
    _atual = nome if nome in TEMAS else 'claro'
    if salvar:
        idiomas.salvar_config(tema=_atual)


ESCALA = 1.0   # 1.0 = 100% no Windows; 1.25 = 125% etc. (medida em medir())


def medir(raiz):
    """Mede o zoom do Windows, para as imagens e tamanhos acompanharem as letras."""
    global ESCALA
    try:
        ESCALA = max(1.0, raiz.winfo_fpixels('1i') / 96)
    except tk.TclError:
        ESCALA = 1.0


def px(n):
    """Tamanho em pixels já com o zoom do Windows."""
    return int(round(n * ESCALA))


def fonte(tamanho=10, *estilos):
    """(família, tamanho, estilos), já com o "Tamanho do texto" da acessibilidade."""
    return (FONTE, max(1, int(round(tamanho * TEXTO))), *estilos)


def aplicar(raiz):
    """Aplica as cores do tema atual nos estilos ttk e nas opções padrão do Tk.

    Chame antes de criar os widgets (a janela é reconstruída ao trocar de tema)."""
    medir(raiz)
    escolher_fonte(raiz)
    estilo = ttk.Style(raiz)
    c = CORES[_atual]
    estilo.theme_use('clam')
    fundo, texto, sup, borda = c['fundo'], c['texto'], c['sup'], c['borda']
    estilo.configure('.', background=fundo, foreground=texto, fieldbackground=sup, font=fonte(10),
                     bordercolor=borda, darkcolor=fundo, lightcolor=fundo, troughcolor=fundo,
                     selectbackground=c['selecao'], selectforeground=texto, insertcolor=texto,
                     focuscolor=fundo)
    estilo.configure('TFrame', background=fundo)
    estilo.configure('Sup.TFrame', background=sup)
    estilo.configure('TLabel', background=fundo, foreground=texto)

    # Botões: neutro (contorno), principal (verde) e quente (Apoiar)
    def botao(nome, bg, fg, hover, borda_bt, negrito=False, pad=(14, 7)):
        estilo.configure(nome, background=bg, foreground=fg, bordercolor=borda_bt, lightcolor=bg, darkcolor=bg,
                         padding=pad, relief='flat', focusthickness=0,
                         font=fonte(10, 'bold') if negrito else fonte(10))
        estilo.map(nome,
                   background=[('disabled', fundo), ('pressed', hover), ('active', hover)],
                   foreground=[('disabled', c['fraquinho'])],
                   bordercolor=[('disabled', borda), ('active', borda_bt if bg != sup else c['fraquinho'])],
                   lightcolor=[('active', hover), ('pressed', hover)],
                   darkcolor=[('active', hover), ('pressed', hover)])
    botao('TButton', sup, texto, c['hover'], borda)
    botao('Fundo.TButton', fundo, texto, c['hover'], borda)    # botão neutro dentro de um cartão branco
    botao('Primario.TButton', c['destaque'], c['destaque_texto'], c['destaque_hover'], c['destaque'], True)
    botao('Grande.TButton', c['destaque'], c['destaque_texto'], c['destaque_hover'], c['destaque'], True,
          pad=(22, 10))
    botao('Quente.TButton', c['quente'], '#ffffff' if _atual == 'claro' else '#1a1208', c['quente_hover'],
          c['quente'], True, pad=(12, 5))
    botao('Aviso.TButton', c['aviso'], '#ffffff' if _atual == 'claro' else '#1a1208', c['aviso'], c['aviso'], True)
    # "Voltar missões": laranja (o destaque do modo voltar)
    botao('Voltar.TButton', c['voltar'], '#ffffff' if _atual == 'claro' else '#1a1208', c['voltar_hover'],
          c['voltar'], True, pad=(22, 10))
    estilo.configure('Voltar.Horizontal.TScale', background=c['voltar'], troughcolor=c['trilho'],
                     bordercolor=sup, lightcolor=c['voltar'], darkcolor=c['voltar'], sliderlength=16,
                     sliderthickness=14, borderwidth=0, troughrelief='flat', gripcount=0)
    estilo.map('Voltar.Horizontal.TScale', background=[('active', c['voltar_hover'])])

    estilo.configure('TCombobox', fieldbackground=sup, background=sup, foreground=texto, arrowcolor=c['fraco'],
                     bordercolor=borda, lightcolor=sup, darkcolor=sup, padding=4)
    estilo.map('TCombobox',
               fieldbackground=[('readonly', sup)], foreground=[('readonly', texto)],
               selectbackground=[('readonly', sup)], selectforeground=[('readonly', texto)],
               background=[('active', c['hover'])], bordercolor=[('focus', c['fraquinho'])])
    estilo.configure('TRadiobutton', background=fundo, foreground=texto, indicatorbackground=sup,
                     indicatorforeground=sup, upperbordercolor=c['fraquinho'], lowerbordercolor=c['fraquinho'],
                     indicatormargin=(0, 0, 6, 0))
    estilo.map('TRadiobutton',
               foreground=[('disabled', c['fraquinho'])],
               indicatorforeground=[('selected', c['destaque'])],
               indicatorbackground=[('disabled', fundo)],
               background=[('active', fundo)])
    estilo.configure('TCheckbutton', background=fundo, foreground=c['fraco'], indicatorbackground=sup,
                     indicatorforeground=c['destaque_texto'], upperbordercolor=c['fraquinho'],
                     lowerbordercolor=c['fraquinho'], indicatormargin=(0, 0, 6, 0), font=fonte(9))
    estilo.map('TCheckbutton', background=[('active', fundo)], foreground=[('active', texto)],
               indicatorbackground=[('selected', c['destaque'])])
    estilo.configure('Sup.TRadiobutton', background=sup)
    estilo.map('Sup.TRadiobutton', background=[('active', sup)])
    estilo.configure('Sup.TCheckbutton', background=sup, foreground=texto, font=fonte(9))
    estilo.map('Sup.TCheckbutton', background=[('active', sup)], foreground=[('active', texto)])
    estilo.configure('Treeview', background=sup, fieldbackground=sup, foreground=texto, rowheight=24,
                     bordercolor=borda, lightcolor=sup, darkcolor=sup)
    estilo.map('Treeview', background=[('selected', c['selecao'])], foreground=[('selected', texto)])
    estilo.configure('Treeview.Heading', background=fundo, foreground=c['fraco'], relief='flat',
                     bordercolor=borda, lightcolor=fundo, darkcolor=fundo, font=fonte(9, 'bold'), padding=(6, 4))
    estilo.map('Treeview.Heading', background=[('active', c['hover'])])
    estilo.configure('TScrollbar', background=c['trilho'], troughcolor=fundo, arrowcolor=c['fraco'],
                     bordercolor=fundo, lightcolor=c['trilho'], darkcolor=c['trilho'], gripcount=0, arrowsize=12)
    estilo.map('TScrollbar', background=[('active', c['fraquinho'])])
    estilo.configure('TSeparator', background=borda)
    estilo.configure('TEntry', fieldbackground=sup, foreground=texto, bordercolor=borda, lightcolor=sup,
                     darkcolor=sup, padding=5)

    estilo.configure('Fraco.TLabel', foreground=c['fraco'])
    estilo.configure('Fraquinho.TLabel', foreground=c['fraquinho'], font=fonte(9))
    estilo.configure('Link.TLabel', foreground=c['fraco'], font=fonte(10, 'underline'))
    estilo.configure('Negrito.TLabel', font=fonte(10, 'bold'))
    estilo.configure('Titulo.TLabel', font=fonte(14, 'bold'))
    estilo.configure('Sup.TLabel', background=sup)
    estilo.configure('SupFraco.TLabel', background=sup, foreground=c['fraco'])
    # Lista que abre ao clicar numa caixa de opções (Combobox)
    raiz.option_add('*TCombobox*Listbox.background', sup)
    raiz.option_add('*TCombobox*Listbox.foreground', texto)
    raiz.option_add('*TCombobox*Listbox.selectBackground', c['selecao'])
    raiz.option_add('*TCombobox*Listbox.selectForeground', texto)
    raiz.option_add('*TCombobox*Listbox.font', fonte(10))
    raiz.option_add('*Menu.background', sup)
    raiz.option_add('*Menu.foreground', texto)
    raiz.option_add('*Menu.activeBackground', c['selecao'])
    raiz.option_add('*Menu.activeForeground', texto)
    raiz.option_add('*Menu.font', fonte(10))
    raiz.configure(bg=fundo)


def preparar_janela(janela):
    """Cor de fundo e barra de título (escura no tema escuro) de uma janela."""
    janela.configure(bg=cor('fundo'))
    barra_de_titulo(janela)


def barra_de_titulo(janela):
    """Pede ao Windows 10/11 a barra de título escura ou clara."""
    try:
        janela.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(janela.winfo_id())
        valor = ctypes.c_int(1 if _atual == 'escuro' else 0)
        for atributo in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Windows 11 / Windows 10 antigo)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(valor),
                                                          ctypes.sizeof(valor)) == 0:
                break
    except Exception:
        pass


def label_tk(pai, **opcoes):
    """tk.Label com as cores do tema (para os rótulos coloridos que não são ttk)."""
    opcoes.setdefault('bg', cor('fundo'))
    opcoes.setdefault('fg', cor('texto'))
    opcoes.setdefault('font', fonte(10))
    return tk.Label(pai, **opcoes)
