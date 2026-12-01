"""Uma janela só: se o programa já estiver aberto, a segunda abertura traz a primeira para a frente.

Duas janelas abertas poderiam gravar no mesmo save ao mesmo tempo. Usa um "mutex" do Windows
para saber se já tem uma aberta e um arquivo pequeno em %LOCALAPPDATA%\\MissionRewind com o
identificador (HWND) da janela principal, para poder mostrá-la.
"""
import ctypes
import os

import idiomas

NOME_MUTEX = 'Local\\ResetMissionsCOTW_uma_janela_so'
ERROR_ALREADY_EXISTS = 183
SW_RESTORE = 9

_mutex = None   # guardado até o programa fechar (o Windows solta sozinho ao sair)


def _arquivo():
    return os.path.join(idiomas.pasta_config(), 'janela_aberta.txt')


def ja_aberto():
    """True se outra cópia do programa já está aberta (e então traz ela para a frente)."""
    global _mutex
    try:
        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.restype = ctypes.c_void_p
        _mutex = k32.CreateMutexW(None, False, NOME_MUTEX)
        if k32.GetLastError() != ERROR_ALREADY_EXISTS:
            return False
    except Exception:
        return False          # sem como saber: deixa abrir
    mostrar_a_outra()
    return True


def mostrar_a_outra():
    try:
        with open(_arquivo(), encoding='utf-8') as f:
            hwnd = int(f.read().strip())
        u32 = ctypes.windll.user32
        if u32.IsWindow(hwnd):
            if u32.IsIconic(hwnd):
                u32.ShowWindow(hwnd, SW_RESTORE)
            u32.SetForegroundWindow(hwnd)
    except (OSError, ValueError, AttributeError):
        pass


def registrar_janela(janela):
    """Guarda o HWND da janela principal (chamado quando ela aparece)."""
    try:
        janela.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(janela.winfo_id()) or janela.winfo_id()
        os.makedirs(idiomas.pasta_config(), exist_ok=True)
        with open(_arquivo(), 'w', encoding='utf-8') as f:
            f.write(str(hwnd))
    except Exception:
        pass
