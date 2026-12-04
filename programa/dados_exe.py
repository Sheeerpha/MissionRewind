"""Escreve o arquivo com nome, autor e versão que o PyInstaller põe dentro do .exe
(é o que aparece em Propriedades > Detalhes no Windows).
Uso: python dados_exe.py <arquivo de saída>"""
import re
import sys
from pathlib import Path

MODELO = '''VSVersionInfo(
  ffi=FixedFileInfo(filevers={n}, prodvers={n}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,
                    date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Sheeerpha (Sherpa)'),
      StringStruct('FileDescription', 'Mission Rewind'),
      StringStruct('FileVersion', '{v}'),
      StringStruct('InternalName', 'MissionRewind'),
      StringStruct('LegalCopyright', 'Sheeerpha (Sherpa), MIT License'),
      StringStruct('OriginalFilename', 'MissionRewind.exe'),
      StringStruct('ProductName', 'Mission Rewind'),
      StringStruct('ProductVersion', '{v}'),
      StringStruct('Comments', 'https://github.com/Sheeerpha/MissionRewind')])]),
    VarFileInfo([VarStruct('Translation', [0x0409, 1200])])
  ]
)
'''


def texto(versao):
    n = [int(x) for x in re.match(r'\d+(?:\.\d+)*', versao).group().split('.')]
    n = (n + [0] * 4)[:4]
    return MODELO.format(n=tuple(n), v='.'.join(map(str, n[:3])))


def versao_do_programa():
    fonte = (Path(__file__).resolve().parent / 'cotw_app.py').read_text(encoding='utf-8')
    return re.search(r"(?m)^VERSAO = '([^']+)'", fonte).group(1)


if __name__ == '__main__':
    Path(sys.argv[1]).write_text(texto(versao_do_programa()), encoding='utf-8')
