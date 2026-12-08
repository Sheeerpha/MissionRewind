"""Quando cada mensagem da 1.0 aparece: baralhos, frequência e o interruptor da zoeira.

Os textos ficam em mensagens.py. Aqui só se decide QUAL mensagem sai em cada momento:
- cada grupo é um baralho embaralhado; nada repete até todas do grupo terem saído
  (o que sobrou de cada baralho fica no config.json, para valer entre uma abertura e outra);
- piadas saem mais ou menos 1 a cada 2 vezes que o momento acontece; o que informa sai sempre;
- achados raros: sem sorte. Quem faz a ação ganha, no máximo TRÊS por abertura (R18 e R17 têm
  preferência, depois o menor número). Os que não couberem ficam para outra abertura;
- piadas soltas: pelo menos 45 s entre uma e outra, no máximo 5 por abertura;
- quantidade de mapas marcados: uma mensagem por faixa (2–5, 6–10, todos), uma vez por abertura;
- mapa escolhido: uma mensagem por abertura;
- zoeira desligada: somem as piadas, os recados de amigos e os achados raros.
"""
import datetime
import random
import time

import idiomas
import mensagens as M

# Mapas (chave do save) de cada mensagem do grupo 7 e dos achados raros
MAPA_DAS_MENSAGENS = {
    0: ('G01', 'G02', 'G03'), 1: ('G04', 'G05', 'G06'), 2: ('G07', 'G08', 'G09'), 3: ('G10', 'G11', 'G12'),
    4: ('G13', 'G14', 'G15'), 6: ('G16', 'G17', 'G18'), 8: ('G19', 'G20', 'G21'), 9: ('G22', 'G23', 'G24'),
    10: ('G25', 'G26', 'G27'), 11: ('G28', 'G29', 'G30'), 12: ('G31', 'G32', 'G33'), 13: ('G34', 'G35', 'G36'),
    14: ('G37', 'G38', 'G39'), 16: ('G40', 'G41', 'G42'), 17: ('G43', 'G44', 'G45'), 18: ('G46', 'G47', 'G48'),
    19: ('G49', 'G50', 'G51'), 20: ('G52', 'G53', 'G54'), 21: ('G55', 'G56', 'G57'), 22: ('G58', 'G59', 'G60'),
}
MAPAS_CAUDA_BRANCA = {1, 11, 12, 13, 14, 19, 21, 22}  # veado-de-cauda-branca
RAROS_DO_MAPA = {1: ('R01',), 9: ('R02',), 12: ('R03',), 20: ('R06',), 2: ('R07',)}
LIMITE_ACHADOS = 3           # achados novos por abertura
INTERVALO_PIADAS = 45        # segundos entre duas piadas soltas
LIMITE_PIADAS = 5            # piadas soltas por abertura
DUPLAS = {'F01': 'F01b', 'E06': 'E06b', 'H08': 'H08b', 'H11': 'H11b'}     # mensagem -> a que completa


def achados_do_mapa(chave):
    return RAROS_DO_MAPA.get(chave, ()) + (('R04',) if chave in MAPAS_CAUDA_BRANCA else ())


def _ordem_dos_achados(codigo):
    return {'R18': -2, 'R17': -1}.get(codigo, int(codigo[1:]))


CHANCE_PIADA = 0.5
ABERTURAS_DO_CANAL = 3      # recado do canal: 1 a cada 3 aberturas
FECHAR_COMPLETA = 3          # janela ao fechar: completa nas 3 primeiras vezes...
FECHAR_DEPOIS = 5            # ...e depois 1 a cada 5


def ligada():
    return idiomas.ler_config().get('zoeira', True) is not False


def definir(sim):
    idiomas.salvar_config(zoeira=bool(sim))


# ---- coleção de achados raros (etapa 8): o que a pessoa já achou fica no config.json
TODOS_RAROS = tuple(sorted(c for c in M.MSG if c.startswith('R')))


def achados():
    """Códigos dos achados raros que já apareceram, na ordem em que foram achados."""
    lista = idiomas.ler_config().get('achados_raros') or []
    return [c for c in dict.fromkeys(lista) if c in TODOS_RAROS]


def anotar_achado(codigo):
    """Guarda o achado. Devolve True se foi a primeira vez que ele apareceu."""
    if codigo not in TODOS_RAROS:
        return False
    lista = achados()
    if codigo in lista:
        return False
    try:
        idiomas.salvar_config(achados_raros=lista + [codigo])
    except Exception:
        return False
    return True


IMPORTANTES = ('C06', 'E08', 'F07', 'S02')     # avisos: borda laranja, e terminam antes do próximo recado


class Fala:
    """Uma mensagem escolhida: código, texto pronto e o jeito do balão ('comum', 'dica' ou 'raro')."""

    def __init__(self, codigo, texto, estilo):
        self.codigo, self.texto, self.estilo = codigo, texto, estilo
        self.importante = codigo in IMPORTANTES

    def __repr__(self):
        return f'Fala({self.codigo!r}, {self.estilo!r})'


class Zoeira:
    """Escolhe as mensagens. `sorte` permite que os testes troquem o acaso por algo previsível."""

    def __init__(self, sorte=None):
        self.sorte = sorte or random.Random()
        self.ultimo_mapa = None
        self.arrastes = 0
        self.achados_hoje = []      # achados novos desta abertura
        self.piadas = 0
        self.ultima_piada = None
        self.ditos = set()          # momentos que só falam uma vez por abertura
        cfg = idiomas.ler_config()
        self.baralhos = {k: list(v) for k, v in (cfg.get('baralhos') or {}).items()}

    # ---- baralho
    def tirar(self, nome, codigos):
        """Próxima carta do baralho `nome` entre os `codigos` possíveis agora (None se não houver)."""
        codigos = list(dict.fromkeys(codigos))
        if not codigos:
            return None
        resto = [c for c in self.baralhos.get(nome, []) if c in codigos]
        # o que não pode sair agora (ex.: mensagem de outro horário) continua no baralho
        fora = [c for c in self.baralhos.get(nome, []) if c not in codigos]
        if not resto:
            resto = codigos[:]
            self.sorte.shuffle(resto)
        carta = resto.pop(0)
        self.baralhos[nome] = resto + fora
        try:
            idiomas.salvar_config(baralhos=self.baralhos)
        except Exception:
            pass
        return carta

    def acaso(self, chance):
        return self.sorte.random() < chance

    # ---- texto
    def fala(self, codigo, estilo=None, **campos):
        texto = M.texto(codigo, idiomas.atual(), ligada(), **campos)
        if not texto:
            return None
        if estilo is None:
            estilo = {'D': 'dica'}.get(M.tipo(codigo), 'raro' if codigo.startswith('R') else 'comum')
        fala = Fala(codigo, texto, estilo)
        if ligada() and codigo in DUPLAS:
            fala.depois = self.fala(DUPLAS[codigo], estilo, **campos)
        return fala

    def _piada(self, baralho, codigos, sempre=False, **campos):
        """Piada do momento. Sem zoeira: nada."""
        if not ligada():
            return None
        if not sempre and not self.acaso(CHANCE_PIADA):
            return None
        carta = self.tirar(baralho, codigos)
        return self.fala(carta, **campos) if carta else None

    def achar(self, *codigos):
        """A ação da pessoa pode dar estes achados: devolve a mensagem com os novos (ou None).

        No máximo LIMITE_ACHADOS por abertura. O que não couber continua escondido, para outra abertura."""
        if not ligada():
            return None
        ja = set(achados())
        novos = sorted({c for c in codigos if c in TODOS_RAROS and c not in ja}, key=_ordem_dos_achados)
        if not novos:
            return None
        sobra = LIMITE_ACHADOS - len(self.achados_hoje)
        if sobra <= 0:
            # uma vez por abertura (antes repetia a cada clique)
            return Fala('Q07', self.texto('Q07'), 'comum') if self.uma_vez('Q07') else None
        entregues = novos[:sobra]
        for c in entregues:
            anotar_achado(c)
            self.achados_hoje.append(c)
        textos = [self.texto(c) for c in entregues]
        if len(self.achados_hoje) >= LIMITE_ACHADOS:
            fim = self.texto('Q06')
            if fim:
                textos.append(fim)
        fala = Fala(entregues[0], '\n\n'.join(textos), 'raro')
        fala.codigos = entregues
        return fala

    def piada_liberada(self, fala, agora=None):
        """Piada solta respeita o intervalo e o limite por abertura. O resto passa sempre."""
        if fala.estilo != 'comum' or M.MSG.get(fala.codigo, ('I',))[0] != 'P' or fala.codigo[0] in 'KLP':
            return True
        agora = time.monotonic() if agora is None else agora
        if self.piadas >= LIMITE_PIADAS or (self.ultima_piada is not None
                                            and agora - self.ultima_piada < INTERVALO_PIADAS):
            return False
        self.piadas += 1
        self.ultima_piada = agora
        return True

    def uma_vez(self, momento):
        if momento in self.ditos:
            return False
        self.ditos.add(momento)
        return True

    def descansou(self, codigo, dono='', dias=15):
        """False se este recado já foi dito há menos de 'dias' (dias=None: só uma vez na vida)."""
        quando = (idiomas.ler_config().get('recados_ditos') or {}).get(f'{codigo}|{dono}')
        if not quando:
            return True
        if dias is None:
            return False
        try:
            return (datetime.date.today() - datetime.date.fromisoformat(quando)).days >= dias
        except (TypeError, ValueError):
            return True

    def anotar_dito(self, codigo, dono=''):
        ditos = dict(idiomas.ler_config().get('recados_ditos') or {})
        ditos[f'{codigo}|{dono}'] = datetime.date.today().isoformat()
        try:
            idiomas.salvar_config(recados_ditos=ditos)
        except Exception:
            pass

    def _descansada(self, baralho, codigos, dias, dono='', **campos):
        """Piada que só volta depois de 'dias'."""
        fala = self._piada(baralho, [c for c in codigos if self.descansou(c, dono, dias)], **campos)
        if fala is not None:
            self.anotar_dito(fala.codigo, dono)
        return fala

    def texto(self, codigo, **campos):
        """Texto fixo de um lugar da janela (no idioma e com a zoeira certa)."""
        return M.texto(codigo, idiomas.atual(), ligada(), **campos)

    def texto_do_baralho(self, baralho, codigos, **campos):
        """Texto de um lugar fixo que se reveza (ex.: título da janela ao fechar)."""
        carta = self.tirar(baralho, codigos)
        return self.texto(carta, **campos) if carta else ''

    # ---- momentos
    def ao_abrir(self, agora=None, dias_sem_abrir=0, versao_nova=None):
        """Balão de quando o programa abre (não na primeira vez)."""
        if versao_nova:
            return self.fala('M05', versao=versao_nova)
        agora = agora or datetime.datetime.now()
        h = agora.hour
        codigos = [f'A{i:02d}' for i in range(1, 10)] + [f'A{i:02d}' for i in range(15, 21)]
        if h < 5:
            codigos.append('A10')
        elif h < 12:
            codigos.append('A11')
        elif h >= 18:
            codigos.append('A12')
        if agora.weekday() >= 5:
            codigos.append('A13')
        if dias_sem_abrir > 30:
            return self.fala('A14') if ligada() else None
        if not ligada():
            codigos = [c for c in codigos if M.tipo(c) == 'D']
        carta = self.tirar('abrir', codigos)
        return self.fala(carta) if carta else None

    def canal(self):
        if not ligada():
            return None
        carta = self.tirar('canal', [f'P0{i}' for i in range(1, 8)])
        return self.fala(carta) if carta else None

    def onde_vai_o_canal(self):
        """'abrir', 'fechar' ou None nesta abertura (1 a cada 3, alternando)."""
        cfg = idiomas.ler_config()
        n = int(cfg.get('aberturas', 0)) + 1
        onde = None
        if n % ABERTURAS_DO_CANAL == 0:
            vez = int(cfg.get('canal_vezes', 0))
            onde = 'abrir' if vez % 2 == 0 else 'fechar'
            idiomas.salvar_config(canal_vezes=vez + 1)
        idiomas.salvar_config(aberturas=n)
        return onde

    def defender_liberado(self):
        carta = self.tirar('defender', ('C03', 'C04', 'C05')) if ligada() else 'C05'
        return self.fala(carta)

    def verificacao_resolvida(self):
        return self._piada('resolvido', ('D14', 'D15'), sempre=True)

    def save_confirmado(self, nivel=None, dinheiro=None, dinheiro_texto='', dono=''):
        codigos = []
        if nivel == 60:
            codigos.append('E02')
        elif nivel is not None and nivel < 10:
            codigos.append('E03')
        if dinheiro is not None:
            if dinheiro > 1_000_000:
                codigos.append('E04')
            elif dinheiro > 100_000:
                codigos.append('E01')
            elif dinheiro < 5_000:
                codigos.append('E05')
        return self._descansada('save', codigos, 15, dono, nivel=nivel, dinheiro=dinheiro_texto)

    def trocou_save(self):
        return self._piada('trocou', ('E06',))

    def duas_plataformas(self):
        return self._descansada('plataformas', ('E08',), None, sempre=True)

    def pasta_manual(self):
        return self._piada('manual', ('E09',), sempre=True)

    def muitos_saves(self, n):
        return self._descansada('muitos', ('E11',), 15, n=n)

    def backup_feito(self, tamanho='', apelido='', passou_do_limite=False):
        if passou_do_limite:
            return self.fala('F08')
        codigos = ['F01', 'F02', 'F03', 'F04']
        if apelido:
            codigos = ['F05']
        raro = self.achar('R13')
        if raro is not None:
            return raro
        carta = self.tirar('backup', codigos)
        return self.fala(carta, tamanho=tamanho, apelido=apelido)

    def backup_velho(self, dias):
        return self._piada('velho', ('F07',), sempre=True, dias=dias)

    def mapa_escolhido(self, chave, zerado=False, resetado=False, completa=False):
        if resetado:
            return None   # H02 aparece no painel
        if completa:     # história completa: uma vez por abertura, com variações
            if not self.uma_vez('completa'):
                return None
            return self._descansada('completa', ('H03', 'H13', 'H14', 'H15'), 15, sempre=True)
        if chave == self.ultimo_mapa or not self.uma_vez('um_mapa'):
            return None        # uma mensagem de mapa por abertura (senão é balão a cada clique)
        self.ultimo_mapa = chave
        return self._piada('mapa_%s' % chave, MAPA_DAS_MENSAGENS.get(chave, ()), sempre=True)

    def mapa_zerado_marcado(self):
        if not self.uma_vez('zerado'):
            return None
        return self._piada('zerado', ('H01',))

    @staticmethod
    def faixa_de_mapas(n, total):
        """1, '2-5', '6-10', '11+' ou 'todos'."""
        if n >= total and n > 1:
            return 'todos'
        if n <= 1:
            return 1
        return '2-5' if n <= 5 else '6-10' if n <= 10 else '11+'

    def mapas_marcados(self, n, total, completas=0):
        """Uma mensagem por faixa de quantidade, uma vez por abertura (e só subindo de faixa).
        Com mais de 2 (e mais de 6) mapas de história completa marcados, a mensagem é sobre isso."""
        faixa = self.faixa_de_mapas(n, total)
        if faixa != 'todos':
            if completas > 6 and self.uma_vez('completas_7'):
                self.ditos.add('completas_3')
                return self._descansada('completas_7', ('H17',), 7, sempre=True, c=completas)
            if completas > 2 and self.uma_vez('completas_3'):
                return self._descansada('completas_3', ('H16',), 7, sempre=True, c=completas)
        codigo = {'2-5': 'H08', '6-10': 'H09', '11+': 'H12', 'todos': 'H10'}.get(faixa)
        if codigo is None or not self.uma_vez('faixa_%s' % faixa):
            return None
        return self._descansada('marcados_' + str(faixa), (codigo,), 7, sempre=True, n=n)

    def desmarcou_todos(self):
        return self._piada('desmarcou', ('H11',))

    def trocou_modo(self, modo):
        codigos = {'resetar': ('I01', 'I02'), 'secundarias': ('I11', 'I12')}.get(modo, ('I03', 'I04'))
        return self._piada('modo_' + modo, codigos, sempre=True)    # o app só chama 1× por modo por abertura

    def linha_do_tempo(self, n, minimo, maximo):
        if n == maximo and maximo > minimo:
            return self.fala('I05')
        if n == 0 and minimo == 0:
            return self.fala('I06')
        if n >= 5:
            return self._piada('muitas', ('I07',), n=n)
        return None

    def arrastou(self):
        """Arraste na linha do tempo: depois de várias idas e voltas, uma piada (uma vez)."""
        self.arrastes += 1
        if self.arrastes == 6:
            return self._piada('arraste', ('I10',), sempre=True)
        return None

    def restaurou(self, completo=False):
        if completo:
            return self.fala('K06')
        carta = self.tirar('restaurou', ('K04', 'K05'))
        return self.fala(carta)

    def configuracao(self, codigo):
        return self.fala(codigo)

    def daltonismo_mudou(self, tipo, nome):
        """Trocou o tipo de daltonismo: na 1ª vez o achado raro (R16); depois, sempre o recado que explica."""
        if tipo in (None, 'nenhum'):
            return self.fala('L17')
        raro = self.achar('R16')
        if raro is not None and raro.estilo == 'raro':
            return raro
        return self.fala('L16', tipo=nome)


def deve_mostrar_janela_ao_fechar():
    """Completa nas 3 primeiras vezes; depois, 1 a cada 5. Com a zoeira desligada, nunca."""
    if not ligada():
        return False
    cfg = idiomas.ler_config()
    n = int(cfg.get('fechamentos', 0)) + 1
    idiomas.salvar_config(fechamentos=n)
    return n <= FECHAR_COMPLETA or (n - FECHAR_COMPLETA) % FECHAR_DEPOIS == 0
