"""Monitores do Windows: para o programa abrir no mesmo lugar em que foi fechado."""
import ctypes
from ctypes import wintypes


class _Info(ctypes.Structure):
    _fields_ = [('tamanho', wintypes.DWORD), ('tela', wintypes.RECT), ('util', wintypes.RECT),
                ('sinais', wintypes.DWORD), ('nome', wintypes.WCHAR * 32)]


def listar():
    """[{'nome', 'area': (x, y, largura, altura) sem a barra de tarefas, 'principal'}]. Lista vazia se falhar."""
    achados = []
    try:
        usuario = ctypes.windll.user32
        tipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                  ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

        def um(monitor, _dc, _ret, _dados):
            info = _Info()
            info.tamanho = ctypes.sizeof(info)
            if usuario.GetMonitorInfoW(wintypes.HMONITOR(monitor), ctypes.byref(info)):
                r = info.util
                achados.append({'nome': info.nome, 'principal': bool(info.sinais & 1),
                                'area': (r.left, r.top, r.right - r.left, r.bottom - r.top)})
            return True
        usuario.EnumDisplayMonitors(None, None, tipo(um), 0)
    except (AttributeError, OSError, ValueError):
        return []
    return achados


def do_ponto(x, y, lista=None):
    """O monitor que contém o ponto (ou None)."""
    for m in (listar() if lista is None else lista):
        mx, my, mw, mh = m['area']
        if mx - 8 <= x < mx + mw + 8 and my - 60 <= y < my + mh + 60:
            return m
    return None


def escolher(salvo, lista=None):
    """(geometria 'LxA+X+Y' ou None, maximizado) a partir do que foi salvo.

    Monitor sumiu: vale o que foi salvo para o principal (ou None, que é o centro dele)."""
    lista = listar() if lista is None else lista
    if not isinstance(salvo, dict) or not lista:
        return None, False
    nomes = {m['nome']: m for m in lista}
    ultimo = salvo.get('ultimo')
    tinha = ultimo in nomes
    alvo = nomes[ultimo] if tinha else next((m for m in lista if m['principal']), lista[0])
    guardado = (salvo.get('monitores') or {}).get(alvo['nome'])
    maximizado = bool(salvo.get('maximizado')) and tinha
    try:
        larg, alt, x, y = (int(v) for v in guardado)
    except (TypeError, ValueError):
        return None, maximizado
    ax, ay, aw, ah = alvo['area']
    larg, alt = max(300, min(larg, aw)), max(300, min(alt, ah))
    x = min(max(x, ax - 8), ax + aw - larg)
    y = min(max(y, ay), max(ay, ay + ah - alt - 31))
    return f'{larg}x{alt}+{x}+{y}', maximizado
