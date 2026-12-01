"""Janela do Mission Rewind (antes ResetMissionsCOTW): resetar e voltar missões por mapa (theHunter: Call of the Wild).

Visual da 0.9.9: duas colunas. À esquerda, os passos em sequência (1 verificação, 2 save,
3 backup completo, 4 mapa); cada passo só libera o próximo. À direita, o painel do mapa
(passo 5): faixa com a ilustração do mapa e as duas opções, "Resetar tudo" e "Voltar
missões da história". Embaixo, o quadro "Precisa desfazer?" (sempre liberado).
Os textos ficam em idiomas.py; as cores, em temas.py; as peças desenhadas, em componentes.py.
"""
import datetime
import os
import random
import sys
import time
import tkinter as tk
from tkinter import filedialog, ttk

import atualizacao
import avancar
import componentes as comp
import cotw_core as core
import diagnostico
import envio
import faixa_mapa
import idiomas
import jogo
import perfil
import registro
import temas
import voltar
import zoeira
from idiomas import t
from PIL import ImageTk
from temas import px

VERSAO = '1.0'
NOME_DO_PROGRAMA = 'MissionRewind'
TITULO = 'Mission Rewind'
AUTOR = 'Sheeerpha'
PLATAFORMAS = ('Steam', 'Epic', 'Outra')  # 'Outra' só aparece se houver save de pasta desconhecida

# Links de doação. Deixe '' para o botão aparecer como "em breve".
LINK_BUYMEACOFFEE = 'https://buymeacoffee.com/sheeerpha'
LINK_LIVEPIX = 'https://livepix.gg/sherpa'
# Link do repositório no GitHub. '' = "será adicionado em breve".
LINK_GITHUB = 'https://github.com/Sheeerpha/MissionRewind'
LINK_YOUTUBE = 'https://www.youtube.com/@sheeerpha'
URL_PROTECAO_RANSOMWARE = 'windowsdefender://RansomwareProtection'
# Easter egg do rodapé: amigos que ajudaram com testes, feedbacks e sugestões
AMIGOS = ('Sr.ª V.', 'F. M.', 'B. Z.')
CORACAO = '#e0475b'
NOME_BALAO = 'Mission Rewind'
JANELA_TIMELINE = 9      # quantas missões da história a linha do tempo mostra de uma vez


def caminho_do_programa():
    if getattr(sys, 'frozen', False):  # rodando como .exe
        return sys.executable
    return os.path.abspath(sys.argv[0])


def caminho_recurso(nome):
    """Arquivo que vai junto com o programa (dentro do .exe, ou ao lado do .py)."""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, nome)


def abrir_link(link):
    """Abre o link no navegador padrão."""
    import webbrowser
    webbrowser.open(link)


def nome_plataforma(plat):
    return t('plat_outra') if plat == 'Outra' else plat


def id_curto(texto):
    """76561198000000000 -> 7656…0000 (o suficiente para reconhecer a conta)."""
    return f'{texto[:4]}…{texto[-4:]}' if len(texto) > 12 else texto


def juntar_nomes(nomes):
    """['A', 'B', 'C'] -> 'A, B e C' (com o 'e' do idioma)."""
    nomes = list(nomes)
    if len(nomes) <= 1:
        return ''.join(nomes)
    return ', '.join(nomes[:-1]) + t('conjuncao_e') + nomes[-1]


def quando_relativo(dt):
    hora = f'{dt:%H:%M}'
    hoje = datetime.date.today()
    if dt.date() == hoje:
        return t('hoje_as', hora=hora)
    if dt.date() == hoje - datetime.timedelta(days=1):
        return t('ontem_as', hora=hora)
    return t('dia_as', data=idiomas.data(dt), hora=hora)


def numero(n):
    """293384 -> 293.384 (pt/es) ou 293,384 (en)."""
    texto = f'{n:,}'
    return texto if idiomas.atual() == 'en' else texto.replace(',', '.')


def rotulo(pai, texto='', estilo='texto', tamanho=10, negrito=False, fundo=None, **opcoes):
    """tk.Label com as cores do tema. estilo: 'texto', 'fraco', 'fraquinho', 'destaque', 'aviso', 'erro'."""
    cor = temas.cor(estilo) if estilo != 'texto' else temas.cor('texto')
    opcoes.setdefault('anchor', 'w')
    opcoes.setdefault('padx', 0)
    opcoes.setdefault('pady', 0)
    return tk.Label(pai, text=texto, bg=fundo or temas.cor('fundo'), fg=cor, bd=0,
                    font=temas.fonte(tamanho, 'bold') if negrito else temas.fonte(tamanho), **opcoes)


def _sem_acento(texto):
    import unicodedata
    return ''.join(ch for ch in unicodedata.normalize('NFD', texto.lower()) if unicodedata.category(ch) != 'Mn')


def img_ponto(widget, tipo, fundo):
    """Bolinha da linha do tempo: 'feito', 'atual', 'volta', 'alvo' ou 'futuro'."""
    c = temas.CORES[temas.atual()]
    laranja = c.get('voltar', c['aviso'])
    tam = {'alvo': px(30), 'volta': px(18), 'atual': px(18), 'feito': px(13), 'futuro': px(11)}[tipo]

    def fazer():
        p = comp.Pintura(tam, tam, fundo)
        m = tam / 2
        if tipo == 'alvo':
            p.ret(0.5, 0.5, tam - 0.5, tam - 0.5, px(7), laranja)
        elif tipo == 'volta':
            p.circulo(m, m, m - 0.5, c['sup'], borda=laranja, espessura=max(2, px(2)))
        elif tipo == 'atual':
            p.circulo(m, m, m - 0.5, c['sup'], borda=c['destaque'], espessura=max(2, px(2)))
        elif tipo == 'feito':
            p.circulo(m, m, m - 0.5, c['destaque'])
        else:
            p.circulo(m, m, m - 0.5, c['trilho'])
        return p
    return comp.guardar_imagem(widget, ('ponto', tipo, fundo, tam), fazer)


class Etapa:
    """Um passo da faixa de cima (Verificação · Save · Backup): círculo, nome pequeno e o valor.

    O conteúdo do passo (self.corpo) fica embaixo da faixa e só aparece quando o passo precisa
    de atenção ou quando a pessoa clica nele."""

    def __init__(self, faixa, detalhe, n, titulo, ao_clicar):
        c = temas.CORES[temas.atual()]
        self.sup = c['sup']
        self.n = n
        self.chip = tk.Frame(faixa, bg=self.sup, cursor='hand2')
        self.chip.eh_chip = True
        self.circulo = comp.Circulo(self.chip, n, fundo=self.sup, tam=px(22))
        self.circulo.grid(row=0, column=0, rowspan=2, padx=(0, px(9)))
        self.titulo = rotulo(self.chip, titulo, 'fraco', 8, fundo=self.sup)
        self.titulo.grid(row=0, column=1, sticky='w')
        self.direita = tk.Frame(self.chip, bg=self.sup)    # linha do valor (o selo do save entra aqui)
        self.direita.grid(row=1, column=1, sticky='w')
        self.valor = rotulo(self.direita, '', negrito=True, tamanho=10, fundo=self.sup)
        self.valor.pack(side='left')
        self.cadeado = rotulo(self.chip, '🔒', 'fraquinho', 8, fundo=self.sup)
        self.corpo = tk.Frame(detalhe, bg=self.sup)
        self.estado = None
        for w in (self.chip, self.circulo, self.titulo, self.direita, self.valor):
            w.bind('<Button-1>', lambda e: ao_clicar(self), add='+')

    def mostrar_valor(self, texto, cor=None):
        self.valor.config(text=texto, fg=cor or temas.cor('texto'))

    def definir(self, estado):
        """'feito', 'atual', 'aviso' ou 'travado'."""
        antes, self.estado = self.estado, estado
        self.circulo.definir('espera' if estado == 'travado' else estado)
        if estado == 'feito' and antes not in (None, 'feito'):
            piscar(self.chip, temas.cor('destaque_suave'), self.sup,
                   (self.chip, self.titulo, self.direita, self.valor))
        if estado == 'travado':
            self.cadeado.grid(row=0, column=2, sticky='w', padx=(px(4), 0))
            self.valor.config(fg=temas.cor('fraquinho'))
        else:
            self.cadeado.grid_remove()


class Cartao(tk.Frame):
    """Quadro com título pequeno em maiúsculas (e 🔒 quando travado): usado para os mapas."""

    def __init__(self, pai, titulo):
        c = temas.CORES[temas.atual()]
        super().__init__(pai, bg=c['sup'], highlightbackground=c['borda'], highlightthickness=1)
        self.sup = c['sup']
        cab = tk.Frame(self, bg=self.sup)
        cab.pack(fill='x', padx=px(14), pady=(px(12), 0))
        self.titulo = rotulo(cab, titulo.upper(), 'fraco', 9, negrito=True, fundo=self.sup)
        self.titulo.pack(side='left')
        self.cadeado = rotulo(cab, '🔒', 'fraquinho', 9, fundo=self.sup)
        self.direita = tk.Frame(cab, bg=self.sup)
        self.direita.pack(side='right')
        self.corpo = tk.Frame(self, bg=self.sup)
        self.corpo.pack(fill='both', expand=True, padx=px(4), pady=(px(6), px(6)))
        self.estado = None

    def definir(self, estado):
        """'feito', 'atual', 'aviso' ou 'travado'."""
        self.estado = estado
        self.titulo.config(fg=temas.cor('fraquinho') if estado == 'travado' else temas.cor('fraco'))
        if estado == 'travado':
            if not self.cadeado.winfo_manager():
                self.cadeado.pack(side='left', padx=(px(6), 0), after=self.titulo)
        else:
            self.cadeado.pack_forget()


class CampoBusca(tk.Frame):
    """Caixa "🔍 Buscar mapa…" (o texto de exemplo some ao clicar)."""

    def __init__(self, pai, exemplo, ao_mudar):
        c = temas.CORES[temas.atual()]
        fundo = c['sup2']
        super().__init__(pai, bg=fundo, highlightbackground=c['borda'], highlightthickness=1)
        tk.Label(self, text='🔍', bg=fundo, fg=c['fraco'], font=temas.fonte(9), bd=0).pack(
            side='left', padx=(px(8), px(4)))
        self.var = tk.StringVar()
        self.exemplo, self.ao_mudar, self.vazio = exemplo, ao_mudar, True
        self.entrada = tk.Entry(self, textvariable=self.var, bg=fundo, fg=c['fraquinho'], relief='flat', bd=0,
                                insertbackground=c['texto'], font=temas.fonte(10), width=12)
        self.entrada.pack(side='left', fill='x', expand=True, ipady=px(5), padx=(0, px(8)))
        self.var.set(exemplo)
        self.entrada.bind('<FocusIn>', self._entrar)
        self.entrada.bind('<FocusOut>', self._sair)
        self.entrada.bind('<Escape>', lambda e: (self.var.set(''), self.master.focus_set()))
        self.var.trace_add('write', lambda *a: self.vazio or self.ao_mudar())

    def texto(self):
        return '' if self.vazio else self.var.get().strip()

    def _entrar(self, _=None):
        if self.vazio:
            self.vazio = True
            self.var.set('')
            self.vazio = False
            self.entrada.config(fg=temas.cor('texto'))

    def _sair(self, _=None):
        if not self.var.get().strip():
            self.vazio = True
            self.var.set(self.exemplo)
            self.entrada.config(fg=temas.cor('fraquinho'))
            self.ao_mudar()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        temas.medir(self)
        try:
            self.iconbitmap(default=caminho_recurso('icone.ico'))   # ícone de todas as janelas
        except tk.TclError:
            pass
        larg = min(px(1300), self.winfo_screenwidth() - px(40))
        alt = min(px(960), self.winfo_screenheight() - px(90))
        self.withdraw()                 # só aparece depois de montada e no lugar (sem "pular" na tela)
        self.geometry(_no_centro_da_tela(self, larg, alt))
        self.minsize(min(px(980), larg), min(px(620), alt))
        self.raiz = core.pasta_do_programa_padrao()
        self.saves = []
        self.save_atual = None
        self.saves_visiveis = []
        self.mapas = {}
        self.mudados = {}                # mapa -> ids das missões mudadas por uma atualização do jogo
        self.dados_save = None           # core.Save aberto (para os planos de "voltar missões")
        self.perfil = None               # nível, XP e dinheiro do save
        self.nomes = None                # nomes das missões lidos do jogo ({idioma: {hash: nome}})
        self.bloqueado = False
        self.verificacao = None          # último resultado da "Verificação antes de começar"
        self.avisos_aceitos = False      # "Li o aviso e quero continuar" no passo 1
        self.save_confirmado = False     # "Sim, é este save" no passo 2
        self.backup_velho_aceito = False  # "Continuar com o backup de X dias" no passo 3
        self.modo = 'resetar'            # passo 5: 'resetar' (tudo) ou 'voltar' (missões da história)
        self.foco = None                 # mapa mostrado no painel (chave)
        self.n_voltar = 1
        self.modo_escolhido = False
        self.quantidade_escolhida = False   # mexeu na linha do tempo do "Voltar missões" (pulso)      # já clicou em "Resetar tudo" ou "Voltar missões" nesta abertura
        self._modos_mostrado = False     # tutorial "Resetar tudo × Voltar missões" já abriu nesta abertura
        self._modos_agendado = False
        self.avisos_discretos = []       # avisos que não atrapalham (limpeza de backups, sobras...)
        self.onedrive_fechado = None     # caminho do OneDrive, se a verificação o fechou (para reabrir)
        self.trocar_aberto = False       # painel "Trocar" (plataforma e save) aberto
        self.atualizacao = None          # (tag, link) se houver versão nova no GitHub
        self._agendados = []
        # enquanto a pessoa passa pelo "Antes de começar", verificação e tutorial, nenhum balão
        self.abrindo = self.mostrar_aviso_ao_abrir
        # pastas de save lembradas (config.json 'locais_saves'): as achadas sozinhas e as escolhidas à mão
        self.saves_manuais = [l['pasta'] for l in self._locais_lembrados() if l.get('origem') == 'manual']
        self.pastas_sumidas = []         # pastas lembradas que não existem mais (aviso + "Esquecer")
        self._mtime_missoes = None       # data do arquivo de missões lido por último
        self._ultima_releitura = 0.0
        # Etapa 7: mensagens (zoeira, dicas e achados raros) e o balão do canto
        self.zoeira = zoeira.Zoeira()
        self.balao = Balao(self)
        self.pulso = Pulso(self)            # moldura que pulsa no botão do próximo passo
        self.mexeu_nesta_abertura = False   # resetou/voltou/restaurou algo (lembrete na janela ao fechar)
        self.canal_no_fechar = False
        self._ditos = set()                 # mensagens de "uma vez por abertura" que já saíram
        self._cliques = []
        self._montar()
        if temas.TEXTO > 1:
            self._ajustar_tamanho_da_janela()
        self.bind('<FocusIn>', self._ao_voltar_para_a_janela, add='+')
        self.bind_all('<Button-1>', self._contar_cliques, add='+')
        self._digitado = ''
        self.bind_all('<KeyPress>', self._digitou, add='+')
        self.protocol('WM_DELETE_WINDOW', self.ao_fechar)
        self._mostrar_no_centro()          # aparece e pinta antes da verificação
        self._agendados.append(self.after(60, self.iniciar))

    # A janela principal aparece sozinha ao abrir (os testes desligam isto e chamam deiconify).
    aparecer_ao_abrir = True

    def _mostrar_no_centro(self):
        """Mostra a janela principal já montada, no meio da tela do Windows."""
        if not self.aparecer_ao_abrir:
            return
        try:
            self.update_idletasks()
            self.geometry(_no_centro_da_tela(self, self.winfo_width(), self.winfo_height()))
            self.deiconify()
            # pinta a janela já (a verificação, que demora meio segundo, vem logo depois); sem
            # isso a janela ficava um tempo em branco, parecendo pesada
            self.update_idletasks()
            self.update()
        except tk.TclError:
            pass

    def report_callback_exception(self, tipo, erro, tb):
        """Qualquer erro inesperado num botão vai para o log (e aparece na janela de erro)."""
        registro.log_erro('Erro inesperado na janela', erro)
        try:
            self.mostrar_erro(erro, 'Erro inesperado')
        except Exception:
            super().report_callback_exception(tipo, erro, tb)

    def destroy(self):
        for a in self._agendados:
            try:
                self.after_cancel(a)
            except tk.TclError:
                pass
        super().destroy()

    def iniciar(self):
        if self.registrar_como_unica:
            import instancia
            instancia.registrar_janela(self)
        self.verificar_permissao()
        self.procurar_saves()
        self.arrumar_ao_abrir()
        self.verificar_agora()
        if self.verificar_atualizacao_ao_abrir:
            self._consulta = atualizacao.Consulta(VERSAO)
            self._esperar_consulta(40)
        if self.ler_nomes_do_jogo:
            self.carregar_nomes()
        self._anotar_abertura()
        self._agendar_brilho()
        if self.pulso_ligado:
            self.pulso.ligar()
        self._agendados.append(self.after(300, self.mostrar_boas_vindas))
        self._agendados.append(self.after(900, self.balao_ao_abrir))

    # Consulta de versão nova no GitHub ao abrir (os testes desligam isto).
    verificar_atualizacao_ao_abrir = True
    # Guarda esta janela como "a aberta", para a segunda abertura trazê-la (os testes desligam isto).
    registrar_como_unica = True
    # Nomes das missões lidos do jogo instalado (os testes desligam isto).
    ler_nomes_do_jogo = True

    def _esperar_consulta(self, vezes):
        if self._consulta.pronto:
            self.mostrar_atualizacao(self._consulta.resultado)
            if self.atualizacao:
                self._janela_atualizacao_quando_livre(240)
        elif vezes > 0:
            self._agendados.append(self.after(500, lambda: self._esperar_consulta(vezes - 1)))

    def mostrar_atualizacao(self, resultado):
        """Faixa verde "Nova versão disponível" (some se não houver versão nova)."""
        if resultado is not None and not isinstance(resultado, atualizacao.Novidade):
            resultado = atualizacao.Novidade(*resultado)
        self.atualizacao = resultado
        if not resultado:
            self.faixa_update.pack_forget()
            return
        self.update_texto.config(text=t('update_disponivel', versao=resultado.tag))
        self.link_baixar.comando = self.abrir_janela_atualizacao
        self.faixa_update.pack(fill='x', pady=(0, px(8)), before=self.fim_avisos)

    def ignorar_atualizacao(self):
        """"Agora não": esconde a faixa só nesta abertura (na próxima, avisa de novo)."""
        self.mostrar_atualizacao(None)

    def abrir_janela_atualizacao(self):
        if self.atualizacao and not any(isinstance(w, JanelaAtualizacao) for w in self.winfo_children()):
            JanelaAtualizacao(self, self.atualizacao)

    def _janela_atualizacao_quando_livre(self, vezes):
        """Abre a janela de versão nova quando as outras (aviso, verificação...) tiverem fechado."""
        if any(isinstance(w, Janela) for w in self.winfo_children()):
            if vezes > 0:
                self._agendados.append(self.after(500, lambda: self._janela_atualizacao_quando_livre(vezes - 1)))
            return
        self.abrir_janela_atualizacao()

    # ---- pulso no botão do próximo passo
    # A moldura que pulsa aparece sozinha (os testes desligam isto; há um teste próprio).
    pulso_ligado = True

    def _alvo_do_pulso(self):
        """Onde a pessoa deve clicar agora (ou None): o botão do primeiro passo que falta; sem o
        botão à vista, o passo na faixa; com tudo pronto, a lista de mapas e o botão principal."""
        if self.janela_na_frente() or getattr(self, 'abrindo', False) or getattr(self, 'config_aberto', False):
            return None

        def livre(w):
            try:
                return _visivel(w) and (not hasattr(w, 'instate') or w.instate(['!disabled']))
            except tk.TclError:
                return False
        if self.bloqueado:            # Acesso Controlado: "Como liberar"
            bt = self.botoes_cfa[0] if self.botoes_cfa else None
            return bt if livre(bt) else None
        c1, c2, c3, c4 = self.cartoes
        if c1.estado in ('atual', 'aviso') and self.verificacao is None:
            return None               # ainda verificando
        for etapa, botoes in ((c1, (self.bt_li_aviso, self.link_detalhes)), (c2, (self.bt_e_este,)),
                              (c3, (self.bt_backup_save, self.bt_novo_backup))):
            if etapa.estado == 'travado':
                return None
            if etapa.estado in ('atual', 'aviso'):
                for bt in botoes:
                    if livre(bt):
                        return bt
                return etapa.chip if _visivel(etapa.chip) else None
        if c4.estado == 'atual':
            # primeiro a escolha "Resetar tudo / Voltar missões"; depois, a lista de mapas
            if not getattr(self, 'modo_escolhido', False) and _visivel(getattr(self, 'cartoes_modo', None)):
                return self.cartoes_modo
            return self.cartao_mapas if _visivel(self.cartao_mapas) else None
        if c4.estado == 'feito':
            # Voltar missões: primeiro a linha do tempo (quantas missões voltar), depois o botão laranja
            if self.modo == 'voltar' and not getattr(self, 'quantidade_escolhida', False)                     and _visivel(getattr(self, 'tl', None)):
                return self.tl
            bt = self.bt_voltar if self.modo == 'voltar' else self.bt_reset
            if livre(bt):
                return bt
        return None

    # ---- mensagens da 1.0 (balão do canto, zoeira e achados raros)
    # Os balões aparecem sozinhos (os testes podem desligar).
    baloes_ligados = True

    def falar(self, fala, livre=False, vezes=80, perto=None, acima=False):
        """Mostra a mensagem no balão, PERTO de onde a pessoa está mexendo: `perto` (um widget) ou,
        sem ele, o último lugar clicado na janela. livre=True espera as outras janelas fecharem."""
        if fala is None or not self.baloes_ligados:
            return
        perto = getattr(perto, 'chip', perto)        # passo da faixa: aponta para o chip dele
        if perto is None:
            perto = self._lugar_da_acao()
        perto = _linha_do_mapa(perto)
        menu = getattr(self, 'menu_config', None)
        if menu is not None and _dentro_de(perto, menu):
            perto = menu                     # opção do menu ⚙: o balão fica ao lado do menu inteiro
        # com qualquer janela aberta na frente, o balão espera (senão fica escondido atrás dela)
        # recado que estava esperando (livre=True) não tira outro balão da tela: espera ele acabar
        # (antes, na abertura, dois saíam juntos e o primeiro só piscava)
        ocupado = livre and getattr(self.balao, 'janela', None) is not None
        if self.janela_na_frente() or getattr(self, 'abrindo', False) or ocupado:
            if vezes > 0:
                self._agendados.append(self.after(500, lambda: self.falar(fala, True, vezes - 1, perto, acima)))
            return
        if fala.estilo == 'raro' and fala.codigo in zoeira.TODOS_RAROS and not getattr(fala, 'selo', None):
            self._preparar_raro(fala)
        try:
            self.balao.mostrar(fala, perto, acima=acima)
        except tk.TclError:
            pass

    def janela_na_frente(self):
        try:
            return any(isinstance(w, Janela) and w.winfo_exists() for w in self.winfo_children())
        except tk.TclError:
            return False

    def _lugar_da_acao(self):
        """Onde a pessoa acabou de mexer: o último clique (até 3 s atrás) na janela principal; com o
        menu de configurações aberto, o menu."""
        w, quando = getattr(self, '_ultimo_clique', (None, 0))
        if w is not None and time.monotonic() - quando < 3.0 and _visivel(w):
            return w
        if _visivel(getattr(self, 'menu_config', None)):
            return self.menu_config
        return None

    def _preparar_raro(self, fala):
        """Guarda o achado na coleção, põe o selo "Novo · n de 16" e, no primeiro, explica o que é."""
        novo = zoeira.anotar_achado(fala.codigo)
        n, total = len(zoeira.achados()), len(zoeira.TODOS_RAROS)
        selo = t('balao_n_de', n=n, total=total)
        fala.selo = (t('balao_novo') + ' · ' + selo) if novo else selo
        fala.colecao = True
        if novo and n == 1:
            texto = self.zoeira.texto('Q01', n=n, total=total)
            if texto:
                dica = zoeira.Fala('Q01', texto, 'dica')
                dica.rotulo = t('balao_psiu')
                self.balao.depois = dica

    def uma_vez(self, nome):
        """True só na primeira vez nesta abertura (para mensagens que não podem repetir)."""
        if nome in self._ditos:
            return False
        self._ditos.add(nome)
        return True

    def _anotar_abertura(self):
        """Primeira abertura, versão nova, dias sem abrir e onde vai o recado do canal."""
        cfg = idiomas.ler_config()
        self.primeira_abertura = not cfg.get('aberturas')
        hoje = datetime.date.today()
        try:
            ultima = datetime.date.fromisoformat(cfg.get('ultima_abertura', ''))
            self.dias_sem_abrir = (hoje - ultima).days
        except ValueError:
            self.dias_sem_abrir = 0
        antes = cfg.get('ultima_versao')
        self.versao_nova = VERSAO.split(' ')[0] if antes and antes != VERSAO else None
        self.onde_canal = None if self.primeira_abertura else self.zoeira.onde_vai_o_canal()
        if self.primeira_abertura:
            idiomas.salvar_config(aberturas=1)
        self.canal_no_fechar = self.onde_canal == 'fechar'
        idiomas.salvar_config(ultima_abertura=hoje.isoformat(), ultima_versao=VERSAO)

    def balao_ao_abrir(self):
        """Um balão por abertura (menos na primeira): versão nova, recado do canal ou o baralho."""
        if getattr(self, 'primeira_abertura', True):
            return
        if self.onde_canal == 'abrir' and not self.versao_nova:
            fala = self.zoeira.canal() or self.zoeira.ao_abrir(dias_sem_abrir=self.dias_sem_abrir)
        else:
            fala = self.zoeira.ao_abrir(dias_sem_abrir=self.dias_sem_abrir, versao_nova=self.versao_nova)
        self.falar(fala, livre=True)

    def _contar_cliques(self, evento):
        """Achado raro: 3 cliques bem rápidos na janela principal."""
        if getattr(self, '_arrastando_tl', False) and evento.widget is not getattr(self, 'tl', None):
            self._soltou_timeline()
        try:
            if evento.widget.winfo_toplevel() is not self:
                return
        except (AttributeError, tk.TclError):
            return
        agora = time.monotonic()
        self._ultimo_clique = (evento.widget, agora)
        self._cliques = [c for c in self._cliques if agora - c < 1.0] + [agora]
        if len(self._cliques) >= 3 and self.uma_vez('cliques'):
            self.falar(self.zoeira.cliques_rapidos())

    def passar_no_coracao(self, dentro):
        """♥ do rodapé: pulsa maior e caem coraçõezinhos enquanto o mouse está em cima."""
        self._no_coracao = dentro
        try:
            self.coracao.config(fg=CORACAO if dentro else temas.cor('fraquinho'))
        except tk.TclError:
            return
        if dentro and not temas.menos_animacoes():
            chover_coracoes(self)            # se já está chovendo, a mesma chuva continua
            if not getattr(self, '_pulsando', False):
                self._pulsando = True
                self._pulsar_coracao(0)

    def _pulsar_coracao(self, i):
        if not getattr(self, '_no_coracao', False):
            self._pulsando = False
            try:
                self.coracao.config(font=temas.fonte(10))
            except tk.TclError:
                pass
            return
        try:
            tamanhos = (10, 11, 13, 14, 13, 11)
            self.coracao.config(font=temas.fonte(tamanhos[i % len(tamanhos)]))
        except tk.TclError:
            return
        self._root().after(140, lambda: self._pulsar_coracao(i + 1))

    # ---- modo dev (escondido): digitar a palavra secreta em qualquer lugar da janela
    PALAVRA_DEV = 'sherpadev'

    def _digitou(self, evento):
        ch = (getattr(evento, 'char', '') or '').lower()
        if not ch or not ch.isprintable():
            return
        self._digitado = (self._digitado + ch)[-len(self.PALAVRA_DEV):]
        if self._digitado == self.PALAVRA_DEV:
            self._digitado = ''
            self.abrir_modo_dev()

    def abrir_modo_dev(self):
        if self.save_atual is None or any(isinstance(w, JanelaDev) for w in self.winfo_children()):
            return
        registro.log('Modo dev aberto.')
        JanelaDev(self)

    def avancar_missoes(self, chave, n, parent=None):
        """Modo dev: conclui as próximas n missões da história do mapa (com backup antes)."""
        if not self._pode_alterar(parent):
            return False
        try:
            self.dados_save = core.Save.abrir(self.save_atual.arquivo)
            b = avancar.avancar_missoes(self.save_atual, chave, n, self.raiz)
        except (OSError, core.ErroSave) as e:
            self.mostrar_erro(e, 'Avançar missões (modo dev)', prefixo='nao_foi_possivel_voltar')
            self.recarregar()
            return False
        self.mexeu_nesta_abertura = True
        self.recarregar()
        self.avisar_resultado(b)
        return True

    def abrir_hall(self):
        self._no_coracao = False
        if not any(isinstance(w, JanelaHall) for w in self.winfo_children()):
            JanelaHall(self)

    # A janela "ao fechar" aparece (os testes desligam isto).
    janela_ao_fechar = True

    def ao_fechar(self):
        """X da janela principal: às vezes a janela de despedida; com a zoeira desligada, fecha direto."""
        if self.janela_ao_fechar and not any(isinstance(w, JanelaFechar) for w in self.winfo_children()) \
                and zoeira.deve_mostrar_janela_ao_fechar():
            JanelaFechar(self)
            return
        self.destroy()

    # ---- nomes das missões (do jogo instalado)
    def carregar_nomes(self, pasta_jogo=None):
        hashes = sorted({m[4] for d in voltar.dados().values() for m in d['missoes'] if m[4]})
        self._consulta_nomes = jogo.Consulta(hashes, pasta_jogo)
        self._esperar_nomes(120)

    def _esperar_nomes(self, vezes):
        if self._consulta_nomes.pronto:
            self.nomes = self._consulta_nomes.resultado
            self.atualizar_painel()
            self.lista.atualizar_dicas()
        elif vezes > 0:
            self._agendados.append(self.after(250, lambda: self._esperar_nomes(vezes - 1)))

    def escolher_pasta_jogo(self):
        pasta = filedialog.askdirectory(title=t('titulo_escolher_jogo'))
        if not pasta:
            return
        valida = jogo.pasta_valida(os.path.normpath(pasta))
        if not valida:
            messagebox.showerror(TITULO, t('pasta_jogo_invalida'))
            return
        idiomas.salvar_config(pasta_jogo=valida)
        self.carregar_nomes(valida)

    def nome_missao(self, plano, m):
        """Nome da missão no idioma do programa, ou 'Missão N da história'."""
        if self.nomes:
            nome = self.nomes.get(idiomas.atual(), {}).get(m.nome_hash) or self.nomes.get('en', {}).get(m.nome_hash)
            if nome:
                return nome
        if m.tipo == 'M' and m in plano.historia:
            return t('missao_historia_n', n=plano.posicao(m))
        return t('missao_sem_nome')

    def arrumar_ao_abrir(self):
        """Guarda sobras de restaurações anteriores e aplica os limites de backups.
        Nada disso bloqueia o programa: o que não der certo vira um aviso discreto."""
        self.avisos_discretos = []
        if self.save_atual is None or self.bloqueado:
            self.mostrar_avisos_discretos()
            return
        for r in core.recolher_sobras(self.save_atual, self.raiz):
            if r.situacao in ('guardada', 'copiada'):
                self.avisos_discretos.append(t('aviso_sobra_guardada', titulo=core.titulo_do_backup_save('sobra')))
            elif r.situacao == 'falhou':
                self.avisos_discretos.append(t('aviso_sobra_falhou'))
        falhas = core.limpar_excesso_de_backups(self.save_atual, self.raiz)
        if falhas:
            self.avisos_discretos.append(t('aviso_limpeza_falhou', n=len(falhas)))
        self.mostrar_avisos_discretos()
        self.recarregar()

    # O aviso "Antes de começar" aparece toda vez que o programa abre (os testes desligam isto).
    mostrar_aviso_ao_abrir = True

    def mostrar_boas_vindas(self):
        """Ao abrir: o aviso "Antes de começar" (sempre), depois a verificação (só se algo
        precisar ser resolvido) e por fim a introdução (só na primeira vez)."""
        if any(isinstance(w, (JanelaAviso, JanelaIntro, JanelaVerificacao)) for w in self.winfo_children()):
            return  # já está aberta
        if self.mostrar_aviso_ao_abrir:
            JanelaAviso(self, depois=self._depois_do_aviso)
        else:
            self._depois_do_aviso()

    # A janela de verificação abria sozinha toda vez que o programa abria; agora não abre mais.
    verificacao_ao_abrir = False

    def _depois_do_aviso(self):
        # (pedido do usuário) a verificação NÃO abre sozinha depois do "Antes de começar": o passo 1
        # da faixa mostra o estado e o botão "Ver detalhes" pulsa para chamar a atenção.
        if self.verificacao is not None and self.verificacao_ao_abrir:
            JanelaVerificacao(self, 'info', self.verificacao, depois=self._intro_se_primeira_vez)
        else:
            self._intro_se_primeira_vez()

    # Os tutoriais abrem sozinhos nos momentos certos (os testes desligam isto).
    tutoriais_automaticos = True

    def _intro_se_primeira_vez(self):
        """Tutorial "Como usar": abre sozinho só na primeira vez (depois, pelo botão "Como usar")."""
        if self.tutoriais_automaticos and JanelaIntro.mostrar_sozinho():
            self.mostrar_intro()
        self._agendados.append(self.after(600, self._fim_da_abertura))

    def _fim_da_abertura(self):
        """Libera os balões só quando não há mais nenhuma janela da abertura na frente."""
        if self.janela_na_frente():
            self._agendados.append(self.after(500, self._fim_da_abertura))
            return
        self.abrindo = False

    def _modos_se_preciso(self):
        """Tutorial "Resetar tudo × Voltar missões": só na primeira vez em que o mapa é liberado."""
        if self._modos_mostrado or not self.tutoriais_automaticos or not JanelaModos.mostrar_sozinho():
            self._modos_agendado = False
            return
        if any(isinstance(w, Janela) for w in self.winfo_children()):
            self._agendados.append(self.after(800, self._modos_se_preciso))   # espera a outra janela fechar
            return
        self._modos_agendado = False
        if self.liberado(4):
            self._modos_mostrado = True
            self.mostrar_modos()

    def _desfazer_depois_da_mudanca(self, janela_pronto=None):
        """Tutorial "Como desfazer": depois da primeira mudança (após a tela "Pronto!")."""
        if not self.tutoriais_automaticos or not JanelaComoDesfazer.mostrar_sozinho():
            return
        if janela_pronto is not None and janela_pronto.winfo_exists():
            self.wait_window(janela_pronto)
        if not any(isinstance(w, (JanelaRestaurar, JanelaComoDesfazer)) for w in self.winfo_children()):
            self.mostrar_como_desfazer()

    def mostrar_intro(self):
        if not any(isinstance(w, JanelaIntro) for w in self.winfo_children()):
            JanelaIntro(self)

    def mostrar_modos(self):
        if not any(isinstance(w, JanelaModos) for w in self.winfo_children()):
            JanelaModos(self)

    # ----------------------------------------------------------------- tela
    def _montar(self):
        temas.aplicar(self)
        temas.preparar_janela(self)
        self.title(t('titulo_janela', versao=VERSAO))
        c = temas.CORES[temas.atual()]

        # Rodapé (empacotado primeiro, embaixo, para nunca sumir quando a janela encolhe)
        rodape = self.rodape = ttk.Frame(self)
        rodape.pack(side='bottom', fill='x', pady=(px(6), px(10)))
        centro = ttk.Frame(rodape)
        centro.pack()
        fraquinho = temas.cor('fraquinho')
        self.credito = rotulo(centro, t('credito', autor=AUTOR, versao=VERSAO), 'fraquinho', 9)
        self.credito.pack(side='left')
        if LINK_GITHUB:
            self.link_github = comp.Link(centro, 'GitHub', lambda: abrir_link(LINK_GITHUB), tamanho=9,
                                         cor=fraquinho)
            self.link_github.pack(side='left', padx=(px(14), 0))
        if LINK_YOUTUBE:
            self.link_youtube = comp.Link(centro, t('link_youtube'), lambda: abrir_link(LINK_YOUTUBE), tamanho=9,
                                          cor=fraquinho)
            self.link_youtube.pack(side='left', padx=(px(14), 0))
        self.link_sugestao = comp.Link(centro, t('link_sugestao'), lambda: JanelaSugestao(self), tamanho=9,
                                       cor=fraquinho)
        self.link_sugestao.pack(side='left', padx=(px(14), 0))
        self.pilula_apoio = comp.Pilula(centro, t('pilula_apoiar'), lambda: JanelaApoio(self))
        self.pilula_apoio.pack(side='left', padx=(px(14), 0))
        # Easter egg: coraçãozinho de agradecimento aos amigos que ajudaram
        lado = int(px(24) * temas.TEXTO)
        caixa_coracao = tk.Frame(centro, width=lado, height=lado, bg=temas.cor('fundo'))
        caixa_coracao.pack(side='left', padx=(px(12), 0))
        caixa_coracao.pack_propagate(False)
        self.coracao = rotulo(caixa_coracao, '♥', 'fraquinho', 10, cursor='hand2', anchor='center')
        self.coracao.place(relx=0.5, rely=0.5, anchor='center')
        self.coracao.bind('<Enter>', lambda e: self.passar_no_coracao(True), add='+')
        self.coracao.bind('<Leave>', lambda e: self.passar_no_coracao(False), add='+')
        self.coracao.bind('<Button-1>', lambda e: self.abrir_hall(), add='+')

        # Quadro "Precisa desfazer?" (sempre liberado), logo acima do rodapé
        self._montar_desfazer()

        # Topo: ícone, nome e Ajuda · Configurações · Sobre
        topo = ttk.Frame(self)
        topo.pack(fill='x', padx=px(26), pady=(px(14), px(10)))
        self.logo = self._imagem_do_icone(px(40))
        if self.logo is not None:
            tk.Label(topo, image=self.logo, bg=temas.cor('fundo'), bd=0).pack(side='left', padx=(0, px(12)))
        nome = ttk.Frame(topo)
        nome.pack(side='left', fill='x', expand=True)
        rotulo(nome, t('cabecalho'), negrito=True, tamanho=16).pack(anchor='w')
        # frase do app embaixo do nome (é longa: quebra a linha antes dos botões da direita)
        self.subtitulo = rotulo(nome, t('subtitulo'), 'fraquinho', 9, wraplength=px(560), justify='left')
        self.subtitulo.pack(anchor='w')
        util = ttk.Frame(topo)
        util.pack(side='right')
        # "Como usar" em destaque (pílula verde); Configurações e Sobre mais discretos
        self.bt_ajuda = comp.Pilula(util, t('link_como_usar'), self.mostrar_intro, icone='?', tom='destaque')
        self.bt_config = comp.Link(util, '⚙ ' + t('bt_configuracoes'), self.alternar_config, sublinhado=False)
        self.bt_sobre = comp.Link(util, 'ⓘ ' + t('bt_sobre'), lambda: JanelaSobre(self), sublinhado=False)
        for w in (self.bt_ajuda, self.bt_config, self.bt_sobre):
            w.pack(side='left', padx=(px(22), 0))
        self._montar_config()

        # Avisos de largura total: versão nova, avisos discretos e a faixa do Windows Defender
        self.avisos = ttk.Frame(self)
        self.avisos.pack(fill='x', padx=px(26))
        self.faixa_update = tk.Frame(self.avisos, bg=c['destaque_suave'], highlightbackground=c['destaque'],
                                     highlightthickness=1)
        self.update_texto = rotulo(self.faixa_update, '', 'destaque', 10, negrito=True, fundo=c['destaque_suave'])
        self.update_texto.pack(side='left', padx=(px(14), px(14)), pady=px(7))
        self.link_ignorar = comp.Link(self.faixa_update, t('link_agora_nao'), self.ignorar_atualizacao,
                                      fundo=c['destaque_suave'])
        self.link_ignorar.pack(side='right', padx=(px(10), px(14)))
        self.link_baixar = comp.Link(self.faixa_update, t('link_ver_atualizar'), None, forte=True, fundo=c['destaque_suave'],
                                     negrito=True)
        self.link_baixar.pack(side='right', padx=px(6))
        self.aviso_discreto = rotulo(self.avisos, '', 'aviso', 9, justify='left', anchor='w', wraplength=px(1000))
        self._montar_faixa(self.avisos)
        self.fim_avisos = ttk.Frame(self.avisos)
        self.fim_avisos.pack(fill='x')

        # Faixa dos passos: Verificação · Seu save · Backup completo (e "Trocar save")
        sup = c['sup']
        self.faixa_passos = tk.Frame(self, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        self.faixa_passos.pack(fill='x', padx=px(26), pady=(0, px(12)))
        linha = tk.Frame(self.faixa_passos, bg=sup)
        linha.pack(fill='x', padx=px(16), pady=px(10))
        self.detalhe = tk.Frame(self.faixa_passos, bg=sup)    # conteúdo do passo aberto
        tk.Frame(self.detalhe, bg=c['borda'], height=1).pack(fill='x')
        self.etapa_aberta = None
        self.cartoes = []
        for i, (titulo, montar) in enumerate(((t('p1_titulo'), self._passo_verificacao),
                                             (t('p2_titulo'), self._passo_save),
                                             (t('p3_titulo'), self._passo_backup))):
            if i:
                tk.Frame(linha, bg=c['borda'], width=1).pack(side='left', fill='y', padx=px(16))
            etapa = Etapa(linha, self.detalhe, i + 1, titulo, self.clicar_etapa)
            etapa.chip.pack(side='left')
            self.cartoes.append(etapa)
            montar(etapa)
        self.link_trocar = comp.Link(linha, t('link_trocar_save'), lambda: self.alternar_trocar(), fundo=sup,
                                     tamanho=10, forte=True, sublinhado=False, negrito=True)

        # Corpo: mapas à esquerda, painel do mapa à direita
        corpo = ttk.Frame(self)
        corpo.pack(fill='both', expand=True, padx=px(26))
        corpo.columnconfigure(0, minsize=int(px(390) * (1 + (temas.TEXTO - 1) * 0.9)))
        corpo.columnconfigure(1, weight=1)
        corpo.rowconfigure(0, weight=1)
        cartao_mapas = Cartao(corpo, t('mapas_titulo'))
        cartao_mapas.grid(row=0, column=0, sticky='nsew', padx=(0, px(16)))
        self.cartoes.append(cartao_mapas)
        self._passo_mapas(cartao_mapas)
        self.painel = tk.Frame(corpo, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        self.painel.grid(row=0, column=1, sticky='nsew')
        self._montar_painel(self.painel)
        self.atualizar_passos()

    def _imagem_do_icone(self, tam):
        try:
            from PIL import Image, ImageTk
            with Image.open(caminho_recurso('icone.ico')) as img:
                img.size = max(img.ico.sizes())
                return ImageTk.PhotoImage(img.convert('RGBA').resize((tam, tam), Image.LANCZOS), master=self)
        except Exception:
            return None

    def _montar_config(self):
        """Menu de ⚙ Configurações (por enquanto: idioma, tema, logs e pasta de backups)."""
        c = temas.CORES[temas.atual()]
        sup = c['sup']
        self.menu_config = tk.Frame(self, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        grade = tk.Frame(self.menu_config, bg=sup)
        grade.pack(padx=px(16), pady=px(12))
        rotulo(grade, t('cfg_idioma'), 'fraco', 9, fundo=sup).grid(row=0, column=0, sticky='w', pady=px(4))
        self.combo_idioma = comp.SeletorIdioma(grade, idiomas.IDIOMAS, idiomas.atual(), self._escolher_idioma,
                                               fundo=sup)
        self.combo_idioma.grid(row=0, column=1, sticky='w', padx=(px(16), 0))
        # Aparência: estilo (Prancheta, Lodge, Rewind, Diário) e tema claro/escuro
        rotulo(grade, t('cfg_aparencia'), 'fraco', 9, fundo=sup).grid(row=1, column=0, sticky='nw', pady=px(4))
        aparencia = tk.Frame(grade, bg=sup)
        aparencia.grid(row=1, column=1, sticky='w', padx=(px(16), 0), pady=px(4))
        linha_ap = tk.Frame(aparencia, bg=sup)
        linha_ap.pack(anchor='w')
        self.seletor_estilo = comp.SeletorIdioma(
            linha_ap, {k: t('estilo_' + k) for k in temas.ESTILOS}, temas.estilo(), self.mudar_estilo, fundo=sup)
        if len(temas.ESTILOS) > 1:          # com um estilo só, não há o que escolher
            self.seletor_estilo.pack(side='left', padx=(0, px(14)))
        self.bt_tema = comp.Link(linha_ap, t('bt_tema_claro') if temas.atual() == 'escuro' else t('bt_tema_escuro'),
                                 self.alternar_tema, sublinhado=False, fundo=sup)
        self.bt_tema.pack(side='left')
        self.estilo_desc = rotulo(aparencia, t('estilo_desc_' + temas.estilo()), 'fraquinho', 8, fundo=sup,
                                  wraplength=px(250), justify='left')
        self.estilo_desc.pack(anchor='w', pady=(px(2), 0))
        # Acessibilidade
        tk.Frame(grade, bg=c['borda'], height=1).grid(row=2, column=0, columnspan=2, sticky='ew', pady=px(8))
        rotulo(grade, t('cfg_acessibilidade').upper(), 'fraco', 8, negrito=True, fundo=sup).grid(
            row=3, column=0, columnspan=2, sticky='w')
        rotulo(grade, t('cfg_tamanho_texto'), 'fraco', 9, fundo=sup).grid(row=4, column=0, sticky='w', pady=px(4))
        tamanhos = tk.Frame(grade, bg=sup)
        tamanhos.grid(row=4, column=1, sticky='w', padx=(px(16), 0))
        self.links_texto = {}
        for v in temas.TAMANHOS_TEXTO:
            escolhido = temas.ACESSIBILIDADE['texto'] == v
            link = comp.Link(tamanhos, f'{v}%', lambda v=v: self.mudar_acessibilidade(texto=v), fundo=sup,
                             forte=escolhido, negrito=escolhido, sublinhado=not escolhido)
            link.pack(side='left', padx=(0, px(10)))
            self.links_texto[v] = link
        # Daltonismo: 5 opções; embaixo, o que o tipo escolhido significa e as 4 cores que o programa usa
        rotulo(grade, t('cfg_daltonismo'), 'fraco', 9, fundo=sup).grid(row=5, column=0, sticky='w', pady=px(4))
        tipo = temas.daltonismo()
        self.seletor_daltonismo = comp.SeletorIdioma(
            grade, {k: t('dalt_' + k) for k in temas.TIPOS_DALTONISMO}, tipo,
            lambda k: self.mudar_acessibilidade(daltonismo=k), fundo=sup)
        self.seletor_daltonismo.grid(row=5, column=1, sticky='w', padx=(px(16), 0))
        explica = tk.Frame(grade, bg=sup)
        explica.grid(row=6, column=0, columnspan=2, sticky='w', pady=(0, px(4)))
        amostra = tk.Frame(explica, bg=sup)
        amostra.pack(anchor='w')
        for chave in ('destaque', 'voltar', 'aviso', 'erro'):
            tk.Label(amostra, text='●', bg=sup, fg=c[chave], font=temas.fonte(11)).pack(side='left',
                                                                                     padx=(0, px(2)))
        self.dalt_desc = rotulo(explica, t('dalt_desc_' + tipo), 'fraquinho', 8, fundo=sup, wraplength=px(270),
                                justify='left')
        self.dalt_desc.pack(anchor='w')
        tk.Frame(grade, bg=c['borda'], height=1).grid(row=15, column=0, columnspan=2, sticky='ew', pady=px(8))
        self.var_zoeira = tk.BooleanVar(value=zoeira.ligada())
        ttk.Checkbutton(grade, text=t('cfg_zoeira'), variable=self.var_zoeira, style='Sup.TCheckbutton',
                        command=lambda: self.mudar_zoeira(self.var_zoeira.get())).grid(
            row=16, column=0, columnspan=2, sticky='w', pady=px(2))
        rotulo(grade, t('cfg_zoeira_dica'), 'fraquinho', 8, fundo=sup, wraplength=px(270), justify='left').grid(
            row=17, column=0, columnspan=2, sticky='w')
        self.vars_acess = {}
        for i, (chave, texto) in enumerate((('contraste', t('cfg_contraste')),
                                            ('menos_animacoes', t('cfg_animacoes')),
                                            ('fonte_simples', t('cfg_fonte_simples')))):
            var = tk.BooleanVar(value=bool(temas.ACESSIBILIDADE[chave]))
            self.vars_acess[chave] = var
            ttk.Checkbutton(grade, text=texto, variable=var, style='Sup.TCheckbutton',
                            command=lambda k=chave, v=var: self.mudar_acessibilidade(**{k: v.get()})).grid(
                row=7 + i, column=0, columnspan=2, sticky='w', pady=px(2))
        rotulo(grade, t('cfg_acess_dica'), 'fraquinho', 8, fundo=sup, wraplength=px(270), justify='left').grid(
            row=10, column=0, columnspan=2, sticky='w', pady=(px(4), 0))
        tk.Frame(grade, bg=c['borda'], height=1).grid(row=11, column=0, columnspan=2, sticky='ew', pady=px(8))
        self.bt_logs = comp.Link(grade, '📄 ' + t('cfg_logs'), lambda: (self.alternar_config(False),
                                                                        self.abrir_logs()),
                                 sublinhado=False, fundo=sup)
        self.bt_logs.grid(row=12, column=0, columnspan=2, sticky='w', pady=px(3))
        self.link_cfg_backups = comp.Link(grade, '🗂 ' + t('cfg_pasta_backups'),
                                          lambda: (self.alternar_config(False), self.abrir_pasta_backups()),
                                          sublinhado=False, fundo=sup)
        self.link_cfg_backups.grid(row=13, column=0, columnspan=2, sticky='w', pady=px(3))
        self.link_limpar_cache = comp.Link(grade, '🧹 ' + t('cfg_limpar_cache'),
                                           lambda: (self.alternar_config(False), JanelaLimparCache(self)),
                                           sublinhado=False, fundo=sup, cor=temas.cor('fraco'), tamanho=9)
        self.link_limpar_cache.grid(row=14, column=0, columnspan=2, sticky='w', pady=px(3))
        self.config_aberto = False
        self.bind('<Escape>', lambda e: self.alternar_config(False), add='+')
        if not getattr(self, '_clique_fora_ligado', False):    # só uma vez (a janela é remontada)
            self._clique_fora_ligado = True
            self.bind_all('<Button-1>', self._clique_fora_do_config, add='+')

    def alternar_config(self, abrir=None):
        self.config_aberto = (not self.config_aberto) if abrir is None else abrir
        if self.config_aberto:
            self.update_idletasks()
            x = self.bt_config.winfo_rootx() - self.winfo_rootx()
            x = max(px(10), min(x, self.winfo_width() - self.menu_config.winfo_reqwidth() - px(26)))
            y = self.bt_config.winfo_rooty() - self.winfo_rooty() + self.bt_config.winfo_height() + px(6)
            self.menu_config.place(x=x, y=y)
            self.menu_config.lift()
        else:
            self.menu_config.place_forget()

    def _clique_fora_do_config(self, evento):
        if not getattr(self, 'config_aberto', False):
            return
        w = evento.widget
        while w is not None:
            if w in (self.menu_config, self.bt_config):
                return
            w = getattr(w, 'master', None)
        self.alternar_config(False)

    def mudar_acessibilidade(self, **opcoes):
        """Opções de acessibilidade: salva, remonta a janela e deixa o menu aberto para ver o resultado."""
        antes = temas.TEXTO
        temas.definir_acessibilidade(**opcoes)
        self.reconstruir()
        if temas.TEXTO > antes:
            self._ajustar_tamanho_da_janela()
        self.update_idletasks()
        self.alternar_config(True)
        fala = None
        if opcoes.get('texto', 100) > 100:
            fala = self.zoeira.configuracao('L10')
        elif opcoes.get('contraste'):
            fala = self.zoeira.configuracao('L11')
        elif opcoes.get('menos_animacoes'):
            fala = self.zoeira.configuracao('L12')
        elif 'daltonismo' in opcoes:
            tipo = opcoes['daltonismo']
            fala = self.zoeira.daltonismo_mudou(tipo, t('dalt_' + tipo) if tipo else '')
        self.falar(fala)

    def mudar_zoeira(self, ligada):
        """⚙ Configurações > Zoeira: com ela desligada ficam só as mensagens que explicam."""
        zoeira.definir(ligada)
        self.falar(self.zoeira.configuracao('L14' if ligada else 'L13'))

    def _ajustar_tamanho_da_janela(self):
        """Com texto maior, a janela cresce (até caber na tela)."""
        fator = 1 + (temas.TEXTO / temas.BASE_TEXTO - 1) * 0.7
        larg = min(int(px(1300) * fator), self.winfo_screenwidth() - px(40))
        alt = min(int(px(960) * fator), self.winfo_screenheight() - px(90))
        if self.winfo_width() < larg or self.winfo_height() < alt:
            self.geometry(_no_centro_da_tela(self, max(larg, self.winfo_width()), max(alt, self.winfo_height())))

    def _escolher_idioma(self, cod):
        self.alternar_config(False)
        self.trocar_idioma(cod)

    def clicar_etapa(self, etapa):
        """Clique num passo da faixa: abre (ou fecha) o conteúdo dele embaixo."""
        if etapa.estado == 'travado':
            return
        if self.etapa_aberta is etapa or (self.etapa_aberta is None and self._etapa_mostrada() is etapa):
            if etapa.estado in ('atual', 'aviso'):
                # passo que ainda falta fazer (ex.: confirmar o save): não some, só pisca para chamar atenção
                piscar(etapa.chip, temas.cor('aviso_suave'), etapa.sup,
                       (etapa.chip, etapa.titulo, etapa.direita, etapa.valor))
                self.etapa_aberta = etapa
                self._esconder_etapa = None
                self._mostrar_detalhe()
                return
            self.etapa_aberta = None
            if self.trocar_aberto:
                self.alternar_trocar(False)
            self._esconder_etapa = etapa
        else:
            self.etapa_aberta = etapa
            self._esconder_etapa = None
        self._mostrar_detalhe()

    def _etapa_mostrada(self):
        """Passo cujo conteúdo aparece: o que a pessoa abriu ou o primeiro que precisa de atenção."""
        if self.etapa_aberta is not None:
            return self.etapa_aberta
        for etapa in self.cartoes[:3]:
            if etapa.estado in ('atual', 'aviso') and etapa is not getattr(self, '_esconder_etapa', None):
                return etapa
        return None

    def _mostrar_detalhe(self):
        mostrar = self._etapa_mostrada()
        for etapa in self.cartoes[:3]:
            if etapa is not mostrar:
                etapa.corpo.pack_forget()
            etapa.titulo.config(fg=temas.cor('destaque') if etapa is mostrar else temas.cor('fraco'),
                                font=temas.fonte(8, 'bold') if etapa is mostrar else temas.fonte(8))
        if mostrar is None:
            self.detalhe.pack_forget()
            return
        if not mostrar.corpo.winfo_manager():
            mostrar.corpo.pack(fill='x', padx=px(18), pady=(px(10), px(12)))
        if not self.detalhe.winfo_manager():
            self.detalhe.pack(fill='x')

    @property
    def passos(self):
        """(passo, círculo) de cada passo (nome antigo, usado pelos testes)."""
        return [(c, getattr(c, 'circulo', None)) for c in self.cartoes] + [(self.painel, self.circulo5)]

    def _montar_faixa(self, pai):
        c = temas.CORES[temas.atual()]
        bg = c['aviso_suave']
        self.faixa = tk.Frame(pai, bg=bg, highlightbackground=c['aviso_borda'], highlightthickness=1)
        icone = comp.Circulo(self.faixa, '!', fundo=bg, tam=px(30))
        icone.definir('aviso')
        icone.grid(row=0, column=0, rowspan=3, sticky='n', padx=(px(16), px(12)), pady=px(14))
        self.faixa_titulo = rotulo(self.faixa, '', negrito=True, tamanho=10, fundo=bg, anchor='w', justify='left')
        self.faixa_titulo.grid(row=0, column=1, sticky='w', pady=(px(14), 0), padx=(0, px(16)))
        self.faixa_texto = rotulo(self.faixa, '', 'fraco', 10, fundo=bg, anchor='w', justify='left',
                                  wraplength=px(900))
        self.faixa_texto.grid(row=1, column=1, sticky='w', pady=(px(3), 0), padx=(0, px(16)))
        bts = tk.Frame(self.faixa, bg=bg)
        bts.grid(row=2, column=1, sticky='w', pady=(px(10), px(14)))
        self.botoes_cfa = [ttk.Button(bts, text=t('bt_como_liberar'), style='Primario.TButton',
                                      command=self.mostrar_passo_a_passo)]
        for bt in self.botoes_cfa:
            bt.pack(side='left', padx=(0, px(10)))
        self.bt_testar_de_novo = ttk.Button(bts, text=t('bt_testar_de_novo'), command=self.testar_de_novo)
        self.bt_testar_de_novo.pack(side='left')
        self.faixa.columnconfigure(1, weight=1)

    # ---- passo 1: verificação
    def _passo_verificacao(self, cartao):
        p, sup = cartao.corpo, cartao.sup
        self.linha_status = tk.Frame(p, bg=sup)
        self.linha_status.pack(fill='x')
        self.status_verif = rotulo(self.linha_status, '', 'destaque', 9, fundo=sup, cursor='hand2',
                                   wraplength=px(700), justify='left')
        self.status_verif.pack(side='left')
        self.status_verif.bind('<Button-1>', lambda e: self.abrir_verificacao())
        # resumo de cada item, direto no passo (o completo fica em "Ver detalhes")
        self.resumo_itens = tk.Frame(p, bg=sup)
        self.resumo_itens.pack(fill='x')
        self.dica_detalhes = rotulo(p, '', 'fraco', 9, fundo=sup, wraplength=px(700), justify='left')
        links = self.p1_links = tk.Frame(p, bg=sup)
        links.pack(fill='x', pady=(px(8), 0))
        self.link_detalhes = ttk.Button(links, text='🔎  ' + t('bt_ver_detalhes'), command=self.abrir_verificacao)
        self.link_detalhes.pack(side='left')
        self.link_verificar = comp.Link(links, t('link_verificar_de_novo'), self.verificar_de_novo, fundo=sup,
                                        tamanho=9)
        self.link_verificar.pack(side='left', padx=(px(14), 0))
        self.p1_acao = tk.Frame(p, bg=sup)
        self.bt_ver_o_que_fazer = ttk.Button(self.p1_acao, text=t('bt_ver_o_que_fazer'), style='Aviso.TButton',
                                             command=self.abrir_verificacao)
        self.bt_li_aviso = ttk.Button(self.p1_acao, text=t('bt_li_aviso'), style='Aviso.TButton',
                                      command=self.aceitar_avisos)

    def aceitar_avisos(self):
        self.avisos_aceitos = True
        if self.verificacao is not None:
            self.mostrar_status_verificacao(self.verificacao)
        self.atualizar_passos()

    # ---- passo 2: save
    def _passo_save(self, cartao):
        p, sup = cartao.corpo, cartao.sup
        self.selo = rotulo(cartao.direita, '', 'destaque', 7, negrito=True, fundo=temas.cor('destaque_suave'),
                           padx=px(6), pady=0)
        self.selo.pack(side='left', padx=(px(7), 0))
        self.chip_nivel = rotulo(cartao.direita, '', 'fraco', 9, fundo=sup)
        self.chip_nivel.pack(side='left', padx=(px(6), 0))
        # Cartão do save: plataforma em destaque, conta, quando foi jogado e de onde veio
        fundo = temas.cor('fundo')
        self.cartao_save = tk.Frame(p, bg=fundo, highlightbackground=temas.cor('borda'), highlightthickness=1)
        self.cartao_save.pack(fill='x')
        topo = tk.Frame(self.cartao_save, bg=fundo)
        topo.pack(fill='x', padx=px(12), pady=(px(10), 0))
        self.tag_plataforma = tk.Label(topo, text='', bg=temas.cor('texto'), fg=temas.cor('sup'), bd=0,
                                       font=temas.fonte(11, 'bold'), padx=px(10), pady=px(4))
        self.tag_plataforma.pack(side='left', anchor='n')
        textos = tk.Frame(topo, bg=fundo)
        textos.pack(side='left', fill='x', expand=True, padx=(px(12), 0))
        self.p1_resumo = rotulo(textos, '', 'texto', 11, negrito=True, fundo=fundo, anchor='w', justify='left',
                                wraplength=px(640))
        self.p1_resumo.pack(anchor='w', fill='x')
        self.p1_sub = rotulo(textos, '', 'fraco', 9, fundo=fundo, anchor='w', justify='left', wraplength=px(640))
        self.p1_sub.pack(anchor='w', fill='x')
        self.stats = tk.Frame(self.cartao_save, bg=fundo)
        self.stats.pack(fill='x', padx=px(12), pady=(px(8), px(10)))
        self.aviso_saves = tk.Label(p, text='', bg=temas.cor('aviso_suave'), fg=temas.cor('aviso'), bd=0,
                                    font=temas.fonte(9), anchor='w', justify='left', wraplength=px(700),
                                    padx=px(10), pady=px(6), highlightbackground=temas.cor('aviso_borda'),
                                    highlightthickness=1)
        self.caixa_sumidas = tk.Frame(p, bg=sup)
        self.p2_acao = tk.Frame(p, bg=sup)
        self.p2_acao.pack(fill='x')
        self.bt_e_este = ttk.Button(self.p2_acao, text=t('bt_e_este_save'), style='Primario.TButton',
                                    command=self.confirmar_save)
        self.p2_ok = rotulo(self.p2_acao, '✓ ' + t('save_confirmado'), 'destaque', 9, negrito=True, fundo=sup)
        self.bt_trocar = ttk.Button(self.p2_acao, text='⇄ ' + t('bt_trocar_save'),
                                    command=lambda: self.alternar_trocar())
        self.link_escolher_pasta = comp.Link(self.p2_acao, '📁 ' + t('link_escolher_pasta'), self.escolher_pasta,
                                             fundo=sup, tamanho=9)
        self.link_escolher_pasta.pack(side='right', pady=(px(8), 0))
        self.p1_fim = tk.Frame(p, bg=sup)     # o painel "Trocar" entra antes dela
        self.p1_fim.pack(fill='x')

        # Painel "Trocar": plataforma e save daquela plataforma
        fundo = temas.cor('fundo')
        self.painel_trocar = tk.Frame(p, bg=fundo, highlightbackground=temas.cor('borda'), highlightthickness=1)
        rotulo(self.painel_trocar, t('rotulo_plataforma'), 'fraco', 9, fundo=fundo).grid(
            row=0, column=0, sticky='w', padx=(px(10), px(8)), pady=(px(8), px(3)))
        radios = tk.Frame(self.painel_trocar, bg=fundo)
        radios.grid(row=0, column=1, columnspan=2, sticky='w', pady=(px(8), px(3)))
        self.var_plataforma = tk.StringVar()
        self.radios = {}
        for plat in PLATAFORMAS:
            self.radios[plat] = ttk.Radiobutton(radios, text=nome_plataforma(plat), value=plat,
                                                variable=self.var_plataforma, command=self.trocar_plataforma)
        self.rotulo_combo = rotulo(self.painel_trocar, t('rotulo_save'), 'fraco', 9, fundo=fundo)
        self.rotulo_combo.grid(row=1, column=0, sticky='w', padx=(px(10), px(8)), pady=(px(3), px(8)))
        self.combo = ttk.Combobox(self.painel_trocar, state='readonly', width=20)
        self.combo.grid(row=1, column=1, sticky='ew', pady=(px(3), px(8)))
        self.combo.bind('<<ComboboxSelected>>', lambda e: (self.escolher_save(self.combo.current()),
                                                           self.falar(self.zoeira.trocou_save())))
        self.link_procurar = comp.Link(self.painel_trocar, t('link_procurar'), self.procurar_saves, fundo=fundo,
                                       tamanho=9)
        self.link_procurar.grid(row=1, column=2, sticky='w', padx=(px(8), px(10)), pady=(px(3), px(8)))
        self.painel_trocar.columnconfigure(1, weight=1)
        self.lista_saves = tk.Frame(self.painel_trocar, bg=fundo)
        self.lista_saves.grid(row=2, column=0, columnspan=3, sticky='ew', padx=px(10), pady=(0, px(10)))

    def confirmar_save(self):
        if self.save_atual is not None:
            self.save_confirmado = True
            self.atualizar_passos()
            p = self.perfil or {}
            fala = self.zoeira.save_confirmado(p.get('nivel'), p.get('dinheiro'),
                                               '$ ' + numero(p['dinheiro']) if p.get('dinheiro') is not None else '')
            if fala is None and len(self.saves) >= 3 and self.uma_vez('muitos_saves'):
                fala = self.zoeira.muitos_saves(len(self.saves))
            # o botão "Sim, é este save" some ao confirmar: o balão aponta para o passo do save
            self.falar(fala, perto=self.cartoes[1])
            # Steam e Epic no mesmo PC: o recado vem quando a pessoa confirma o save dela (não na
            # abertura), depois do balão do perfil
            plat = self.var_plataforma.get()
            if plat in ('Steam', 'Epic') and any(self.saves_da(p) for p in ('Steam', 'Epic') if p != plat)                     and self.uma_vez('duas_plataformas'):
                self.falar(self.zoeira.duas_plataformas(), livre=True, perto=self.cartoes[1])

    def _mostrar_stats(self):
        for w in self.stats.winfo_children():
            w.destroy()
        if self.save_atual is None:
            return
        sup, fundo = temas.cor('sup'), temas.cor('fundo')
        itens = []
        if self.perfil:
            itens += [(t('st_nivel'), numero(self.perfil['nivel'])), (t('st_xp'), numero(self.perfil['xp'])),
                      (t('st_dinheiro'), '$ ' + numero(self.perfil['dinheiro']))]
        if self.mapas:
            itens.append((t('st_missoes'), numero(sum(m.concluidas for m in self.mapas.values()))))
        for nome, valor in itens:
            caixa = tk.Frame(self.stats, bg=sup, highlightbackground=temas.cor('borda'), highlightthickness=1)
            caixa.pack(side='left', padx=(0, px(6)))
            rotulo(caixa, nome, 'fraco', 8, fundo=sup).pack(anchor='w', padx=px(8), pady=(px(3), 0))
            rotulo(caixa, valor, negrito=True, tamanho=11, fundo=sup).pack(anchor='w', padx=px(8), pady=(0, px(3)))
        _ = fundo

    # ---- passo 3: backup do save completo
    def _passo_backup(self, cartao):
        p, sup = cartao.corpo, cartao.sup
        self.p2_resumo = rotulo(p, '', 'fraco', 9, fundo=sup, anchor='w', justify='left', wraplength=px(700))
        self.p2_resumo.pack(fill='x')
        self.p3_acao = tk.Frame(p, bg=sup)
        self.p3_acao.pack(fill='x')
        self.bt_backup_save = ttk.Button(self.p3_acao, text=t('bt_backup_save'), style='Primario.TButton',
                                         command=self.pedir_backup_save)
        self.bt_novo_backup = ttk.Button(self.p3_acao, text=t('bt_novo_backup'), command=self.pedir_backup_save)
        self.link_fazer_outro = self.bt_novo_backup     # nome antigo
        self.link_continuar_velho = comp.Link(self.p3_acao, '', self.aceitar_backup_velho, fundo=sup, tamanho=9)
        self.link_fazer_novo = comp.Link(self.p3_acao, t('link_fazer_novo'), self.pedir_backup_save, fundo=sup,
                                         tamanho=9, forte=True)

    def aceitar_backup_velho(self):
        self.backup_velho_aceito = True
        self.atualizar_passos()

    # ---- passo 4: mapas
    def _passo_mapas(self, cartao):
        p = cartao.corpo
        self.link_desmarcar = comp.Link(cartao.direita, t('link_desmarcar_todos'), self.desmarcar_todos,
                                        tamanho=9, fundo=cartao.sup)
        self.link_marcar = comp.Link(cartao.direita, t('link_marcar_todos'), self.marcar_todos, tamanho=9,
                                     fundo=cartao.sup)
        self.cartao_mapas = cartao
        sup = cartao.sup
        busca = tk.Frame(p, bg=sup)
        busca.pack(fill='x', padx=px(10), pady=(0, px(8)))
        self.busca = CampoBusca(busca, t('buscar_mapa'), self.filtrar_mapas)
        self.busca.pack(side='left', fill='x', expand=True)
        self.filtros = (t('filtro_todos'), t('filtro_progresso'))
        self.combo_filtro = ttk.Combobox(busca, state='readonly', values=self.filtros, width=13)
        self.combo_filtro.current(0)
        self.combo_filtro.pack(side='left', padx=(px(8), 0))
        self.combo_filtro.bind('<<ComboboxSelected>>', lambda e: self.filtrar_mapas())
        self.lista = ListaMapas(p, self.ao_marcar, self.ao_focar)
        self.lista.pack(fill='both', expand=True)

    def filtrar_mapas(self):
        self.lista.filtrar(self.busca.texto(), self.combo_filtro.current() == 1)

    # ---- passo 5: painel do mapa
    def _montar_painel(self, painel):
        c = temas.CORES[temas.atual()]
        sup = c['sup']
        self.banner = tk.Canvas(painel, height=px(150), bg=sup, highlightthickness=0, bd=0)
        self.banner.pack(fill='x')
        self.banner.bind('<Configure>', lambda e: self._agendar_banner())
        self.circulo5 = comp.Circulo(painel, 5, fundo=sup, tam=px(1))   # só guarda o estado do passo 5
        self._banner_info = None
        self._banner_job = None

        # ação (embaixo, empacotada antes do conteúdo para nunca sumir)
        self.acao = tk.Frame(painel, bg=sup)
        self.acao.pack(side='bottom', fill='x')
        tk.Frame(self.acao, bg=c['borda'], height=1).pack(fill='x')
        dentro = tk.Frame(self.acao, bg=sup)
        dentro.pack(fill='x', padx=px(20), pady=px(12))
        self.bt_reset = ttk.Button(dentro, text=t('bt_resetar_nenhum'), style='Grande.TButton', command=self.resetar)
        self.bt_voltar = ttk.Button(dentro, text='', style='Voltar.TButton', command=self.voltar_missoes)
        textos = tk.Frame(dentro, bg=sup)
        textos.pack(side='left', fill='x', expand=True)
        self.dica_abrir = rotulo(textos, '', 'fraco', 10, fundo=sup)
        self.dica_abrir.pack(anchor='w')
        self.p4_resumo = rotulo(textos, '', 'fraquinho', 8, fundo=sup, anchor='w', justify='left',
                                wraplength=px(300))
        self.p4_resumo.pack(anchor='w', fill='x')
        self.bt_reset.pack(side='right')

        def ajustar_texto(_=None):
            bt = self.bt_voltar if self.bt_voltar.winfo_manager() else self.bt_reset
            livre = dentro.winfo_width() - bt.winfo_reqwidth() - px(30)
            self.p4_resumo.config(wraplength=max(px(140), livre))
        dentro.bind('<Configure>', ajustar_texto)
        self.bt_voltar.bind('<Configure>', ajustar_texto)
        self.bt_reset.bind('<Configure>', ajustar_texto)

        # as duas opções, lado a lado (controle segmentado)
        self.conteudo = tk.Frame(painel, bg=sup)
        self.conteudo.pack(fill='both', expand=True, padx=px(20), pady=(px(14), px(8)))
        self.cartoes_modo = tk.Frame(self.conteudo, bg=c['sup2'], highlightbackground=c['borda'],
                                     highlightthickness=1)
        self.cartoes_modo.pack(fill='x')
        self.cartoes_modo.columnconfigure(0, weight=1, uniform='m')
        self.cartoes_modo.columnconfigure(1, weight=1, uniform='m')
        self.modo_resetar = CartaoModo(self.cartoes_modo, '↻', t('seg_resetar'), '',
                                       lambda: self.trocar_modo('resetar'), cor='destaque')
        self.modo_resetar.grid(row=0, column=0, sticky='nsew', padx=(px(3), px(2)), pady=px(3))
        self.modo_voltar = CartaoModo(self.cartoes_modo, '⏪', t('seg_voltar'), '',
                                      lambda: self.trocar_modo('voltar'), cor='voltar')
        self.modo_voltar.grid(row=0, column=1, sticky='nsew', padx=(px(2), px(3)), pady=px(3))
        linha_qual = tk.Frame(self.conteudo, bg=sup)
        linha_qual.pack(fill='x', pady=(px(4), 0))
        self.link_qual = comp.Link(linha_qual, t('link_qual_escolher'), self.mostrar_modos, fundo=sup, tamanho=9,
                                   forte=True)
        self.link_qual.pack(side='right')
        self.area_modo = comp.AreaRolavel(self.conteudo, largura=None, fundo=sup, margem=0)
        self.area_modo.pack(fill='both', expand=True, pady=(px(4), 0))
        self.corpo_modo = self.area_modo.dentro

    def _montar_desfazer(self):
        c = temas.CORES[temas.atual()]
        sup = c['sup']
        fundo = c['fundo']
        quadro = tk.Frame(self, bg=fundo, highlightbackground=c['borda'], highlightthickness=1)
        quadro.pack(side='bottom', fill='x', padx=px(26), pady=(px(12), 0))
        linha = tk.Frame(quadro, bg=fundo)
        linha.pack(fill='x', padx=px(14), pady=(px(9), 0))
        rotulo(linha, '↩  ' + t('desfazer'), negrito=True, tamanho=10, fundo=fundo).pack(side='left')
        self.bt_restaurar = ttk.Button(linha, text=t('bt_restaurar_missoes'), command=self.janela_restaurar)
        self.bt_restaurar.pack(side='left', padx=(px(14), px(8)))
        rotulo(linha, t('legenda_restaurar_missoes'), 'fraquinho', 8, fundo=fundo, wraplength=px(170),
               justify='left').pack(side='left', padx=(0, px(18)))
        self.bt_restaurar_save = ttk.Button(linha, text=t('bt_restaurar_save_curto'),
                                            command=self.janela_restaurar_save)
        self.bt_restaurar_save.pack(side='left', padx=(0, px(8)))
        rotulo(linha, t('legenda_restaurar_save'), 'fraquinho', 8, fundo=fundo, wraplength=px(190),
               justify='left').pack(side='left')
        self.link_como_desfazer = comp.Link(linha, t('link_como_desfazer'), self.mostrar_como_desfazer, forte=True,
                                            fundo=fundo, tamanho=9)
        self.link_como_desfazer.pack(side='right')
        linha2 = tk.Frame(quadro, bg=fundo)
        linha2.pack(fill='x', padx=px(14), pady=(px(5), px(8)))
        self.info = rotulo(linha2, '', 'fraquinho', 8, fundo=fundo, wraplength=px(800), justify='left')
        self.info.pack(side='left')
        rotulo(linha2, '  ·  ' + t('desfazer_sempre'), 'fraquinho', 8, fundo=fundo).pack(side='left')
        self.link_pasta_backups = comp.Link(linha2, t('link_pasta_backups'), self.abrir_pasta_backups, tamanho=8,
                                            fundo=fundo, cor=temas.cor('fraquinho'))
        self.link_pasta_backups.pack(side='right')
        self.link_historico = comp.Link(linha2, '🕘 ' + t('link_historico'), self.janela_historico, tamanho=8,
                                        fundo=fundo, cor=temas.cor('fraco'))
        self.link_historico.pack(side='right', padx=(0, px(14)))

    # Depois de limpar o cache o programa fecha e abre de novo (como na 1ª vez). Os testes desligam.
    reiniciar_ao_limpar_cache = True

    def limpar_cache_e_reiniciar(self):
        """Limpa o cache e abre o programa de novo; se não conseguir abrir, segue como antes (sem fechar)."""
        limpar_cache()
        registro.log('Cache limpo pelo usuário; reiniciando o programa.')
        try:
            if getattr(sys, 'frozen', False):
                comando = [sys.executable]
            else:
                comando = [sys.executable, os.path.abspath(sys.argv[0])]
            atualizacao.abrir_de_novo(comando)
        except Exception as e:
            registro.log_erro('Não consegui reabrir o programa depois de limpar o cache', e)
            self.limpar_cache()
            messagebox.showinfo(TITULO, t('cache_pronto'), parent=self)
            return
        self.destroy()

    def limpar_cache(self):
        """Apaga o que o programa guarda só para ir mais rápido e lê tudo de novo."""
        limpar_cache()
        self.__dict__.pop('_cache_imagens', None)
        faixa_mapa._originais.clear()
        faixa_mapa._brasoes.clear()
        self.nomes = {}
        self.reconstruir()
        self.atualizar_saves()
        if self.ler_nomes_do_jogo:
            self.carregar_nomes()
        registro.log('Cache limpo pelo usuário.')
        self.falar(self.zoeira.configuracao('L15'))

    def janela_historico(self):
        if self.save_atual is None:
            messagebox.showinfo(TITULO, t('nenhum_save_escolhido'))
            return
        JanelaHistorico(self, self.save_atual)

    # --------------------------------------------------- estado dos passos
    def _verif_ok(self):
        r = self.verificacao
        if self.bloqueado or r is None or r.impedimentos:
            return False
        return not r.avisos or self.avisos_aceitos

    def _ultimo_backup_save(self):
        if self.save_atual is None or self.bloqueado:
            return None
        try:
            backups = core.listar_backups_save(self.save_atual, self.raiz)
        except OSError:
            backups = []
        return backups[0] if backups else None

    def _backup_ok(self):
        b = self._ultimo_backup_save()
        if b is None:
            return False
        dias = (datetime.datetime.now() - b.quando).days
        return dias < core.DIAS_BACKUP_VELHO or self.backup_velho_aceito

    def liberado(self, passo):
        """O passo pode ser usado? (cada passo só libera o próximo)"""
        if passo <= 1:
            return True
        if passo == 2:
            return self._verif_ok()
        if passo == 3:
            return self.liberado(2) and self.save_atual is not None and self.save_confirmado
        if passo == 4:
            return self.liberado(3) and self._backup_ok()
        return self.liberado(4) and self.foco is not None

    def atualizar_passos(self):
        """Marca cada passo como feito (✓), atual (verde), aviso ou travado (🔒), e ajusta os textos."""
        c1, c2, c3, c4 = self.cartoes
        s = self.save_atual
        # passo 1
        r = self.verificacao
        # "Ver detalhes" fica laranja (chamando atenção) quando algo impede
        self.link_detalhes.configure(style='Aviso.TButton' if r is not None and r.impedimentos else 'TButton')
        for w in (self.bt_ver_o_que_fazer, self.bt_li_aviso):
            w.pack_forget()
        self.p1_acao.pack_forget()
        if self.bloqueado or (r is not None and r.impedimentos):
            c1.definir('aviso')
            c1.mostrar_valor(t('chip_verif_bloqueado') if self.bloqueado else t('chip_verif_impede'),
                             temas.cor('erro') if not self.bloqueado else temas.cor('aviso'))
        elif r is not None and r.avisos and not self.avisos_aceitos:
            c1.definir('aviso')
            c1.mostrar_valor(t('chip_verif_avisos', n=len(r.avisos)), temas.cor('aviso'))
            self.p1_acao.pack(fill='x', pady=(px(8), 0))
            self.bt_li_aviso.pack(side='left')
        else:
            c1.definir('feito' if r is not None else 'atual')
            c1.mostrar_valor(t('chip_verif_esperando') if r is None else
                             (t('chip_verif_lidos') if r.avisos else t('chip_verif_ok')))
        # passo 2
        lib2 = self.liberado(2)
        self.bt_e_este.pack_forget()
        self.p2_ok.pack_forget()
        self.bt_trocar.pack_forget()
        if s is None:
            c2.mostrar_valor(t('chip_save_nenhum'), temas.cor('aviso'))
            c2.definir('atual' if lib2 else 'travado')
            self.tag_plataforma.config(text='?', bg=temas.cor('aviso'))
            self.p1_resumo.config(text=t('nao_encontrei_save_titulo'), fg=temas.cor('aviso'))
            self.p1_sub.config(text=t('nao_encontrei_save'))
            self.selo.pack_forget()
            self.chip_nivel.config(text='')
        else:
            plat = s.plataforma if s.plataforma in ('Steam', 'Epic') else t('plat_outra')
            self.tag_plataforma.config(text=plat.upper(), bg=temas.cor('texto'))
            self.p1_resumo.config(text=t('cartao_conta', id=id_curto(s.id)), fg=temas.cor('texto'))
            origem = t('origem_manual') if getattr(s, 'origem', 'auto') == 'manual' else t('origem_auto')
            self.p1_sub.config(text=f'{s.quando_jogado()}  ·  {origem}')
            c2.mostrar_valor(plat)
            mais_recente = bool(self.saves) and s is self.saves[0]
            self.selo.config(text=(t('selo_mais_recente') if mais_recente else t('selo_nao_recente')).upper(),
                             fg=temas.cor('destaque') if mais_recente else temas.cor('aviso'),
                             bg=temas.cor('destaque_suave') if mais_recente else temas.cor('aviso_suave'))
            if not self.selo.winfo_manager():
                self.selo.pack(side='left', padx=(px(7), 0), before=self.chip_nivel)
            self.chip_nivel.config(text=('· ' + t('chip_save_nivel', n=self.perfil['nivel'])) if self.perfil else '')
            if not lib2:
                c2.definir('travado')
            elif self.save_confirmado:
                c2.definir('feito')
                self.p2_ok.pack(side='left', pady=(px(8), 0))
            else:
                c2.definir('atual')
                self.bt_e_este.pack(side='left', pady=(px(8), 0))
        self.bt_e_este.state(['!disabled'] if lib2 and s is not None else ['disabled'])
        if self.saves:
            self.bt_trocar.config(text=('✕ ' + t('bt_fechar_trocar')) if self.trocar_aberto
                                  else ('⇄ ' + t('bt_trocar_save')))
            self.bt_trocar.pack(side='left', padx=(px(8), 0), pady=(px(8), 0))
        if self.saves:
            if not self.link_trocar.winfo_manager():
                self.link_trocar.pack(side='right')
        else:
            self.link_trocar.pack_forget()
        # passo 3
        lib3 = self.liberado(3)
        ultimo = self._ultimo_backup_save()
        for w in self.p3_acao.winfo_children():
            w.pack_forget()
        if ultimo is None:
            c3.mostrar_valor(t('chip_backup_nenhum'))
            c3.definir('atual' if lib3 else 'travado')
            self.p2_resumo.config(text=t('p3_obrigatorio'), fg=temas.cor('fraco'))
            self.bt_backup_save.pack(side='left', pady=(px(8), 0))
        else:
            dias = (datetime.datetime.now() - ultimo.quando).days
            tamanho = idiomas.tamanho(ultimo.tamanho)
            quando = quando_relativo(ultimo.quando)
            c3.mostrar_valor(t('chip_backup_dias', dias=dias) if dias >= 1 else quando[:1].upper() + quando[1:],
                             temas.cor('aviso') if dias >= core.DIAS_BACKUP_VELHO else None)
            if dias >= core.DIAS_BACKUP_VELHO and not self.backup_velho_aceito:
                c3.definir('aviso' if lib3 else 'travado')
                self.p2_resumo.config(text=self.zoeira.texto('F06', dias=dias), fg=temas.cor('aviso'))
                if lib3 and self.uma_vez('backup_velho'):
                    self.falar(self.zoeira.backup_velho(dias), livre=True, perto=self.cartoes[2])
                self.bt_novo_backup.config(style='Primario.TButton')
                self.bt_novo_backup.pack(side='left', pady=(px(8), 0))
                self.link_continuar_velho.config(text=t('link_continuar_backup_velho', dias=dias))
                self.link_continuar_velho.pack(side='left', padx=(px(12), 0), pady=(px(8), 0))
            else:
                c3.definir('feito' if lib3 else 'travado')
                texto = (t('p3_velho_aceito', dias=dias, tamanho=tamanho) if dias >= core.DIAS_BACKUP_VELHO
                         else t('passo2_feito', quando=quando_relativo(ultimo.quando), tamanho=tamanho))
                self.p2_resumo.config(text=texto, fg=temas.cor('fraco'))
                self.bt_novo_backup.config(style='TButton')
                self.link_fazer_novo.pack(side='left', pady=(px(4), 0))
        estado3 = ['!disabled'] if lib3 and not self.bloqueado else ['disabled']
        for bt in (self.bt_backup_save, self.bt_novo_backup, self.link_continuar_velho, self.link_fazer_novo):
            bt.state(estado3)
        # passo 4
        lib4 = self.liberado(4)
        if lib4 and not self._modos_mostrado and self.tutoriais_automaticos and not self._modos_agendado:
            self._modos_agendado = True
            self._agendados.append(self.after(500, self._modos_se_preciso))
        self.lista.ativar(lib4, self.modo == 'resetar')
        marcados = self.marcados()
        if not lib4:
            c4.definir('travado')
        else:
            c4.definir('feito' if (marcados if self.modo == 'resetar' else self.foco is not None) else 'atual')
        for w in (self.link_marcar, self.link_desmarcar):
            w.pack_forget()
        if lib4 and self.modo == 'resetar':
            self.link_desmarcar.pack(side='right')
            self.link_marcar.pack(side='right', padx=(0, px(12)))
        if self.etapa_aberta is not None and self.etapa_aberta.estado == 'travado':
            self.etapa_aberta = None
        self._mostrar_detalhe()
        self.atualizar_painel()

    def marcados(self):
        """Chaves marcadas na lista que ainda não foram resetadas."""
        out = []
        for i in self.lista.selection():
            k = int(i)
            if not (self.mapas.get(k) and self.mapas[k].resetado):
                out.append(k)
        return out

    def marcar_todos(self):
        self._marcou_pelo_usuario = True
        try:
            self.lista.selection_set([i for i in self.lista.visiveis()
                                      if not (self.mapas.get(int(i)) and self.mapas[int(i)].resetado)])
        finally:
            self._marcou_pelo_usuario = False

    def desmarcar_todos(self):
        tinha = bool(self.marcados())
        self.lista.selection_set(())
        if tinha:
            self.falar(self.zoeira.desmarcou_todos())

    def _falar_marcacao(self, antes, marcados):
        """Mensagem ao marcar mapas no "Resetar tudo" (só quando a pessoa marcou)."""
        novos = [k for k in marcados if k not in antes]
        if not novos or self.modo != 'resetar':
            return None
        m = self.mapas.get(novos[-1])
        if len(novos) == 1 and m is not None and not m.concluidas and not m.em_andamento:
            return self.zoeira.mapa_zerado_marcado()
        total = len([x for x in self.mapas.values() if not x.resetado])
        completas = 0
        for k in marcados:
            hist = self.resumo_historia(k)
            completas += bool(hist and hist[1] and hist[0] == hist[1])
        return self.zoeira.mapas_marcados(len(marcados), total, completas=completas)

    def mostrar_como_desfazer(self):
        if not any(isinstance(w, JanelaComoDesfazer) for w in self.winfo_children()):
            JanelaComoDesfazer(self)

    def ao_marcar(self):
        marcados = self.marcados()
        antes, self._marcados_antes = getattr(self, '_marcados_antes', []), list(marcados)
        self._fala_marcacao = None
        if getattr(self, '_marcou_pelo_usuario', False):
            self._fala_marcacao = self._falar_marcacao(antes, marcados)
            if self._fala_marcacao is not None:
                self.falar(self._fala_marcacao)
        if self.foco is None or (self.modo == 'resetar' and marcados and self.foco not in marcados):
            self.foco = marcados[0] if marcados else self.foco
        if self.modo == 'resetar' and not marcados and self.foco is not None and str(self.foco) not in \
                self.lista.selection():
            self.foco = None
        self.atualizar_passos()

    def ao_focar(self, chave):
        """Clique num mapa da lista."""
        if not self.liberado(4):
            return
        if chave != self.foco:
            self.quantidade_escolhida = False      # mapa novo: o pulso volta para a linha do tempo
        self.foco = chave
        if self.trocar_aberto:
            self.after_idle(self.preencher_lista_saves)
        self.n_voltar = 1
        m = self.mapas.get(chave)
        self._fala_marcacao = None
        self._marcou_pelo_usuario = True
        try:
            if self.modo == 'resetar' and m is not None and m.resetado:
                self.atualizar_passos()      # mapa já resetado: só mostra no painel
            elif self.modo == 'voltar':
                self.lista.selection_set((str(chave),))
            else:
                self.lista.alternar(str(chave))
        finally:
            self._marcou_pelo_usuario = False
        marcou = self.modo == 'resetar' and str(chave) in self.lista.selection()
        if self._fala_marcacao is None and m is not None and (self.modo == 'voltar' or marcou):
            hist = self.resumo_historia(chave)
            self.falar(self.zoeira.mapa_escolhido(chave, resetado=m.resetado,
                                                  completa=bool(hist and hist[1] and hist[0] == hist[1])))

    def trocar_modo(self, modo):
        self.modo_escolhido = True       # o pulso sai do "Resetar tudo / Voltar missões" e vai para os mapas
        if self.uma_vez('modo_' + modo):  # um recado por modo em cada abertura (mesmo clicando no que já estava)
            botao = {'resetar': getattr(self, 'modo_resetar', None), 'voltar': getattr(self, 'modo_voltar', None)}
            self.falar(self.zoeira.trocou_modo(modo), perto=botao.get(modo) or getattr(self, 'cartoes_modo', None),
                       acima=True)
        if modo == self.modo:
            return
        self.modo = modo
        self.n_voltar = 1
        if modo == 'voltar':
            if self.foco is None and self.marcados():
                self.foco = self.marcados()[0]
            self.lista.selection_set((str(self.foco),) if self.foco is not None else ())
        else:
            self.lista.selection_set((str(self.foco),) if self.foco is not None and not (
                self.mapas.get(self.foco) and self.mapas[self.foco].resetado) else ())

    def alternar_trocar(self, abrir=None):
        self.trocar_aberto = (not self.trocar_aberto) if abrir is None else abrir
        if self.trocar_aberto:
            self.atualizar_saves()         # a lista sempre com as datas de agora
            self.painel_trocar.pack(fill='x', pady=(px(8), 0), before=self.p1_fim)
            self.etapa_aberta = self.cartoes[1]
            self.preencher_lista_saves()
        else:
            self.painel_trocar.pack_forget()
            if self.etapa_aberta is self.cartoes[1]:
                self.etapa_aberta = None
        self._mostrar_detalhe()
        self.atualizar_passos()

    def _resumo_de_save(self, s):
        """Nível e progresso de um save qualquer (para comparar os saves no painel Trocar)."""
        resumo = {'nivel': None, 'missoes': None, 'historia': None}
        try:
            p = perfil.ler(s.pasta)
            if p:
                resumo['nivel'] = p['nivel']
            dados = self.dados_save if s is self.save_atual else core.Save.abrir(s.arquivo)
            resumo['missoes'] = sum(m.concluidas for m in dados.mapas())
            if self.foco is not None:
                plano = voltar.planejar(dados, self.foco)
                if plano is not None:
                    resumo['historia'] = (sum(1 for m in plano.historia if m.estado == core.CONCLUIDA),
                                          len(plano.historia))
                elif self.foco not in dados.chaves:
                    resumo['historia'] = (0, 0)
        except Exception:
            pass
        return resumo

    def preencher_lista_saves(self):
        """Todos os saves (das duas plataformas), cada um com nível, missões e o mapa escolhido."""
        caixa = self.lista_saves
        for w in caixa.winfo_children():
            w.destroy()
        self.linhas_saves = []
        if len(self.saves) < 2:
            self.rotulo_combo.grid()
            self.combo.grid()
            return
        # com 2 saves ou mais, os cartões abaixo substituem a lista "Save"
        self.rotulo_combo.grid_remove()
        self.combo.grid_remove()
        fundo = temas.cor('fundo')
        titulo = t('saves_comparar_mapa', mapa=core.nome_do_mapa(self.foco)) if self.foco is not None \
            else t('saves_comparar')
        rotulo(caixa, titulo.upper(), 'fraco', 8, negrito=True, fundo=fundo).pack(anchor='w', pady=(px(4), px(4)))
        for s in self.saves:
            atual = s is self.save_atual
            bg = temas.cor('selecao') if atual else temas.cor('sup')
            linha = tk.Frame(caixa, bg=bg, highlightbackground=temas.cor('destaque') if atual else temas.cor('borda'),
                             highlightthickness=1, cursor='hand2')
            linha.pack(fill='x', pady=(0, px(4)))
            plat = s.plataforma if s.plataforma in ('Steam', 'Epic') else t('plat_outra')
            r = self._resumo_de_save(s)
            partes = [t('cartao_conta', id=id_curto(s.id)), s.quando_jogado()]
            if r['nivel'] is not None:
                partes.append(t('chip_save_nivel', n=r['nivel']))
            if r['historia'] is not None:
                c, tot = r['historia']
                partes.append(t('saves_historia', c=c, t=tot) if tot else t('saves_sem_mapa'))
            elif r['missoes'] is not None:
                partes.append(t('saves_missoes', n=numero(r['missoes'])))
            tag = tk.Label(linha, text=plat.upper(), bg=temas.cor('texto'), fg=temas.cor('sup'),
                           font=temas.fonte(8, 'bold'), padx=px(6), pady=px(1), bd=0)
            tag.pack(side='left', padx=(px(8), px(8)), pady=px(6))
            texto = tk.Label(linha, text='  ·  '.join(partes), bg=bg, fg=temas.cor('texto'), font=temas.fonte(9),
                             anchor='w', bd=0)
            texto.pack(side='left', fill='x', expand=True, pady=px(6))
            fim = tk.Label(linha, text=('✓ ' + t('saves_este')) if atual else t('saves_usar'), bg=bg,
                           fg=temas.cor('destaque'), font=temas.fonte(9, 'bold'), bd=0)
            fim.pack(side='right', padx=px(10))
            if not atual:
                for w in (linha, tag, texto, fim):
                    w.bind('<Button-1>', lambda e, s=s: self.usar_save(s))
            self.linhas_saves.append((s, '  ·  '.join(partes)))

    def usar_save(self, s):
        """Clique num save da lista do painel Trocar."""
        if s in self.saves:
            self.mostrar_save(s)
            self.falar(self.zoeira.trocou_save())

    def trocar_idioma(self, cod):
        if cod == idiomas.atual():
            return
        idiomas.definir(cod)
        idiomas.salvar_preferencia(cod)
        self.reconstruir()
        self.falar(self.zoeira.configuracao({'en': 'L07', 'es': 'L08'}.get(cod, 'L09')))

    def alternar_tema(self):
        temas.definir('claro' if temas.atual() == 'escuro' else 'escuro')
        self.reconstruir()
        self.falar(self.zoeira.configuracao('L01' if temas.atual() == 'escuro' else 'L02'))

    def mudar_estilo(self, nome):
        """Configurações > Aparência: troca o estilo e remonta a janela (o menu continua aberto)."""
        if nome == temas.estilo():
            return
        temas.definir_estilo(nome)
        self.__dict__.pop('_cache_imagens', None)
        self.reconstruir()
        self.update_idletasks()
        self.alternar_config(True)
        codigo = {'prancheta': 'L03', 'lodge': 'L04', 'rewind': 'L05', 'diario': 'L06'}.get(nome)
        if codigo:
            self.falar(self.zoeira.configuracao(codigo))

    def reconstruir(self):
        """Monta a janela de novo (novo idioma ou tema), mantendo o save e as escolhas."""
        save, saves, marcados = self.save_atual, self.saves, self.lista.selection()
        trocar, foco, modo, n = self.trocar_aberto, self.foco, self.modo, self.n_voltar
        confirmado, aceitos, velho = self.save_confirmado, self.avisos_aceitos, self.backup_velho_aceito
        for w in self.winfo_children():
            w.destroy()
        self._montar()
        self.verificar_permissao()
        self.saves = saves
        if save is not None and save in saves:
            self.mostrar_save(save)
        else:
            self.procurar_saves()
        self.save_confirmado, self.avisos_aceitos, self.backup_velho_aceito = confirmado, aceitos, velho
        self.modo, self.foco, self.n_voltar = modo, foco, n
        self.lista.selection_set([i for i in marcados if self.lista.exists(i)])
        self.foco, self.n_voltar = foco, n
        if trocar:
            self.alternar_trocar(True)
        if self.verificacao is not None:
            self.mostrar_status_verificacao(self.verificacao)
        self.mostrar_avisos_discretos()
        self.mostrar_atualizacao(self.atualizacao)
        self.atualizar_passos()

    # --------------------------------------------------- painel do mapa (passo 5)
    def _agendar_banner(self):
        if self._banner_job:
            try:
                self.after_cancel(self._banner_job)
            except tk.TclError:
                pass
        self._banner_job = self.after(60, self._desenhar_banner)

    def _desenhar_banner(self, info=None):
        """info = (chave ou None, linha pequena, título, subtítulo)."""
        self._banner_job = None
        if info is not None:
            self._banner_info = info
        if self._banner_info is None:
            return
        chave, pequeno, titulo, sub = self._banner_info
        w, h = self.banner.winfo_width(), int(self.banner.cget('height'))
        if w < 10:
            return
        cv = self.banner
        cv.delete('texto')
        chaves = faixa_mapa._lista(chave)
        # A imagem só é refeita quando os mapas (ou o tamanho/tema) mudam. Antes, cada clique na
        # lista apagava tudo, mostrava a imagem NOVA, voltava para a antiga e esmaecia de novo:
        # com vários mapas marcados em seguida, a faixa piscava.
        chave_img = (tuple(chaves), w, h, temas.atual(), temas.estilo(), temas.daltonismo(),
                     bool(temas.ACESSIBILIDADE.get('contraste')))
        try:
            tem_foto = getattr(cv, 'imagem', None) is not None and bool(cv.find_withtag('foto'))
            if chave_img != getattr(self, '_banner_chave_img', None) or not tem_foto:
                base = faixa_mapa.montar(chaves, w, h)
                antes = getattr(self, '_banner_visivel', None)    # o que está na tela agora
                trocar = (antes is not None and tem_foto and antes.size == base.size and not temas.menos_animacoes()
                          and getattr(self, '_banner_chaves', None) != chaves)
                self._banner_base, self._banner_chaves, self._banner_chave_img = base, chaves, chave_img
                primeira = antes if trocar else base
                if tem_foto and (cv.imagem.width(), cv.imagem.height()) == base.size:
                    cv.imagem.paste(primeira)
                else:
                    cv.delete('foto')
                    cv.imagem = ImageTk.PhotoImage(primeira, master=self)
                    cv.create_image(0, 0, image=cv.imagem, anchor='nw', tags='foto')
                self._banner_visivel = primeira
                if trocar:
                    self._trocar_faixa(antes, base)
        except Exception as e:   # sem imagem: fica só a cor do painel
            self._banner_base = None
            self._banner_chave_img = None
            registro.log(f'Faixa do mapa sem imagem: {e!r}', 'AVISO')
        x, y = px(22), h - px(16)
        if len(chaves) > 1:      # vários mapas: o texto fica na esquerda, antes dos brasões
            livre = max(px(140), faixa_mapa.area_do_texto(chaves, w, h) - x - px(10))
        else:
            foto = faixa_mapa.largura_da_foto(chaves[0], h) if chaves else 0
            livre = max(px(200), w - x - (int(foto * 0.75) if foto < w * 0.75 else 0) - px(10))
        for dx, cor in ((1, '#000000'), (0, '#ffffff')):
            cv.create_text(x + dx, y + dx, text=sub, anchor='sw', fill=cor, font=temas.fonte(10), width=livre,
                           tags='texto')
        cv.create_text(x + 1, y - px(22) + 1, text=titulo, anchor='sw', fill='#000000', font=temas.fonte(18, 'bold'),
                       width=livre, tags='texto')
        cv.create_text(x, y - px(22), text=titulo, anchor='sw', fill='#ffffff', font=temas.fonte(18, 'bold'),
                       width=livre, tags='texto')
        cv.create_text(x, y - px(58), text=pequeno, anchor='sw', fill='#e8e8e8', font=temas.fonte(8, 'bold'),
                       tags='texto')

    # A faixa troca suavemente quando os mapas mudam, e um brilho a atravessa de vez em quando
    # (os testes desligam o brilho; "Reduzir animações" desliga os dois).
    brilho_na_faixa = True

    TROCA_FAIXA = 260      # ms do esmaecer entre uma faixa e outra

    def _trocar_faixa(self, antes, depois, inicio=None):
        from PIL import Image
        foto = getattr(self.banner, 'imagem', None)
        if foto is None or getattr(self, '_banner_base', None) is not depois:
            return      # outra troca começou (ela continua a partir do que está na tela)
        inicio = inicio or time.perf_counter()
        f = min(1.0, (time.perf_counter() - inicio) * 1000 / self.TROCA_FAIXA)
        self._trocando = f < 1.0          # o brilho espera a troca terminar (os dois brigavam)
        try:
            quadro = Image.blend(antes, depois, f) if f < 1.0 else depois
            foto.paste(quadro)
            self._banner_visivel = quadro
        except (tk.TclError, ValueError):
            self._trocando = False
            return
        if f < 1.0:
            self._root().after(QUADRO, lambda: self._trocar_faixa(antes, depois, inicio))

    def _agendar_brilho(self):
        if not self.brilho_na_faixa:
            return
        a, b = faixa_mapa.INTERVALO_BRILHO
        try:
            self._root().after(random.randint(a, b), self._brilhar)
        except tk.TclError:
            pass

    def _brilhar(self, progresso=0.0, brilho=None):
        """Um quadro do brilho; ao terminar, sorteia quando vem o próximo."""
        try:
            if not self.winfo_exists():
                return
            visivel = self.winfo_viewable() and self.banner.winfo_exists()
        except tk.TclError:
            return
        base = getattr(self, '_banner_base', None)
        foto = getattr(self.banner, 'imagem', None)
        if getattr(self, '_trocando', False) or (brilho is not None and base is not getattr(brilho, 'base', base)):
            self._agendar_brilho()        # a faixa está trocando (ou trocou): este brilho para
            return
        if progresso == 0.0 and (temas.menos_animacoes() or not visivel or base is None or foto is None):
            self._agendar_brilho()
            return
        if base is None or foto is None or temas.menos_animacoes():
            self._agendar_brilho()
            return
        if brilho is None or (brilho.largura, brilho.altura) != base.size:
            brilho = faixa_mapa.Brilho(*base.size)
            brilho.base = base
        try:
            if progresso >= 1.0:
                foto.paste(base)
                self._agendar_brilho()
                return
            foto.paste(brilho.aplicar(base, progresso))
        except (tk.TclError, ValueError):
            self._agendar_brilho()
            return
        passo = 25
        self._root().after(passo, lambda: self._brilhar(min(1.0, progresso + passo / faixa_mapa.DURACAO_BRILHO),
                                                         brilho))

    def plano_do_foco(self):
        if self.foco is None or self.dados_save is None:
            return None
        try:
            return voltar.planejar(self.dados_save, self.foco)
        except core.ErroSave:
            return None

    def _assinatura_do_painel(self, lib):
        """O que o painel "Voltar missões" mostra: se nada disso mudou, não precisa refazê-lo."""
        foco = self.foco
        return (lib, self.modo, foco, self.bloqueado, idiomas.atual(), temas.atual(), self.dados_save,
                id(self.mapas), self.mapas, id(self.nomes), self.nomes, tuple(sorted(self.mudados.get(foco) or ())),
                getattr(self.save_atual, 'pasta', None))

    def atualizar_painel(self, forcar=False):
        if not hasattr(self, 'banner'):
            return
        lib = self.liberado(4)
        # Linha do tempo sendo arrastada: refazer o painel agora apagaria o controle no meio do
        # arraste (e ele "travava"). Fica para quando a pessoa soltar o botão do mouse.
        if getattr(self, '_arrastando_tl', False):
            self._painel_pendente = True
            return
        # "Voltar missões" já montado e nada mudou (ex.: a janela só voltou a ficar ativa): mantém
        assinatura = self._assinatura_do_painel(lib)
        if (not forcar and getattr(self, '_so_relendo', False) and self.modo == 'voltar' and getattr(self, '_pv', None) is not None
                and assinatura == getattr(self, '_assinatura_painel', None) and _visivel(getattr(self, 'tl', None))):
            self._preencher_voltar()
            return
        self._assinatura_painel = assinatura
        sup = temas.cor('sup')
        self.circulo5.definir('atual' if lib and self.foco is not None else ('espera' if lib else 'travado'))
        for w in self.corpo_modo.winfo_children():
            w.destroy()
        self._pv = None
        self.bt_reset.pack_forget()
        self.bt_voltar.pack_forget()
        varios = self.modo == 'resetar' and len(self.marcados()) > 1
        self.modo_resetar.definir(self.modo == 'resetar', t('modo_resetar_sub_varios') if varios
                                  else t('modo_resetar_sub'), ativo=lib)
        self.modo_voltar.definir(self.modo == 'voltar', t('modo_voltar_sub'), ativo=lib)
        s = self.save_atual
        plat = s.plataforma if s is not None and s.plataforma in ('Steam', 'Epic') else None
        self.dica_abrir.config(text=t('abrir_pela', plat=plat.upper()) if plat else t('abrir_pelo_jogo'))
        pequeno = (t('p5_titulo_varios') if varios else t('p5_titulo_um')).upper()
        if not lib:
            self._desenhar_banner((None, t('p5_titulo_um').upper(), '🔒 ' + t('p5_travado'),
                                   t('p5_travado_sub')))
            rotulo(self.corpo_modo, t('p5_travado_texto'), 'fraco', 10, fundo=sup, wraplength=px(560),
                   justify='left').pack(anchor='w', pady=(px(14), 0))
            self.bt_reset.pack(side='right')
            self.bt_reset.config(text=t('bt_resetar_nenhum'), style='TButton')
            self.bt_reset.state(['disabled'])
            self.p4_resumo.config(text='')
            return
        if self.modo == 'resetar':
            self._painel_resetar(pequeno)
        else:
            self._painel_voltar(pequeno)

    def _banner_do_mapa(self, pequeno, chave, sub):
        self._desenhar_banner((chave, pequeno, core.nome_do_mapa(chave), sub))

    def _sub_historia(self, chave):
        """'Você está em: X · missão 5 de 8 da história' (ou o resumo do mapa)."""
        m = self.mapas.get(chave)
        if m is not None and m.resetado:
            return t('mapa_zerado_banner')
        plano = None
        if chave == self.foco:
            plano = self.plano_do_foco()
        elif self.dados_save is not None:
            try:
                plano = voltar.planejar(self.dados_save, chave)
            except core.ErroSave:
                plano = None
        if plano is None:
            return t('missoes_c_de_t', c=m.concluidas, t=m.total) if m else ''
        if plano.concluida:
            return t('historia_concluida', t=len(plano.historia))
        return t('voce_esta_em', nome=self.nome_missao(plano, plano.atual), n=plano.indice_atual + 1,
                 t=len(plano.historia))

    def _aviso_atualizacao(self, corpo, chave, nada_volta):
        """Faixa "O jogo mudou as missões deste mapa": explica e oferece o "Resetar tudo"."""
        c = temas.CORES[temas.atual()]
        fundo = c['aviso_suave']
        caixa = tk.Frame(corpo, bg=fundo, highlightbackground=c['aviso_borda'], highlightthickness=1)
        caixa.pack(fill='x', pady=(px(12), 0))
        self.caixa_atualizacao = caixa
        rotulo(caixa, '⚠  ' + t('atualizacao_titulo').upper(), 'aviso', 9, negrito=True, fundo=fundo).pack(
            anchor='w', padx=px(12), pady=(px(10), px(2)))
        n = len(self.mudados.get(chave, ()))
        texto = t('atualizacao_texto', n=n) + ' ' + (t('atualizacao_nada_volta') if nada_volta
                                                       else t('atualizacao_algumas_voltam'))
        corpo_txt = rotulo(caixa, texto, 'texto', 9, fundo=fundo, wraplength=px(540), justify='left')
        corpo_txt.pack(anchor='w', padx=px(12))
        caixa.bind('<Configure>', lambda e: corpo_txt.config(wraplength=max(px(200), e.width - px(30))))
        linha = tk.Frame(caixa, bg=fundo)
        linha.pack(fill='x', padx=px(12), pady=(px(6), px(10)))
        self.link_usar_resetar = comp.Link(linha, '↻ ' + t('atualizacao_usar_resetar'),
                                           lambda: self._resetar_este_mapa(chave), fundo=fundo, tamanho=9,
                                           forte=True)
        self.link_usar_resetar.pack(side='left')

    def _resetar_este_mapa(self, chave):
        """Do aviso de atualização: passa para "Resetar tudo" com este mapa marcado."""
        self.foco = chave
        self.trocar_modo('resetar')
        self.lista.selection_set((str(chave),))
        self.atualizar_passos()

    def _painel_resetar(self, pequeno):
        sup = temas.cor('sup')
        marcados = self.marcados()
        corpo = self.corpo_modo
        if len(marcados) > 1:
            # vários mapas: a faixa se divide entre eles, cada um com o seu brasão
            total = sum(self.mapas[k].concluidas for k in marcados)
            self._desenhar_banner((list(marcados), pequeno, t('banner_n_mapas', n=len(marcados)),
                                   t('banner_missoes_total', c=total)))
        elif marcados:
            self._banner_do_mapa(pequeno, marcados[0], self._sub_historia(marcados[0]))
        elif self.foco is not None:
            self._banner_do_mapa(pequeno, self.foco, self._sub_historia(self.foco))
        else:
            self._desenhar_banner((None, pequeno, t('p5_escolha'), t('p5_escolha_sub_resetar')))
        rotulo(corpo, t('mapas_marcados').upper(), negrito=True, tamanho=9, fundo=sup).pack(anchor='w', pady=(px(8), px(4)))
        chips = tk.Frame(corpo, bg=sup)
        chips.pack(fill='x')
        if marcados:
            linha = tk.Frame(chips, bg=sup)
            linha.pack(fill='x')
            largura = 0
            for k in marcados:
                m = self.mapas[k]
                texto = t('chip_mapa', nome=m.nome, c=m.concluidas, t=m.total)
                if largura > px(420):
                    linha = tk.Frame(chips, bg=sup)
                    linha.pack(fill='x', pady=(px(4), 0))
                    largura = 0
                rotulo(linha, texto, 'destaque', 9, negrito=True, fundo=temas.cor('destaque_suave'), padx=px(9),
                       pady=px(2)).pack(side='left', padx=(0, px(6)))
                largura += len(texto) * px(7)
        else:
            rotulo(chips, t('nenhum_mapa_marcado'), 'fraco', 9, fundo=sup).pack(anchor='w')
            if self.foco is not None and self.mapas.get(self.foco) and self.mapas[self.foco].resetado:
                rotulo(chips, self.zoeira.texto('H02'), 'destaque', 9, fundo=sup, wraplength=px(540),
                       justify='left').pack(anchor='w', pady=(px(6), 0))
        caixas = tk.Frame(corpo, bg=sup)
        caixas.pack(fill='x', pady=(px(10), 0))
        caixas.columnconfigure(0, weight=1, uniform='c')
        caixas.columnconfigure(1, weight=1, uniform='c')
        for col, (tit, txt) in enumerate(((t('oque_acontece'), t('oque_acontece_txt')),
                                         (t('oque_nao_muda'), t('oque_nao_muda_txt')))):
            caixa = tk.Frame(caixas, bg=sup, highlightbackground=temas.cor('borda'), highlightthickness=1)
            caixa.grid(row=0, column=col, sticky='nsew', padx=(0, px(6)) if col == 0 else (px(6), 0))
            rotulo(caixa, tit, negrito=True, tamanho=9, fundo=sup).pack(anchor='w', padx=px(10), pady=(px(8), 0))
            rotulo(caixa, txt, 'fraco', 9, fundo=sup, wraplength=px(250), justify='left').pack(
                anchor='w', padx=px(10), pady=(px(2), px(8)))
        mudados = [k for k in marcados if self.mudados.get(k)]
        if mudados:
            rotulo(corpo, '⚠ ' + (self.zoeira.texto('H04') if len(mudados) == 1 else
                                  t('reset_mapa_atualizado', mapas=juntar_nomes(core.nome_do_mapa(k) for k in mudados))),
                   'aviso', 9, fundo=sup, wraplength=px(540), justify='left').pack(anchor='w', pady=(px(10), 0))
        dica = tk.Frame(corpo, bg=sup, highlightbackground=temas.cor('borda'), highlightthickness=1)
        dica.pack(fill='x', pady=(px(10), 0))
        rotulo(dica, '💡 ' + t('dica_voltar'), 'fraco', 9, fundo=sup, wraplength=px(540), justify='left').pack(
            anchor='w', padx=px(10), pady=px(8))
        # ação
        n = len(marcados)
        self.bt_reset.pack(side='right')
        if n == 0:
            self.bt_reset.config(text=t('bt_resetar_nenhum'), style='TButton')
            self.bt_reset.state(['disabled'])
            self.p4_resumo.config(text=t('passo4_nenhum'))
        else:
            self.bt_reset.config(text=t('bt_resetar_um') if n == 1 else t('bt_resetar_varios', n=n),
                                 style='Grande.TButton')
            self.bt_reset.state(['!disabled'] if not self.bloqueado else ['disabled'])
            self.p4_resumo.config(text=t('acao_resetar_aviso'))

    def _painel_voltar(self, pequeno):
        sup = temas.cor('sup')
        corpo = self.corpo_modo
        self.bt_voltar.pack(side='right')
        self.bt_voltar.state(['disabled'])
        self.bt_voltar.config(text=t('bt_voltar_nenhum'))
        self.p4_resumo.config(text='')
        chave = self.foco
        if chave is None:
            self._desenhar_banner((None, pequeno, t('p5_escolha'), t('p5_escolha_sub_voltar')))
            rotulo(corpo, t('voltar_escolha_mapa'), 'fraco', 10, fundo=sup, wraplength=px(560), justify='left').pack(
                anchor='w', pady=(px(14), 0))
            return
        self._banner_do_mapa(pequeno, chave, self._sub_historia(chave))
        m = self.mapas.get(chave)
        plano = self.plano_do_foco()

        def aviso(texto):
            rotulo(corpo, texto, 'fraco', 10, fundo=sup, wraplength=px(560), justify='left').pack(
                anchor='w', pady=(px(14), 0))
        if m is not None and m.resetado:
            return aviso(t('voltar_zerado'))
        if plano is None:
            return aviso(self.zoeira.texto('I09'))
        minimo = voltar.minimo_seguro(self.dados_save, plano)
        seguro = voltar.maximo_seguro(self.dados_save, plano)
        if plano.maximo == 0 and minimo > 0:
            return aviso(t('voltar_comeco'))
        bloqueado_por_atualizacao = False
        if seguro < minimo:
            motivo = voltar.motivo_do_limite(self.dados_save, plano, minimo)
            if motivo != 'mudou':
                return aviso(t('voltar_mudou_primeira'))
            bloqueado_por_atualizacao = True
        if self.mudados.get(chave):
            self._aviso_atualizacao(corpo, chave, bloqueado_por_atualizacao)
        if bloqueado_por_atualizacao:
            return
        self.n_voltar = max(minimo, min(self.n_voltar, seguro))
        c = temas.CORES[temas.atual()]
        laranja = c.get('voltar', c['aviso'])
        # cabeçalho: "ARRASTE PARA TRÁS" ... − N +
        cab = tk.Frame(corpo, bg=sup)
        cab.pack(fill='x', pady=(px(14), 0))
        rotulo(cab, t('arraste_para_tras').upper(), 'fraco', 9, negrito=True, fundo=sup).pack(side='left')
        cont = tk.Frame(cab, bg=sup)
        cont.pack(side='right')
        self.bt_menos = ttk.Button(cont, text='−', width=3, style='Fundo.TButton',
                                   command=lambda: self.mudar_n(self.n_voltar - 1))
        self.bt_menos.pack(side='left')
        self.valor_n = tk.Label(cont, text='', bg=sup, fg=laranja, font=temas.fonte(14, 'bold'), width=3, bd=0)
        self.valor_n.pack(side='left')
        self.bt_mais = ttk.Button(cont, text='+', width=3, style='Fundo.TButton',
                                  command=lambda: self.mudar_n(self.n_voltar + 1))
        self.bt_mais.pack(side='left')
        rotulo(cont, t('de_no_maximo', n=seguro), 'fraquinho', 8, fundo=sup).pack(side='left', padx=(px(8), 0))
        # linha do tempo da história (clique ou arraste; para em cada missão)
        self.slider = None
        self.tl = tk.Canvas(corpo, height=px(78), bg=sup, highlightthickness=0, bd=0, cursor='hand2',
                            takefocus=1)
        self.tl.pack(fill='x', pady=(px(8), 0))
        self.tl.bind('<Configure>', lambda e: self._desenhar_timeline())
        self.tl.bind('<Button-1>', self._apertou_timeline)
        self.tl.bind('<B1-Motion>', self._mexer_timeline)
        self.tl.bind('<ButtonRelease-1>', self._soltou_timeline)
        # teclado e rodinha: um número por vez (para à esquerda = voltar mais missões)
        self.tl.bind('<Left>', lambda e: self.mudar_n(self.n_voltar + 1))
        self.tl.bind('<Right>', lambda e: self.mudar_n(self.n_voltar - 1))
        self.tl.bind('<MouseWheel>', lambda e: (self.mudar_n(self.n_voltar + (1 if e.delta < 0 else -1)), 'break')[1])
        self.tl.bind('<FocusIn>', lambda e: self._desenhar_timeline())
        self.tl.bind('<FocusOut>', lambda e: self._desenhar_timeline())
        self._n_por_indice = {}
        for k in range(minimo, seguro + 1):
            self._n_por_indice.setdefault(plano.historia.index(plano.alvo(k)), k)
        # explicação
        caixa = tk.Frame(corpo, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        caixa.pack(fill='x', pady=(px(10), 0))
        self.tambem = rotulo(caixa, '', tamanho=10, fundo=sup, wraplength=px(520), justify='left')
        self.tambem.pack(anchor='w', padx=px(12), pady=(px(10), 0))
        nao_mudam = rotulo(caixa, t('outros_nao_mudam'), 'fraco', 9, fundo=sup, wraplength=px(520), justify='left')
        nao_mudam.pack(anchor='w', padx=px(12), pady=(px(2), px(10)))
        caixa.bind('<Configure>', lambda e: [w.config(wraplength=max(px(200), e.width - px(30)))
                                             for w in (self.tambem, nao_mudam)])
        # onde recomeça
        aviso_suave = c.get('voltar_suave', c['aviso_suave'])
        destino = tk.Frame(corpo, bg=aviso_suave)
        destino.pack(fill='x', pady=(px(8), 0))
        rotulo(destino, t('recomecar_em').upper(), 'aviso', 8, negrito=True, fundo=aviso_suave).pack(
            side='left', padx=(px(12), px(10)), pady=px(8))
        self.destino_nome = rotulo(destino, '', negrito=True, tamanho=10, fundo=aviso_suave)
        self.destino_nome.pack(side='left')
        self.destino_pos = rotulo(destino, '', 'fraco', 9, fundo=aviso_suave)
        self.destino_pos.pack(side='left', padx=(px(10), 0))
        if minimo == 0:
            rotulo(corpo, t('zero_explica'), 'fraquinho', 8, fundo=sup, wraplength=px(560), justify='left').pack(
                anchor='w', pady=(px(4), 0))
        if seguro < plano.maximo:
            motivo = voltar.motivo_do_limite(self.dados_save, plano, seguro + 1)
            rotulo(corpo, t('voltar_limite' if motivo == 'mudou' else 'voltar_limite_primeira', n=seguro), 'aviso',
                   8, fundo=sup, wraplength=px(560), justify='left').pack(anchor='w', pady=(px(4), 0))
        # o que volta
        rotulo(corpo, (t('o_que_volta_nomes') if self.nomes else t('o_que_volta')).upper(), 'fraco', 9,
               negrito=True, fundo=sup).pack(anchor='w', pady=(px(14), px(6)))
        self.grade_volta = tk.Frame(corpo, bg=sup)
        self.grade_volta.pack(fill='x')
        self.grade_volta.columnconfigure(0, weight=1, uniform='v')
        self.grade_volta.columnconfigure(1, weight=1, uniform='v')
        if not self.nomes:
            linha = tk.Frame(corpo, bg=sup)
            linha.pack(anchor='w', pady=(px(8), 0))
            rotulo(linha, t('nomes_sem_jogo'), 'fraquinho', 8, fundo=sup, wraplength=px(560), justify='left').pack(
                anchor='w')
            comp.Link(linha, t('link_escolher_jogo'), self.escolher_pasta_jogo, fundo=sup, tamanho=8).pack(anchor='w')
        self.linha_do_tempo = self.tl
        self._pv = (chave, plano, seguro, minimo)
        self._preencher_voltar()

    def _preencher_voltar(self):
        """Atualiza a parte do painel "Voltar missões" que muda com a quantidade (sem refazer o controle)."""
        chave, plano, seguro, minimo = self._pv
        n = self.n_voltar
        self.valor_n.config(text=str(n))
        self.bt_menos.state(['disabled'] if n <= minimo else ['!disabled'])
        self.bt_mais.state(['disabled'] if n >= seguro else ['!disabled'])
        alvo = plano.alvo(n)
        hist = plano.historia
        self.destino_nome.config(text=self.nome_missao(plano, alvo))
        self.destino_pos.config(text=t('missao_n_de', n=plano.posicao(alvo), t=len(hist)) +
                                (t('do_comeco') if n == 0 else ''))
        volta = plano.historia_que_volta(n)
        secs = plano.secundarias_que_voltam(n)
        posicoes = sorted(plano.posicao(m) for m in volta) or [plano.posicao(alvo)]
        a, b = posicoes[0], posicoes[-1]
        if n == 0:
            texto = t('recomeca_atual', a=a)
        else:
            texto = t('volta_uma', a=a) if a == b else t('voltam_varias', a=a, b=b)
        texto += t('mais_secundarias', n=len(secs)) if secs else t('sem_secundarias')
        self.tambem.config(text=texto)
        self._desenhar_timeline()
        # grade "o que volta"
        for w in self.grade_volta.winfo_children():
            w.destroy()
        c = temas.CORES[temas.atual()]
        itens = [(plano.posicao(m), self.nome_missao(plano, m),
                  t('estado_concluida') if m.estado == core.CONCLUIDA else t('estado_andamento')) for m in volta]
        if secs:
            itens.append(('+', t('n_secundarias_ligadas', n=len(secs)), ''))   # nomes: ao parar o mouse
        for i, (num, nome, estado) in enumerate(itens):
            fundo = c['sup2']
            item = tk.Frame(self.grade_volta, bg=fundo)
            item.grid(row=i // 2, column=i % 2, sticky='ew', padx=(0, px(6)) if i % 2 == 0 else (px(6), 0),
                      pady=px(3))
            tk.Label(item, text=str(num), bg=fundo, fg=c.get('voltar', c['aviso']), font=temas.fonte(8, 'bold'),
                     width=2).pack(side='left', padx=(px(8), px(4)), pady=px(6))
            rotulo(item, nome, tamanho=9, fundo=fundo).pack(side='left')
            if estado:
                rotulo(item, estado, 'fraquinho', 8, fundo=fundo).pack(side='right', padx=px(8))
            if num == '+' and secs and self.nomes:
                comp.Dica(item, juntar_nomes(self.nome_missao(plano, s) for s in secs) + '.')
        if secs:
            rotulo(self.grade_volta, self.zoeira.texto('I08'), 'fraquinho', 8, fundo=temas.cor('sup'),
                   wraplength=px(540), justify='left').grid(row=(len(itens) + 1) // 2, column=0, columnspan=2,
                                                            sticky='w', pady=(px(4), 0))
        self.bt_voltar.config(text=self._texto_bt_voltar(chave, n))
        self.bt_voltar.state(['!disabled'] if not self.bloqueado else ['disabled'])
        self.p4_resumo.config(text=t('acao_voltar_aviso'))

    def _x_da_missao(self, i, total, largura):
        margem = px(22)
        if total <= 1:
            return largura / 2
        return margem + (largura - 2 * margem) * i / (total - 1)

    def _apertou_timeline(self, evento):
        self._arrastando_tl = True
        self.quantidade_escolhida = True
        try:
            self.tl.focus_set()
        except tk.TclError:
            pass
        self._mexer_timeline(evento)

    def _soltou_timeline(self, evento=None):
        self._arrastando_tl = False
        self._tl_x = None
        if getattr(self, '_painel_pendente', False):
            self._painel_pendente = False
            self.atualizar_painel()

    def _mexer_timeline(self, evento):
        """Clique/arraste na linha do tempo: escolhe a missão mais perto que dá para voltar."""
        if getattr(self, '_pv', None) is None or not self._n_por_indice:
            return
        hist = self._pv[1].historia
        largura = max(self.tl.winfo_width(), 1)
        # arrasta-arrasta de um lado pro outro: depois de várias idas e voltas, uma piada
        ultimo = getattr(self, '_tl_x', None)
        if ultimo is not None and abs(evento.x - ultimo) > px(30):
            sentido = 1 if evento.x > ultimo else -1
            if sentido != getattr(self, '_tl_sentido', 0):
                self._tl_sentido = sentido
                self.falar(self.zoeira.arrastou())
            self._tl_x = evento.x
        elif ultimo is None:
            self._tl_x = evento.x
        i = min(self._n_por_indice, key=lambda k: abs(self._x_da_missao(k, len(hist), largura) - evento.x))
        self.mudar_n(self._n_por_indice[i])

    def _desenhar_timeline(self):
        if getattr(self, '_pv', None) is None:
            return
        try:
            if not self.tl.winfo_exists():
                return
        except tk.TclError:
            return
        chave, plano, seguro, minimo = self._pv
        n = self.n_voltar
        c = temas.CORES[temas.atual()]
        sup, laranja = c['sup'], c.get('voltar', c['aviso'])
        cv = self.tl
        cv.delete('all')
        largura = cv.winfo_width()
        if largura < 20:
            return
        hist = plano.historia
        alvo = plano.alvo(n)
        ia = hist.index(alvo)
        volta = {m.id for m in plano.historia_que_volta(n)}
        y = px(32)
        xs = [self._x_da_missao(i, len(hist), largura) for i in range(len(hist))]
        espessura = max(2, px(3))
        for i in range(len(hist) - 1):
            a, b = hist[i], hist[i + 1]
            if b.id in volta or (b is alvo) or (a.id in volta and b.id in volta):
                cor = laranja
            elif b.estado in (core.CONCLUIDA, core.EM_ANDAMENTO) and i + 1 <= plano.indice_atual:
                cor = c['destaque']
            else:
                cor = c['trilho']
            cv.create_line(xs[i], y, xs[i + 1], y, fill=cor, width=espessura)
        # tracinhos onde o controle pode parar (cada número que dá para escolher)
        for i in self._n_por_indice:
            cor_tick = laranja if i == ia else c['fraquinho']
            cv.create_line(xs[i], y - px(15), xs[i], y - px(11), fill=cor_tick, width=max(1, px(2)))
        if ia in self._n_por_indice:
            cv.create_text(xs[ia], y - px(20), text=f'−{n}' if n else '0', fill=laranja,
                           font=temas.fonte(7, 'bold'), anchor='s')
        try:
            if cv.focus_get() is cv:
                cv.create_rectangle(1, 1, largura - 2, int(cv.cget('height')) - 2, outline=c['borda'], dash=(2, 2))
        except (tk.TclError, KeyError):
            pass
        for i, m in enumerate(hist):
            if m is alvo:
                tipo = 'alvo'
            elif m.id in volta:
                tipo = 'volta'
            elif i == plano.indice_atual:
                tipo = 'atual'
            elif m.estado == core.CONCLUIDA:
                tipo = 'feito'
            else:
                tipo = 'futuro'
            img = img_ponto(self, tipo, sup)
            cv.create_image(xs[i], y, image=img)
            if tipo == 'alvo':
                cv.create_text(xs[i], y, text='⏪', fill='#ffffff', font=temas.fonte(8))
        rotulos = [(ia, t('tag_recomeca'), laranja)]
        if plano.indice_atual != ia and 0 <= plano.indice_atual < len(hist):
            rotulos.append((plano.indice_atual, t('tag_voce_esta'), c['fraco']))
        for i, texto, cor in rotulos:
            x = min(max(xs[i], px(50)), largura - px(50))
            cv.create_text(x, y + px(28), text=texto, fill=cor, font=temas.fonte(8))

    @staticmethod
    def _texto_bt_voltar(chave, n):
        mapa = core.nome_do_mapa(chave)
        if n == 0:
            return t('bt_recomecar_atual', mapa=mapa)
        return t('bt_voltar_1', mapa=mapa) if n == 1 else t('bt_voltar_n', n=n, mapa=mapa)

    def mudar_n(self, n):
        """Botões − / + e o controle deslizante do "Voltar missões"."""
        if getattr(self, '_pv', None) is None or self._pv[0] != self.foco:
            return
        self.quantidade_escolhida = True
        n = max(self._pv[3], min(int(n), self._pv[2]))
        if n != self.n_voltar:
            self.n_voltar = n
            self._preencher_voltar()
            fala = self.zoeira.linha_do_tempo(n, self._pv[3], self._pv[2])
            if fala is not None and self.uma_vez(f'linha_{self.foco}_{fala.codigo}'):
                self.falar(fala)

    def _slider_mudou(self, valor):
        if getattr(self, '_mexendo_slider', False):
            return
        n = int(round(float(valor)))
        if n != self.n_voltar:
            self.mudar_n(n)

    # --------------------------------------------------- verificação e avisos
    def verificar_agora(self):
        self.verificacao = diagnostico.verificar(self.save_atual, self.raiz)
        if not self.verificacao.avisos:
            self.avisos_aceitos = False
        if any(i.tipo == 'onedrive' for i in self.verificacao.itens) and self.uma_vez('onedrive'):
            self.falar(self.zoeira.onedrive(), livre=True, perto=self.cartoes[0])
        self.mostrar_status_verificacao(self.verificacao)
        return self.verificacao

    def verificar_de_novo(self):
        """Link "Verificar de novo" do passo 1."""
        self.verificar_permissao()
        self.verificar_agora()
        self.atualizar_saves()

    def mostrar_status_verificacao(self, r):
        if self.bloqueado:
            texto, cor = t('status_bloqueado'), temas.cor('aviso')
        elif r.impedimentos:
            texto, cor = t('status_impede', n=len(r.impedimentos)), temas.cor('erro')
        elif r.avisos:
            texto, cor = (t('status_avisos_aceitos') if self.avisos_aceitos else t('status_avisos', n=len(r.avisos)),
                          temas.cor('aviso'))
        else:
            texto, cor = t('status_ok'), temas.cor('destaque')
        self.status_verif.config(text=texto, fg=cor)
        for w in self.resumo_itens.winfo_children():
            w.destroy()
        sup = self.cartoes[0].sup
        for item in r.itens:
            grave = item.nivel == 'impede'
            chave = f'item_titulo_{item.tipo}'
            titulo = t(chave) if chave in idiomas.TEXTOS['pt'] else item.tipo
            rotulo(self.resumo_itens, ('⛔  ' if grave else '⚠  ') + titulo, 'erro' if grave else 'aviso', 9,
                   fundo=sup).pack(anchor='w', pady=(px(3), 0))
        if r.impedimentos:
            dica = self.zoeira.texto('D03')
        elif r.avisos and not self.avisos_aceitos:
            dica = self.zoeira.texto('D03') + ' ' + t('verif_dica_atencao')
        else:
            dica = ''
        self.dica_detalhes.config(text=dica)
        if dica:
            self.dica_detalhes.pack(fill='x', pady=(px(4), 0), before=self.p1_links)
        else:
            self.dica_detalhes.pack_forget()
        self.atualizar_passos()

    def abrir_verificacao(self):
        if not any(isinstance(w, JanelaVerificacao) for w in self.winfo_children()):
            JanelaVerificacao(self, 'info', self.verificar_agora())

    def checar_antes(self, parent=None):
        """Antes de alterar o save: se algo impede, mostra a verificação; senão segue sem incomodar."""
        r = self.verificar_agora()
        if not r.impedimentos:
            return True
        janela = JanelaVerificacao(self, 'antes', r)
        self.wait_window(janela)
        return janela.continuar

    def mostrar_avisos_discretos(self):
        if self.avisos_discretos:
            self.aviso_discreto.config(text='\n'.join(dict.fromkeys(self.avisos_discretos)))
            self.aviso_discreto.pack(fill='x', pady=(0, px(8)), before=self.fim_avisos)
        else:
            self.aviso_discreto.pack_forget()

    def avisar_resultado(self, resultado):
        """Avisos discretos depois de uma operação que deu certo."""
        falhas = getattr(resultado, 'falhas_limpeza', None)
        if falhas:
            self.avisos_discretos.append(t('aviso_limpeza_falhou', n=len(falhas)))
        if getattr(resultado, 'sobra_nao_apagada', None):
            self.avisos_discretos.append(t('aviso_sobra_falhou'))
        self.mostrar_avisos_discretos()
        if self.onedrive_fechado and not diagnostico.esta_aberto('onedrive.exe'):
            if messagebox.askyesno(TITULO, t('perguntar_reabrir_onedrive')):
                diagnostico.reabrir_onedrive(self.onedrive_fechado)
            self.onedrive_fechado = None

    def abrir_logs(self):
        pasta = registro.pasta()
        if os.path.isdir(pasta):
            os.startfile(pasta)
        else:
            messagebox.showinfo(TITULO, t('sem_logs'))

    def mostrar_erro(self, erro, contexto, prefixo=None, parent=None):
        """Janela de erro com a causa encontrada (quando der) e o botão "Copiar detalhes"."""
        registro.log_erro(contexto, erro)
        if isinstance(erro, core.ErroSave):
            mensagem = str(erro)
        else:
            mensagem = t('erro_ao_gravar', erro=erro)
        if prefixo:
            mensagem = t(prefixo, texto=mensagem)
        causa = None
        if isinstance(erro, OSError) or isinstance(getattr(erro, 'original', None), OSError):
            causa = diagnostico.descobrir_causa(erro, getattr(erro, 'caminho', None), caminho_do_programa())
        return JanelaErro(self, mensagem, causa, erro, contexto, parent=parent)

    # --------------------------------------------- Acesso Controlado a Pastas
    def verificar_permissao(self):
        erro = core.testar_gravacao(self.raiz)
        self.bloqueado = erro is not None
        if erro is not None and getattr(self, 'bloqueado_em', None) is None:
            self.bloqueado_em = datetime.datetime.now()   # o guia do Defender mostra este horário
        if erro is None:
            self.faixa.pack_forget()
            core.migrar_pasta_antiga(self.raiz)
        else:
            registro.log_erro('Não foi possível gravar na pasta do programa', erro)
            causa = diagnostico.descobrir_causa(erro, self.raiz, caminho_do_programa())
            if causa.cfa_confirmado:
                titulo, texto = self.zoeira.texto('C01'), self.zoeira.texto('C02')
            else:
                titulo, texto = t('faixa_titulo_erro'), t('faixa_erro_causa', causa=' '.join(causa.textos))
            # o botão "como liberar" só faz sentido se o Acesso Controlado está ligado
            cfa = causa.cfa_confirmado or core.acesso_controlado_ligado() is True
            for bt in self.botoes_cfa:
                if cfa:
                    bt.pack(side='left', padx=(0, px(10)), before=self.bt_testar_de_novo)
                else:
                    bt.pack_forget()
            self.faixa_titulo.config(text=titulo.upper())
            self.faixa_texto.config(text=texto)
            self.faixa.pack(fill='x', pady=(0, px(10)), before=self.fim_avisos)
        estado = ['disabled'] if self.bloqueado else ['!disabled']
        for bt in (self.bt_reset, self.bt_restaurar, self.bt_backup_save, self.bt_restaurar_save,
                   self.bt_novo_backup, self.bt_voltar):
            bt.state(estado)
        self.atualizar_passos()
        if self.verificacao is not None:
            self.mostrar_status_verificacao(self.verificacao)
        return not self.bloqueado

    def mostrar_passo_a_passo(self):
        if not any(isinstance(w, JanelaDefender) for w in self.winfo_children()):
            JanelaDefender(self)

    def abrir_seguranca(self):
        try:
            os.startfile(URL_PROTECAO_RANSOMWARE)
        except OSError:
            messagebox.showinfo(TITULO, t('nao_abriu_seguranca'))

    def copiar_caminho(self):
        self.clipboard_clear()
        self.clipboard_append(caminho_do_programa())

    def testar_de_novo(self, parent=None):
        if self.verificar_permissao():
            self.recarregar()
            if self.janelas_visuais:
                self.falar(self.zoeira.defender_liberado(), livre=True, perto=self.cartoes[0])
            else:
                messagebox.showinfo(TITULO, t('tudo_certo'), parent=parent)
            return True
        if self.janelas_visuais:
            messagebox.showwarning(TITULO, self.zoeira.texto('C06') + '\n\n' + caminho_do_programa(), parent=parent)
        else:
            messagebox.showwarning(TITULO, t('ainda_bloqueado', caminho=caminho_do_programa()), parent=parent)
        return False

    # ---------------------------------------------------------------- saves
    @staticmethod
    def plataforma_de(s):
        return s.plataforma if s.plataforma in ('Steam', 'Epic') else 'Outra'

    def saves_da(self, plat):
        return [s for s in self.saves if self.plataforma_de(s) == plat]

    @staticmethod
    def _locais_lembrados():
        locais = idiomas.ler_config().get('locais_saves')
        if not isinstance(locais, list):
            return []
        return [l for l in locais if isinstance(l, dict) and isinstance(l.get('pasta'), str)]

    @staticmethod
    def _lembrar_locais(locais):
        idiomas.salvar_config(locais_saves=locais)

    def _buscar_saves(self):
        """Busca automática + pastas lembradas (achadas antes ou escolhidas à mão), do jogado mais
        recente ao mais antigo. Pastas lembradas que sumiram vão para self.pastas_sumidas."""
        chave = lambda pasta: os.path.normcase(os.path.realpath(pasta))
        achados = list(core.encontrar_saves())
        caminhos = {chave(s.pasta) for s in achados}
        locais = self._locais_lembrados()
        lembradas = {chave(l['pasta']) for l in locais}
        for pasta in self.saves_manuais:              # escolhidas nesta abertura (já ficam lembradas)
            if chave(pasta) not in lembradas:
                locais.append({'pasta': pasta, 'origem': 'manual'})
                lembradas.add(chave(pasta))
        manuais = {chave(l['pasta']) for l in locais if l.get('origem') == 'manual'}
        self.pastas_sumidas = []
        for l in locais:
            k = chave(l['pasta'])
            if k in caminhos:
                continue
            if os.path.isfile(os.path.join(l['pasta'], core.NOME_ARQUIVO)):
                achados.append(core.descrever_pasta(l['pasta']))
                caminhos.add(k)
            else:
                self.pastas_sumidas.append(l['pasta'])
        for s in achados:
            s.origem = 'manual' if chave(s.pasta) in manuais else 'auto'
            if chave(s.pasta) not in lembradas:
                locais.append({'pasta': s.pasta, 'origem': 'auto'})
                lembradas.add(chave(s.pasta))
        if locais != self._locais_lembrados():
            self._lembrar_locais(locais)
        self.mostrar_pastas_sumidas()
        antigo = datetime.datetime.min
        return sorted(achados, key=lambda s: s.ultimo_jogo or antigo, reverse=True)

    def mostrar_pastas_sumidas(self):
        caixa = getattr(self, 'caixa_sumidas', None)
        if caixa is None or not caixa.winfo_exists():
            return
        for w in caixa.winfo_children():
            w.destroy()
        if not self.pastas_sumidas:
            caixa.pack_forget()
            return
        sup = temas.cor('sup')
        for pasta in self.pastas_sumidas:
            linha = tk.Frame(caixa, bg=sup)
            linha.pack(fill='x')
            rotulo(linha, '⚠ ' + self.zoeira.texto('E10') + '\n' + pasta, 'aviso', 9, fundo=sup, wraplength=px(560),
                   justify='left').pack(side='left')
            comp.Link(linha, t('link_esquecer'), lambda p=pasta: self.esquecer_pasta(p), fundo=sup,
                      tamanho=9).pack(side='left', padx=(px(10), 0))
        caixa.pack(fill='x', pady=(px(8), 0), before=self.p2_acao)

    def esquecer_pasta(self, pasta):
        """Tira a pasta da lista de locais lembrados (quando o save foi apagado ou mudou de lugar)."""
        k = os.path.normcase(os.path.realpath(pasta))
        self._lembrar_locais([l for l in self._locais_lembrados()
                              if os.path.normcase(os.path.realpath(l['pasta'])) != k])
        self.saves_manuais = [p for p in self.saves_manuais if os.path.normcase(os.path.realpath(p)) != k]
        self.pastas_sumidas = [p for p in self.pastas_sumidas if os.path.normcase(os.path.realpath(p)) != k]
        self.mostrar_pastas_sumidas()

    def _ao_voltar_para_a_janela(self, evento):
        # Só quando a janela principal volta a ficar ativa (ex.: depois de jogar), no máximo a cada 3 s,
        # e nunca com outra janela do app aberta por cima.
        if evento.widget is not self or self.grab_current() is not None:
            return
        agora = time.monotonic()
        if agora - self._ultima_releitura < 3:
            return
        self._ultima_releitura = agora
        self.atualizar_saves()

    def atualizar_saves(self):
        """Relê os saves sem perder o que já foi escolhido/confirmado.

        Evita mostrar informação velha: "jogado em", ordem, selo "mais recente" e o progresso dos
        mapas mudam quando o jogo grava o save com o programa aberto."""
        try:
            novos = self._buscar_saves()
        except OSError:
            return
        antigos = {os.path.normcase(os.path.realpath(s.pasta)): s for s in self.saves}
        lista = []
        for n in novos:
            velho = antigos.get(os.path.normcase(os.path.realpath(n.pasta)))
            if velho is not None:        # mesmo objeto: a confirmação do save continua valendo
                velho.plataforma, velho.steam_cloud, velho.ultimo_jogo = n.plataforma, n.steam_cloud, n.ultimo_jogo
                velho.origem = n.origem
                lista.append(velho)
            else:
                lista.append(n)
        atual = self.save_atual
        if atual is not None and atual not in lista:
            atual = None                 # a pasta do save sumiu
        self.saves = lista
        if not lista:
            self.procurar_saves()
            return
        if atual is None:
            self.mostrar_save(lista[0])
            return
        # textos da lista sempre refeitos: as datas de "jogado em" podem ter mudado
        self.atualizar_plataformas()
        self.saves_visiveis = self.saves_da(self.plataforma_de(atual))
        self.combo['values'] = [s.descricao() for s in self.saves_visiveis]
        self.combo.current(self.saves_visiveis.index(atual))
        self.atualizar_aviso_saves()
        if self._data_missoes(atual) != self._mtime_missoes:
            self.recarregar()            # o jogo (ou outro programa) mexeu nas missões
        else:
            # nada mudou nas missões: o painel "Voltar missões" não precisa ser refeito (refazer
            # apagava a linha do tempo enquanto a pessoa mexia nela)
            self._so_relendo = True
            try:
                self.atualizar_passos()
            finally:
                self._so_relendo = False

    @staticmethod
    def _data_missoes(s):
        try:
            return os.path.getmtime(s.arquivo)
        except OSError:
            return None

    def procurar_saves(self):
        # já vem do save jogado mais recentemente para o mais antigo
        self.saves = self._buscar_saves()
        if not self.saves:
            self.atualizar_plataformas()
            self.var_plataforma.set('')
            self.saves_visiveis = []
            self.combo['values'] = ()
            self.combo.set('')
            self.save_atual = None
            self.dados_save = None
            self.perfil = None
            self.mostrar_mapas(None)
            self.atualizar_aviso_saves()
            self.info.config(text='')
            self._mostrar_stats()
            self.atualizar_passos()
            return
        self.mostrar_save(self.saves[0])

    def atualizar_plataformas(self):
        for plat in PLATAFORMAS:
            rb = self.radios[plat]
            n = len(self.saves_da(plat))
            if plat == 'Outra' and n == 0:
                rb.pack_forget()
                continue
            nome = nome_plataforma(plat)
            if n == 0:
                rb.config(text=t('radio_nenhum', plat=nome))
                rb.state(['disabled'])
            else:
                rb.config(text=t('radio_um', plat=nome) if n == 1 else t('radio_varios', plat=nome, n=n))
                rb.state(['!disabled'])
            rb.pack(side='left', padx=(0, px(12)))

    def mostrar_save(self, save):
        """Seleciona a plataforma do save, preenche a lista e escolhe esse save."""
        self.atualizar_plataformas()
        self.var_plataforma.set(self.plataforma_de(save))
        self.saves_visiveis = self.saves_da(self.plataforma_de(save))
        self.combo['values'] = [s.descricao() for s in self.saves_visiveis]
        i = self.saves_visiveis.index(save)
        self.combo.current(i)
        self.escolher_save(i)

    def trocar_plataforma(self):
        lista = self.saves_da(self.var_plataforma.get())
        if lista:
            self.mostrar_save(lista[0])  # o mais recente daquela plataforma

    def atualizar_aviso_saves(self):
        plat = self.var_plataforma.get()
        n = len(self.saves_visiveis)
        outras = [p for p in ('Steam', 'Epic') if p != plat and self.saves_da(p)]
        textos = []
        if outras and plat in ('Steam', 'Epic'):
            textos.append('⚠ ' + self.zoeira.texto('E07', plataforma=plat.upper()))
        elif outras:
            textos.append(t('aviso_outra_plataforma', plat=outras[0]))
        if n > 1:
            textos.append(t('aviso_varios_saves', n=n, plat=nome_plataforma(plat)))
        if textos:
            forte = bool(outras)
            self.aviso_saves.config(text='\n'.join(textos), font=temas.fonte(9, 'bold') if forte else temas.fonte(9))
            self.aviso_saves.pack(fill='x', pady=(px(8), 0), before=self.p2_acao)
        else:
            self.aviso_saves.pack_forget()

    def escolher_pasta(self):
        """A pessoa escolhe a pasta "Avalanche Studios" (em Documentos), ou qualquer pasta acima ou
        abaixo dela: o programa procura os saves lá dentro e passa a lembrar deles."""
        docs = core.pastas_documentos()
        inicio = docs[0] if docs else None
        if inicio and os.path.isdir(os.path.join(inicio, 'Avalanche Studios')):
            inicio = os.path.join(inicio, 'Avalanche Studios')
        opcoes = {'initialdir': inicio} if inicio else {}
        pasta = filedialog.askdirectory(title=t('titulo_escolher_pasta'), **opcoes)
        if not pasta:
            return
        pasta = os.path.normpath(pasta)
        if 'slots' in (os.path.basename(pasta).lower(), os.path.basename(os.path.dirname(pasta)).lower()):
            messagebox.showerror(TITULO, t('pasta_slots'))
            return
        if os.path.isfile(os.path.join(pasta, core.NOME_ARQUIVO)):
            achados = [core.descrever_pasta(pasta)]
        else:
            self.config(cursor='watch')
            self.update_idletasks()
            try:
                achados = core.procurar_saves_dentro(pasta)
            finally:
                self.config(cursor='')
        if not achados:
            messagebox.showerror(TITULO, t('pasta_sem_save_dentro', arquivo=core.NOME_ARQUIVO))
            return
        conhecidas = {os.path.normcase(os.path.realpath(x.pasta)) for x in self.saves}
        for a in achados:
            if (os.path.normcase(os.path.realpath(a.pasta)) not in conhecidas
                    and os.path.normcase(a.pasta) not in map(os.path.normcase, self.saves_manuais)):
                self.saves_manuais.append(a.pasta)   # continua na lista (e lembrada) depois
        self.saves = self._buscar_saves()
        alvo = os.path.normcase(os.path.realpath(achados[0].pasta))
        s = next((x for x in self.saves if os.path.normcase(os.path.realpath(x.pasta)) == alvo), None)
        if s is None:
            s = achados[0]
            s.origem = 'manual'
            self.saves.append(s)
        if len(achados) > 1:
            messagebox.showinfo(TITULO, t('pasta_varios_saves', n=len(achados)))
        self.mostrar_save(s)
        self.falar(self.zoeira.pasta_manual(), perto=self.cartoes[1])

    def escolher_save(self, i):
        vis = self.saves_visiveis
        novo = vis[i] if 0 <= i < len(vis) else None
        if novo is not self.save_atual:
            self.save_confirmado = False
            self.backup_velho_aceito = False
            # o mapa escolhido continua (se existir no outro save): dá para comparar os saves
        self.save_atual = novo
        self.atualizar_aviso_saves()
        self.lista.selection_set(())
        self.recarregar()
        if self.trocar_aberto:
            self.preencher_lista_saves()

    def recarregar(self):
        s = self.save_atual
        if s is None:
            self.dados_save = None
            self.mostrar_mapas(None)
            self._mostrar_stats()
            self.atualizar_passos()
            return
        self._mtime_missoes = self._data_missoes(s)
        try:
            mapas = core.mapas_para_mostrar(s, self.raiz)
            self.dados_save = core.Save.abrir(s.arquivo)
        except (OSError, core.ErroSave) as e:
            self.dados_save = None
            self.mostrar_mapas(None)
            self.info.config(text=t('nao_li_save', erro=e), fg=temas.cor('erro'))
            self.atualizar_passos()
            return
        self.perfil = perfil.ler(s.pasta)
        self.mostrar_mapas(mapas)
        self._mostrar_stats()
        partes = []
        if s.steam_cloud:
            partes.append(t('steam_cloud_ativo'))
        n = len(core.listar_backups(s, self.raiz))
        partes.append(t('n_backups', n=n) if n else t('nenhum_backup_ainda'))
        n_save = len(core.listar_backups_save(s, self.raiz))
        partes.append(t('n_backups_save', n=n_save) if n_save else t('nenhum_backup_save'))
        if n or n_save:
            partes.append(t('espaco_backups', tamanho=idiomas.tamanho(core.tamanho_dos_backups(s, self.raiz))))
        self.info.config(text='  ·  '.join(partes), fg=temas.cor('fraquinho'))
        if self.foco is not None and self.foco not in self.mapas:
            self.foco = None
        self.atualizar_passos()

    def resumo_historia(self, chave):
        """(concluídas, total) da história do mapa, ou None se não houver dados."""
        if self.dados_save is None:
            return None
        try:
            plano = voltar.planejar(self.dados_save, chave)
        except core.ErroSave:
            return None
        if plano is None:
            return None
        return sum(1 for m in plano.historia if m.estado == core.CONCLUIDA), len(plano.historia)

    def mostrar_mapas(self, mapas):
        self.mapas = {m.chave: m for m in mapas or []}
        if mapas is None:
            vazio = t('passo3_sem_save')
        else:
            vazio = t('passo3_vazio')
        historias = {m.chave: self.resumo_historia(m.chave) for m in mapas or [] if not m.resetado}
        self.mudados = {}
        if self.dados_save is not None:
            for m in mapas or []:
                if m.resetado:
                    continue
                try:
                    ids = voltar.missoes_mudadas(self.dados_save, m.chave)
                except core.ErroSave:
                    ids = []
                if ids:
                    self.mudados[m.chave] = ids
        self.lista.mostrar(mapas or [], vazio, historias, alertas=set(self.mudados))

    # ---------------------------------------------------------------- ações
    def _pode_alterar(self, parent=None):
        if not self.verificar_permissao():
            messagebox.showwarning(TITULO, t('aviso_usar_faixa'), parent=parent)
            return False
        return self.checar_antes(parent)

    # Confirmação, "Pronto!" e apelido do backup em janelas próprias (os testes usam as caixinhas simples).
    janelas_visuais = True

    def _exigir_backup_completo(self):
        """Backup completo é obrigatório antes de mexer nas missões (passo 3)."""
        if core.tem_backup_save(self.save_atual, self.raiz):
            return True
        texto = self.zoeira.texto('F10')
        if zoeira.ligada():
            texto += '\n\n' + self.zoeira.texto('F11')
        if not messagebox.askyesno(TITULO, texto, icon='warning'):
            return False
        return self.fazer_backup_save(perguntar_ok=False, ja_verificado=True)

    def resetar(self):
        if self.save_atual is None:
            messagebox.showinfo(TITULO, t('nenhum_save_escolhido'))
            return
        sel = [int(i) for i in self.lista.selection()]
        if not sel:
            messagebox.showinfo(TITULO, t('selecione_mapa'))
            return
        ja = [k for k in sel if self.mapas.get(k) and self.mapas[k].resetado]
        sel = [k for k in sel if k not in ja]
        if not sel:
            messagebox.showinfo(TITULO, t('ja_resetados'))
            return
        self.falar(self.zoeira.botao_principal('resetar'), perto=self.bt_reset)
        if not self._pode_alterar():
            return
        nomes = '\n'.join(f'  • {core.nome_do_mapa(k)}' for k in sel)
        detalhes = '\n'.join(t('linha_detalhe', nome=m.nome, c=m.concluidas, a=m.em_andamento, t=m.total)
                             for m in (self.mapas[k] for k in sel))
        if ja:
            detalhes += '\n\n' + t('ignorados', nomes=', '.join(core.nome_do_mapa(k) for k in ja))
        if not self._exigir_backup_completo():
            return
        if self.janelas_visuais:
            janela = JanelaConfirmarReset(self, [self.mapas[k] for k in sel], ja)
            self.wait_window(janela)
            confirmado = janela.confirmado
        else:
            confirmado = messagebox.askyesno(TITULO, t('confirmar_reset', save=self.save_atual.nome_curto(),
                                                       detalhes=detalhes), icon='warning')
        if not confirmado:
            return
        registro.log(f'Reset pedido: {", ".join(core.nome_do_mapa(k) for k in sel)}')
        try:
            b = core.resetar_mapas(self.save_atual, sel, self.raiz)
        except (OSError, core.ErroSave) as e:
            self.mostrar_erro(e, 'Reset de missões', prefixo='nao_foi_possivel_resetar')
            self.recarregar()
            return
        registro.log('Reset concluído.')
        self.mexeu_nesta_abertura = True
        self.lista.selection_set(())
        self.recarregar()
        self.avisar_resultado(b)
        for k in sel:
            if self.lista.exists(str(k)):
                self.lista.see(str(k))
        if self.janelas_visuais:
            self._desfazer_depois_da_mudanca(JanelaPronto(self, sel))
        else:
            messagebox.showinfo(TITULO, t('reset_ok', nomes=nomes))

    def voltar_missoes(self):
        """Botão "Voltar N missões em <mapa>"."""
        if self.save_atual is None or self.foco is None:
            messagebox.showinfo(TITULO, t('selecione_mapa'))
            return
        chave, n = self.foco, self.n_voltar
        self.falar(self.zoeira.botao_principal('voltar'), perto=self.bt_voltar)
        if not self._pode_alterar():
            return
        try:
            self.dados_save = core.Save.abrir(self.save_atual.arquivo)   # o save pode ter mudado
        except (OSError, core.ErroSave) as e:
            self.mostrar_erro(e, 'Voltar missões', prefixo='nao_foi_possivel_voltar')
            return
        plano = self.plano_do_foco()
        if plano is None or plano.alvo(n) is None or not (
                voltar.minimo_seguro(self.dados_save, plano) <= n <= voltar.maximo_seguro(self.dados_save, plano)):
            messagebox.showwarning(TITULO, t('erro_voltar_invalido'))
            self.recarregar()
            return
        if not self._exigir_backup_completo():
            return
        alvo = plano.alvo(n)
        nome_alvo = self.nome_missao(plano, alvo)
        secs = [self.nome_missao(plano, s) for s in plano.secundarias_que_voltam(n)]
        de = self.nome_missao(plano, plano.atual) if not plano.concluida else t('historia_concluida_curto')
        if self.janelas_visuais:
            janela = JanelaConfirmarVoltar(self, chave, n, de, nome_alvo, secs)
            self.wait_window(janela)
            confirmado = janela.confirmado
        else:
            confirmado = messagebox.askyesno(TITULO, t('confirmar_voltar', mapa=core.nome_do_mapa(chave), n=n,
                                                       nome=nome_alvo), icon='warning')
        if not confirmado:
            return
        registro.log(f'Voltar missões pedido: {core.nome_do_mapa(chave)}, {n} (recomeçar em {alvo.id:#x})')
        try:
            b = voltar.voltar_missoes(self.save_atual, chave, n, self.raiz)
        except (OSError, core.ErroSave) as e:
            self.mostrar_erro(e, 'Voltar missões', prefixo='nao_foi_possivel_voltar')
            self.recarregar()
            return
        self.n_voltar = 1
        self.mexeu_nesta_abertura = True
        self.recarregar()
        self.avisar_resultado(b)
        if self.janelas_visuais:
            self._desfazer_depois_da_mudanca(JanelaProntoVoltar(self, chave, nome_alvo, n))
        else:
            messagebox.showinfo(TITULO, t('voltar_ok', mapa=core.nome_do_mapa(chave), nome=nome_alvo))

    def abrir_backups(self):
        if self.save_atual is not None:
            pasta = core.pasta_backups_do_save(self.save_atual, self.raiz)
            if os.path.isdir(pasta):
                os.startfile(pasta)
                return
        messagebox.showinfo(TITULO, t('sem_backups'))

    def abrir_pasta_backups(self):
        """Pasta deste save no programa (tem Backups_MISSIONS e Backups_SAVE)."""
        if self.save_atual is not None:
            pasta = os.path.dirname(core.pasta_backups_do_save(self.save_atual, self.raiz))
            if os.path.isdir(pasta):
                os.startfile(pasta)
                return
        messagebox.showinfo(TITULO, t('sem_backups'))

    def janela_restaurar(self):
        if self.save_atual is None:
            messagebox.showinfo(TITULO, t('nenhum_save_escolhido'))
            return
        backups = core.listar_backups(self.save_atual, self.raiz)
        if not backups:
            messagebox.showinfo(TITULO, self.zoeira.texto('K07') + '\n\n' + t('sem_backups_explica'))
            return
        JanelaRestaurar(self, backups)

    # ------------------------------------------------------- save completo
    def pedir_backup_save(self, parent=None):
        """Botões de backup completo: pergunta um apelido opcional e faz o backup."""
        if self.save_atual is None:
            messagebox.showinfo(TITULO, t('nenhum_save_escolhido'), parent=parent)
            return False
        apelido = ''
        if self.janelas_visuais:
            janela = JanelaApelido(self, parent=parent)
            self.wait_window(janela)
            if janela.apelido is None:
                return False
            apelido = janela.apelido
        return self.fazer_backup_save(parent=parent, apelido=apelido)

    def fazer_backup_save(self, perguntar_ok=True, parent=None, ja_verificado=False, apelido=''):
        """Copia a pasta inteira do save. Devolve True se deu certo."""
        if self.save_atual is None:
            messagebox.showinfo(TITULO, t('nenhum_save_escolhido'), parent=parent)
            return False
        if not ja_verificado and not self._pode_alterar(parent=parent):
            return False
        self.config(cursor='watch')
        self.update_idletasks()
        try:
            antes = len(core.listar_backups_save(self.save_atual, self.raiz))
        except OSError:
            antes = 0
        try:
            b = core.fazer_backup_save_completo(self.save_atual, self.raiz, apelido=apelido)
        except (OSError, core.ErroSave) as e:
            self.config(cursor='')
            self.mostrar_erro(e, 'Backup do save completo', prefixo='nao_foi_possivel_backup_save', parent=parent)
            return False
        finally:
            self.config(cursor='')
        self.backup_velho_aceito = False
        self.recarregar()
        self.avisar_resultado(b)
        if self.janelas_visuais:
            self.falar(self.zoeira.backup_feito(idiomas.tamanho(b.tamanho), apelido,
                                                passou_do_limite=antes >= core.LIMITE_SAVE), livre=True)
        elif perguntar_ok:
            messagebox.showinfo(TITULO, t('backup_save_ok', arquivos=b.arquivos, tamanho=idiomas.tamanho(b.tamanho),
                                          pasta=b.pasta), parent=parent)
        return True

    def fazer_backup_de_todos(self, parent=None):
        """Backup completo de todos os saves encontrados (primeira vez). Devolve (feitos, bytes, falhas)
        ou (None, 0, 0) se não deu para começar."""
        if self.bloqueado:
            messagebox.showwarning(TITULO, t('aviso_usar_faixa'), parent=parent)
            return None, 0, 0
        if not self.checar_antes(parent=parent):
            return None, 0, 0
        feitos, tamanho, falhas = 0, 0, 0
        self.config(cursor='watch')
        try:
            for s in list(self.saves):
                try:
                    b = core.fazer_backup_save_completo(s, self.raiz, apelido=t('apelido_todos'))
                    feitos += 1
                    tamanho += b.tamanho
                except (OSError, core.ErroSave) as e:
                    falhas += 1
                    registro.log_erro(f'Backup de todos os saves: falhou em {s.pasta}', e)
                if parent is not None:
                    parent.update_idletasks()
        finally:
            self.config(cursor='')
        self.backup_velho_aceito = False
        self.recarregar()
        return feitos, tamanho, falhas

    def abrir_backups_save(self):
        if self.save_atual is not None:
            pasta = core.pasta_backups_save_completo(self.save_atual, self.raiz)
            if os.path.isdir(pasta):
                os.startfile(pasta)
                return
        messagebox.showinfo(TITULO, t('sem_backups_save', bt=idiomas.sem_icone(t('bt_backup_save'))))

    def janela_restaurar_save(self):
        if self.save_atual is None:
            messagebox.showinfo(TITULO, t('nenhum_save_escolhido'))
            return
        backups = core.listar_backups_save(self.save_atual, self.raiz)
        if not backups:
            messagebox.showinfo(TITULO, t('sem_backups_save', bt=idiomas.sem_icone(t('bt_backup_save'))))
            return
        JanelaRestaurarSave(self, backups)


class CartaoModo(tk.Frame):
    """Metade do controle "Resetar tudo | Voltar missões": a marcada fica clara, com a cor da opção."""

    def __init__(self, pai, icone, titulo, sub, comando, cor='destaque'):
        c = temas.CORES[temas.atual()]
        super().__init__(pai, bg=c['sup2'], cursor='hand2')
        self.comando, self.ativo, self.marcado, self.cor = comando, True, False, cor
        self.titulo = tk.Label(self, text=f'{icone}  {titulo}', bd=0, font=temas.fonte(10, 'bold'))
        self.titulo.pack(pady=px(8))
        self.sub = tk.Label(self)          # (sem subtítulo no visual novo; fica para compatibilidade)
        for w in (self, self.titulo):
            w.bind('<Button-1>', lambda e: self.ativo and self.comando())
            w.bind('<Enter>', lambda e: self._passar(True))
            w.bind('<Leave>', lambda e: self._passar(False))
        self._hover = False

    def _passar(self, dentro):
        self._hover = dentro
        self.definir(self.marcado, ativo=self.ativo)

    def definir(self, marcado, sub=None, ativo=True):
        c = temas.CORES[temas.atual()]
        self.marcado, self.ativo = marcado, ativo
        if marcado and ativo:
            bg, fg = c['sup'], c.get(self.cor, c['destaque'])
        else:
            bg = c['hover'] if self._hover and ativo else c['sup2']
            fg = c['fraco'] if ativo else c['fraquinho']
        self.configure(bg=bg, cursor='hand2' if ativo else '')
        self.titulo.configure(bg=bg, fg=fg, cursor='hand2' if ativo else '')

    def invoke(self):
        if self.ativo:
            return self.comando()


class ListaMapas(comp.AreaRolavel):
    """Lista de mapas: quadradinho da cor do mapa, nome, barrinha e "História c/t".

    Funciona parecido com a lista antiga (Treeview): selection_set, selection, item,
    exists, see e get_children usam a chave do mapa como texto ('21').
    No modo "Resetar tudo" cada linha tem caixinha (vários mapas); no modo "Voltar missões",
    clicar escolhe um mapa só."""

    def __init__(self, pai, ao_mudar, ao_focar):
        super().__init__(pai, largura=None, fundo=temas.cor('sup'), margem=0)
        self.ao_mudar, self.ao_focar = ao_mudar, ao_focar
        self.linhas = {}
        self.ordem = []
        self._sel = []
        self.vazio = None
        self.ativa = True
        self.caixinhas = True

    # --- como o Treeview
    def get_children(self, _=''):
        return tuple(self.ordem)

    def exists(self, iid):
        return str(iid) in self.linhas

    def selection(self):
        return tuple(self._sel)

    def selection_set(self, itens):
        if isinstance(itens, (str, int)):
            itens = (itens,)
        self._sel = [str(i) for i in itens if str(i) in self.linhas]
        self._redesenhar()
        if self.ao_mudar:
            self.ao_mudar()

    def item(self, iid):
        linha = self.linhas[str(iid)]
        m = linha.mapa
        nome = f'{m.nome}   —   {t("sufixo_resetado")}' if m.resetado else m.nome
        return {'values': [nome, m.concluidas, m.em_andamento, m.total],
                'tags': ('resetado',) if m.resetado else ()}

    def see(self, iid):
        linha = self.linhas.get(str(iid))
        if linha is not None:
            self.mostrar_linha(linha)

    def mostrar_linha(self, widget):
        comp.AreaRolavel.mostrar(self, widget)

    # --- desenho
    def ativar(self, ativa, caixinhas):
        if ativa != self.ativa or caixinhas != self.caixinhas:
            self.ativa, self.caixinhas = ativa, caixinhas
            self._redesenhar(forcar=True)

    def _redesenhar(self, forcar=False):
        app = self.winfo_toplevel()
        foco = str(getattr(app, 'foco', None))
        for iid, linha in self.linhas.items():
            linha.desenhar(iid in self._sel, foco=(iid == foco), forcar=forcar)

    def atualizar_dicas(self):
        pass

    def mostrar(self, mapas, texto_vazio='', historias=None, alertas=()):
        for w in self.dentro.winfo_children():
            w.destroy()
        self.linhas, self.ordem = {}, []
        antes = self._sel
        self._sel = []
        if not mapas:
            self.vazio = tk.Label(self.dentro, text=texto_vazio, bg=temas.cor('sup'), fg=temas.cor('fraco'),
                                  font=temas.fonte(9), pady=px(14), wraplength=px(300), justify='left')
            self.vazio.pack(fill='x')
            return
        for m in mapas:
            iid = str(m.chave)
            linha = LinhaMapa(self.dentro, iid, m, self._clique, (historias or {}).get(m.chave),
                              alerta=m.chave in alertas)
            linha.pack(fill='x')
            self.linhas[iid] = linha
            self.ordem.append(iid)
        self._sel = [i for i in antes if i in self.linhas]
        self._redesenhar(forcar=True)
        if self.filtro != ('', False):
            self.filtrar(*self.filtro)

    filtro = ('', False)

    def visiveis(self):
        return tuple(i for i in self.ordem if self.linhas[i].winfo_manager())

    def filtrar(self, texto, so_com_progresso):
        """Busca pelo nome e filtro "Com progresso" (só esconde linhas; as marcações continuam)."""
        self.filtro = (texto, so_com_progresso)
        if not self.linhas:
            return
        busca = _sem_acento(texto)
        for i in self.ordem:
            self.linhas[i].pack_forget()
        achou = False
        for i in self.ordem:
            m = self.linhas[i].mapa
            if busca and busca not in _sem_acento(m.nome):
                continue
            if so_com_progresso and not (m.concluidas or m.em_andamento):
                continue
            self.linhas[i].pack(fill='x')
            achou = True
        if self.vazio is not None:
            try:
                self.vazio.destroy()
            except tk.TclError:
                pass
            self.vazio = None
        if not achou:
            zo = getattr(self.winfo_toplevel(), 'zoeira', None)
            texto = t('busca_nada')
            if zo is not None:
                texto = (zo.texto('H06') if so_com_progresso and not busca else None) or zo.texto('H05')
            self.vazio = tk.Label(self.dentro, text=texto, bg=temas.cor('sup'), fg=temas.cor('fraco'),
                                  font=temas.fonte(9), pady=px(14), wraplength=px(300))
            self.vazio.pack(fill='x')

    def _clique(self, iid):
        if not self.ativa:
            return
        if self.ao_focar:
            self.ao_focar(int(iid))

    def alternar(self, iid):
        if iid in self._sel:
            self._sel.remove(iid)
        else:
            self._sel.append(iid)
        self._redesenhar()
        if self.ao_mudar:
            self.ao_mudar()


class LinhaMapa(tk.Frame):
    def __init__(self, pai, iid, mapa, ao_clicar, historia=None, alerta=False):
        self.sup = temas.cor('sup')
        super().__init__(pai, bg=self.sup, cursor='hand2')
        self.iid, self.mapa, self.ao_clicar, self.historia = iid, mapa, ao_clicar, historia
        self.alerta_atualizacao = alerta     # o jogo mudou missões deste mapa numa atualização
        self.marcada = self.focada = None
        self._hover = False
        self._caixinhas = None
        self.marca = tk.Frame(self, bg=self.sup, width=max(3, px(3)))      # barrinha verde do mapa escolhido
        self.caixa = tk.Label(self, bd=0, bg=self.sup)
        self.cor = self.marca                                               # (nome antigo)
        self.nome = tk.Label(self, text=mapa.nome, anchor='w', bd=0, bg=self.sup, font=temas.fonte(10))
        self.barra = tk.Label(self, bd=0, bg=self.sup)
        self.n = tk.Label(self, anchor='e', bd=0, bg=self.sup, font=temas.fonte(8))
        self.alerta = tk.Label(self, text='⚠' if alerta else '', bd=0, bg=self.sup, fg=temas.cor('aviso'),
                               font=temas.fonte(9, 'bold'))
        self.marca.grid(row=0, column=0, sticky='ns')
        self.caixa.grid(row=0, column=1, padx=(px(8), px(6)), pady=px(7))
        self.nome.grid(row=0, column=2, sticky='ew')
        self.alerta.grid(row=0, column=3, padx=(px(4), 0))
        self.barra.grid(row=0, column=4, padx=(px(6), px(6)))
        self.n.grid(row=0, column=5, sticky='e', padx=(0, px(12)))
        self.columnconfigure(2, weight=1)
        self.columnconfigure(5, minsize=px(70))
        if alerta:
            comp.Dica(self.alerta, lambda: t('dica_mapa_atualizado'))
        for w in (self, self.caixa, self.nome, self.alerta, self.barra, self.n):
            w.bind('<Button-1>', lambda e: self.ao_clicar(self.iid))
            w.bind('<Enter>', lambda e: self._passar(True))
            w.bind('<Leave>', lambda e: self._passar(False))
        comp.Dica(self.nome, self.dica)

    def dica(self):
        m = self.mapa
        if m.resetado:
            return t('dica_mapa_resetado', t=m.total)
        texto = t('dica_mapa', c=m.concluidas, a=m.em_andamento, t=m.total)
        return texto + '\n⚠ ' + t('dica_mapa_atualizado') if self.alerta_atualizacao else texto

    def _passar(self, dentro):
        if dentro == self._hover:
            return
        self._hover = dentro
        self.desenhar(self.marcada, self.focada, forcar=True)

    def desenhar(self, marcada, foco=False, forcar=False):
        lista = self.master.master.master   # dentro -> canvas -> ListaMapas
        ativa = getattr(lista, 'ativa', True)
        caixinhas = getattr(lista, 'caixinhas', True)
        if marcada == self.marcada and foco == self.focada and caixinhas == self._caixinhas and not forcar:
            return
        self.marcada, self.focada, self._caixinhas = marcada, foco, caixinhas
        c = temas.CORES[temas.atual()]
        destacada = (marcada if caixinhas else foco) and ativa
        bg = c['destaque_suave'] if destacada else (c['hover'] if self._hover and ativa else c['sup'])
        for w in (self, self.caixa, self.nome, self.alerta, self.barra, self.n):
            w.configure(bg=bg, cursor='hand2' if ativa else '')
        m = self.mapa
        self.marca.configure(bg=c['destaque'] if foco and ativa else bg)
        if caixinhas:
            if m.resetado:
                self.caixa.configure(image=comp.img_vazia(self, bg, px(16), px(16)))
            else:
                self.caixa.configure(image=comp.img_caixa(self, bool(marcada) and ativa, bg))
            self.caixa.grid()
        else:
            self.caixa.configure(image=comp.img_vazia(self, bg, px(1), px(16)))
        texto_cor = c['texto'] if ativa else c['fraquinho']
        self.nome.configure(fg=c['fraco'] if m.resetado else texto_cor,
                            font=temas.fonte(10, 'bold') if destacada or (foco and ativa) else temas.fonte(10))
        if m.resetado:
            self.barra.configure(image=comp.img_barra(self, 0, c['fraquinho'], bg, largura=px(56)))
            self.n.configure(text=t('mapa_resetado_curto'), fg=c['destaque'] if ativa else c['fraquinho'])
            return
        if self.historia:
            feitas, total = self.historia
            fracao = feitas / total if total else 0
            texto = t('hist_n', c=feitas, t=total)
        else:
            fracao = m.concluidas / m.total if m.total else 0
            texto = f'{m.concluidas}/{m.total}'
        self.barra.configure(image=comp.img_barra(self, fracao, c['destaque'], bg, largura=px(56)))
        self.n.configure(text=texto, fg=c['fraco'] if ativa else c['fraquinho'])


class Janela(tk.Toplevel):
    """Base das janelas: cores do tema, presa na frente da principal, centralizada."""

    def __init__(self, app, titulo, parent=None, redimensionar=False):
        super().__init__(parent or app)
        # Escondida enquanto é montada: só aparece já no lugar certo (senão ela "pula" na tela)
        self.withdraw()
        self._posicionada = False
        self.app = app
        self.title(titulo)
        self.resizable(redimensionar, redimensionar)
        temas.preparar_janela(self)
        self.transient(parent or app)
        self._grab_anterior = self.grab_current()
        _modal(self)
        pai = parent or app
        # aparece quando a montagem acabar (o comando fica na janela principal, ver animar_entrada)
        self._root().after(0, lambda: self._aparecer(pai))
        balao = getattr(app, 'balao', None)
        if balao is not None and balao.aberto() and balao.fala is not None:
            fala, perto = balao.fala, balao.perto
            balao.fechar()
            app.falar(fala, livre=True, perto=perto)    # volta quando a janela fechar

    def geometry(self, novo=None):
        """Igual ao do Tk, mas guarda o tamanho pedido (para centralizar antes de aparecer)."""
        if novo and 'x' in novo.split('+')[0]:
            try:
                self._tamanho_pedido = tuple(int(v) for v in novo.split('+')[0].split('x'))
            except ValueError:
                pass
        return super().wm_geometry(novo)

    wm_geometry = geometry

    def _aparecer(self, pai):
        """Mostra a janela já montada e posicionada (no meio da principal, se ninguém a pôs em outro
        lugar), com o esmaecer de entrada."""
        try:
            if not self.winfo_exists() or self.state() != 'withdrawn':
                return
            if not self._posicionada:
                _centralizar(self, pai)
            temas.barra_de_titulo(self)          # barra de cima clara/escura igual ao tema do app
            animar = not temas.menos_animacoes()
            if animar:
                self.attributes('-alpha', 0.0)
            self.deiconify()
            if animar:
                animar_entrada(self)
            _modal(self)
        except tk.TclError:
            pass

    def destroy(self):
        anterior = getattr(self, '_grab_anterior', None)
        super().destroy()
        if anterior is not None and anterior is not self:
            try:
                if anterior.winfo_exists():
                    anterior.grab_set()   # devolve o foco preso para a janela de trás
            except tk.TclError:
                pass


class JanelaRestaurar(Janela):
    """Lista os backups e mostra, para o escolhido, como cada mapa ficaria."""

    def __init__(self, app, backups):
        super().__init__(app, t('rest_titulo'), redimensionar=True)
        self.backups = backups
        self.cache = {}
        self.geometry(f'{px(920)}x{px(620)}')
        self.minsize(px(760), px(480))

        corpo = ttk.Frame(self, padding=px(20))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, t('rest_titulo').upper(), negrito=True, tamanho=13).pack(anchor='w')
        rotulo(corpo, app.zoeira.texto('K01') + '\n' + t('rest_intro'), 'fraco', 10, wraplength=px(860),
               justify='left').pack(
            fill='x', pady=(px(6), px(12)))

        rotulo(corpo, t('rest_passo1'), negrito=True).pack(fill='x')
        cima = ttk.Frame(corpo)
        cima.pack(fill='x', pady=px(6))
        self.lista = ttk.Treeview(cima, columns=('data', 'hora', 'oque'), show='headings',
                                  selectmode='browse', height=6)
        for col, chave, larg, anc in [('data', 'col_data', 100, 'center'), ('hora', 'col_hora', 80, 'center'),
                                      ('oque', 'col_motivo', 600, 'w')]:
            self.lista.heading(col, text=t(chave))
            self.lista.column(col, width=px(larg), anchor=anc, stretch=(col == 'oque'))
        self.lista.tag_configure('original', background=temas.cor('destaque_suave'),
                                 foreground=temas.cor('destaque'), font=temas.fonte(10, 'bold'))
        # O backup original (🔒, de antes do primeiro uso) fica sempre em cima, destacado.
        ordem = sorted(range(len(backups)), key=lambda i: (not backups[i].protegido, i))
        for i in ordem:
            b = backups[i]
            if b.protegido:
                motivo, tags = f'🔒 {t("backup_original")}   ·   {b.titulo}', ('original',)
            else:
                motivo, tags = b.titulo, ()
            self.lista.insert('', 'end', iid=str(i), tags=tags,
                              values=(idiomas.data(b.quando), f'{b.quando:%H:%M:%S}', motivo))
        barra = ttk.Scrollbar(cima, orient='vertical', command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        self.lista.pack(side='left', fill='x', expand=True)
        barra.pack(side='left', fill='y')
        self.lista.bind('<<TreeviewSelect>>', lambda e: self.mostrar_detalhes())
        rotulo(corpo, t('rest_original_nota'), 'destaque', 9, wraplength=px(860), justify='left').pack(fill='x')
        rotulo(corpo, t('limite_backups', n=core.LIMITE_MISSOES), 'fraquinho', 9).pack(fill='x')

        rotulo(corpo, t('rest_passo2'), negrito=True).pack(fill='x', pady=(px(12), 0))
        baixo = ttk.Frame(corpo)
        baixo.pack(fill='both', expand=True, pady=px(6))
        self.det = ttk.Treeview(baixo, columns=('mapa', 'agora', 'backup'), show='headings', selectmode='none')
        for col, chave, larg, anc in [('mapa', 'col_mapa', 300, 'w'), ('agora', 'col_agora', 250, 'center'),
                                      ('backup', 'col_depois', 250, 'center')]:
            self.det.heading(col, text=t(chave))
            self.det.column(col, width=px(larg), anchor=anc, stretch=True)
        self.det.tag_configure('diferente', background=temas.cor('diferente_fundo'))
        barra2 = ttk.Scrollbar(baixo, orient='vertical', command=self.det.yview)
        self.det.configure(yscrollcommand=barra2.set)
        self.det.pack(side='left', fill='both', expand=True)
        barra2.pack(side='left', fill='y')
        self.resumo = ttk.Label(corpo, text='', style='Fraco.TLabel')
        self.resumo.pack(fill='x')

        bts = ttk.Frame(corpo)
        bts.pack(side='bottom', fill='x', pady=(px(12), 0), before=corpo.winfo_children()[0])
        ttk.Button(bts, text=t('bt_restaurar_este'), style='Primario.TButton', command=self.restaurar).pack(side='left')
        ttk.Button(bts, text=t('bt_abrir_pasta_backup'), command=self.abrir_pasta).pack(side='left', padx=px(8))
        ttk.Button(bts, text=t('bt_fechar'), command=self.destroy).pack(side='right')

        self.lista.selection_set('0')
        _centralizar(self, app)

    def backup_escolhido(self):
        sel = self.lista.selection()
        return self.backups[int(sel[0])] if sel else None

    @staticmethod
    def _texto(m):
        if m is None:
            return t('txt_sem_missoes')
        if m.resetado:
            return t('txt_resetado', t=m.total)
        return t('txt_progresso', c=m.concluidas, t=m.total, a=m.em_andamento)

    def mostrar_detalhes(self):
        b = self.backup_escolhido()
        self.det.delete(*self.det.get_children())
        if b is None:
            return
        if b.pasta not in self.cache:
            try:
                self.cache[b.pasta] = {m.chave: m for m in core.mapas_do_backup(b)}
            except (OSError, core.ErroSave) as e:
                self.cache[b.pasta] = None
                self.resumo.config(text=t('backup_ilegivel', erro=e))
        no_backup = self.cache[b.pasta]
        if no_backup is None:
            return
        agora = self.app.mapas
        mudam = 0
        for k in sorted(set(agora) | set(no_backup)):
            a, d = agora.get(k), no_backup.get(k)
            ta, td = self._texto(a), self._texto(d)
            diferente = ta != td
            mudam += diferente
            self.det.insert('', 'end', values=(core.nome_do_mapa(k), ta, td),
                            tags=('diferente',) if diferente else ())
        texto = t('nenhum_muda') if not mudam else t('n_mudam', n=mudam)
        if b.protegido:
            texto = self.app.zoeira.texto('K02') + '  ' + texto
        self.resumo.config(text=texto)

    def abrir_pasta(self):
        b = self.backup_escolhido()
        if b and os.path.isdir(b.pasta):
            os.startfile(b.pasta)

    def restaurar(self):
        b = self.backup_escolhido()
        if b is None:
            return
        if not self.app._pode_alterar(parent=self):
            return
        if not messagebox.askyesno(TITULO, t('confirmar_restaurar', save=self.app.save_atual.nome_curto(),
                                             quando=idiomas.data_hora(b.quando, segundos=True), titulo=b.titulo),
                                   parent=self):
            return
        registro.log(f'Restaurar backup de missões: {b.pasta}')
        try:
            novo = core.restaurar_backup(self.app.save_atual, b, self.app.raiz)
        except (OSError, core.ErroSave) as e:
            self.app.mostrar_erro(e, 'Restaurar backup de missões', prefixo='nao_foi_possivel_restaurar', parent=self)
            return
        registro.log('Backup de missões restaurado.')
        self.destroy()
        self.app.mexeu_nesta_abertura = True
        self.app.recarregar()
        self.app.avisar_resultado(novo)
        if self.app.janelas_visuais:
            self.app.falar(self.app.zoeira.restaurou(), livre=True, perto=self.app.bt_restaurar)
        else:
            messagebox.showinfo(TITULO, t('backup_restaurado'))


class JanelaRestaurarSave(Janela):
    """Lista os backups do save completo e devolve o escolhido."""

    def __init__(self, app, backups):
        super().__init__(app, t('rest_save_titulo'), redimensionar=True)
        self.backups = backups
        self.geometry(f'{px(860)}x{px(470)}')
        self.minsize(px(700), px(400))

        corpo = ttk.Frame(self, padding=px(20))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, t('rest_save_titulo').upper(), negrito=True, tamanho=13).pack(anchor='w')
        rotulo(corpo, app.zoeira.texto('K03') + '\n' + t('rest_save_intro'), 'fraco', 10, wraplength=px(800),
               justify='left').pack(
            fill='x', pady=(px(6), px(12)))
        rotulo(corpo, t('rest_passo1'), negrito=True).pack(fill='x')
        meio = ttk.Frame(corpo)
        meio.pack(fill='both', expand=True, pady=px(6))
        self.lista = ttk.Treeview(meio, columns=('data', 'hora', 'oque', 'tamanho'), show='headings',
                                  selectmode='browse')
        for col, chave, larg, anc in [('data', 'col_data', 100, 'center'), ('hora', 'col_hora', 80, 'center'),
                                      ('oque', 'col_motivo', 480, 'w'), ('tamanho', 'col_tamanho', 90, 'center')]:
            self.lista.heading(col, text=t(chave))
            self.lista.column(col, width=px(larg), anchor=anc, stretch=(col == 'oque'))
        for i, b in enumerate(backups):
            motivo = f'{b.titulo}     {t("backup_protegido_save", dias=core.DIAS_PROTECAO_SAVE)}' if b.protegido else b.titulo
            self.lista.insert('', 'end', iid=str(i), values=(idiomas.data(b.quando), f'{b.quando:%H:%M:%S}',
                                                              motivo, idiomas.tamanho(b.tamanho)))
        barra = ttk.Scrollbar(meio, orient='vertical', command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        self.lista.pack(side='left', fill='both', expand=True)
        barra.pack(side='left', fill='y')
        rotulo(corpo, t('limite_backups_save', n=core.LIMITE_SAVE, dias=core.DIAS_PROTECAO_SAVE), 'fraquinho', 9,
               wraplength=px(800), justify='left').pack(fill='x')

        bts = ttk.Frame(corpo)
        bts.pack(side='bottom', fill='x', pady=(px(12), 0), before=corpo.winfo_children()[0])
        ttk.Button(bts, text=t('bt_restaurar_save_este'), style='Primario.TButton',
                   command=self.restaurar).pack(side='left')
        ttk.Button(bts, text=t('bt_abrir_pasta'), command=self.app.abrir_backups_save).pack(side='left', padx=px(8))
        ttk.Button(bts, text=t('bt_fechar'), command=self.destroy).pack(side='right')
        self.lista.selection_set('0')
        _centralizar(self, app)

    def backup_escolhido(self):
        sel = self.lista.selection()
        return self.backups[int(sel[0])] if sel else None

    def restaurar(self):
        b = self.backup_escolhido()
        if b is None:
            return
        if not self.app._pode_alterar(parent=self):
            return
        if not messagebox.askyesno(TITULO, t('confirmar_restaurar_save', save=self.app.save_atual.nome_curto(),
                                             quando=idiomas.data_hora(b.quando, segundos=True), titulo=b.titulo),
                                   icon='warning', parent=self):
            return
        self.config(cursor='watch')
        self.update_idletasks()
        try:
            antes = core.restaurar_save_completo(self.app.save_atual, b, self.app.raiz)
        except (OSError, core.ErroSave) as e:
            self.config(cursor='')
            self.app.mostrar_erro(e, 'Restaurar save completo', prefixo='nao_foi_possivel_restaurar', parent=self)
            return
        self.destroy()
        self.app.mexeu_nesta_abertura = True
        self.app.recarregar()
        self.app.avisar_resultado(antes)
        if self.app.janelas_visuais:
            self.app.falar(self.app.zoeira.restaurou(completo=True), livre=True, perto=self.app.bt_restaurar_save)
        else:
            messagebox.showinfo(TITULO, t('save_restaurado'))


def _linha_com_icone(pai, estado, texto, simbolo='!', largura=None, fundo=None):
    """Linha com um circulinho (✓ verde, ! amarelo ou número) e o texto ao lado."""
    linha = tk.Frame(pai, bg=fundo or temas.cor('fundo'))
    linha.pack(fill='x', pady=px(4))
    circ = comp.Circulo(linha, simbolo, fundo=fundo, tam=px(22))
    circ.definir(estado)
    circ.itemconfigure(circ._txt, font=temas.fonte(9, 'bold'))
    circ.pack(side='left', anchor='n', padx=(0, px(12)))
    rotulo(linha, texto, wraplength=largura or px(460), justify='left', fundo=fundo).pack(side='left', fill='x')
    return linha


class JanelaConfirmarReset(Janela):
    """Confirmação do reset: cada mapa com o progresso de hoje → "começa do zero"."""

    MAXIMO_LINHAS = 8

    def __init__(self, app, mapas, ignorados=()):
        n = len(mapas)
        super().__init__(app, t('conf_janela'))
        self.confirmado = False
        self.protocol('WM_DELETE_WINDOW', self.cancelar)
        c = temas.CORES[temas.atual()]
        sup = c['sup']

        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        cab = ttk.Frame(corpo)
        cab.pack(fill='x')
        icone = comp.Circulo(cab, '↺', tam=px(40))
        icone.definir('atual')
        icone.itemconfigure(icone._txt, font=temas.fonte(15, 'bold'))
        icone.pack(side='left', padx=(0, px(14)))
        textos = ttk.Frame(cab)
        textos.pack(side='left', fill='x')
        self.titulo = (t('conf_titulo_um') if n == 1 else t('conf_titulo_varios', n=n)).upper()
        rotulo(textos, self.titulo, negrito=True, tamanho=13).pack(anchor='w')
        rotulo(textos, t('conf_save', save=app.save_atual.nome_curto()), 'fraco', 9).pack(anchor='w')

        lista = tk.Frame(corpo, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        lista.pack(fill='x', pady=(px(16), px(4)))
        lista.columnconfigure(0, weight=1)
        for i, m in enumerate(mapas[:self.MAXIMO_LINHAS]):
            py_ = (px(10) if i == 0 else px(3), px(10) if i == min(n, self.MAXIMO_LINHAS) - 1 else px(3))
            rotulo(lista, m.nome, negrito=True, fundo=sup).grid(row=i, column=0, sticky='w', padx=(px(14), px(10)),
                                                                pady=py_)
            rotulo(lista, t('conf_hoje', c=m.concluidas, t=m.total), 'fraco', 9, fundo=sup).grid(
                row=i, column=1, sticky='e', pady=py_)
            rotulo(lista, '→', 'destaque', 11, negrito=True, fundo=sup).grid(row=i, column=2, padx=px(10), pady=py_)
            rotulo(lista, t('conf_zero'), 'destaque', 9, negrito=True, fundo=sup).grid(
                row=i, column=3, sticky='w', padx=(0, px(14)), pady=py_)
        if n > self.MAXIMO_LINHAS:
            rotulo(lista, t('conf_mais', n=n - self.MAXIMO_LINHAS), 'fraco', 9, fundo=sup).grid(
                row=self.MAXIMO_LINHAS, column=0, columnspan=4, sticky='w', padx=px(14), pady=(0, px(10)))
        if ignorados:
            rotulo(corpo, t('ignorados', nomes=', '.join(core.nome_do_mapa(k) for k in ignorados)), 'fraquinho',
                   9, wraplength=px(500), justify='left').pack(fill='x')

        outros = len([k for k in app.mapas if k not in {m.chave for m in mapas}])
        checks = ttk.Frame(corpo)
        checks.pack(fill='x', pady=(px(12), 0))
        _linha_com_icone(checks, 'feito', t('conf_outros', n=outros))
        _linha_com_icone(checks, 'feito', t('conf_backup'))
        _linha_com_icone(checks, 'aviso', t('conf_desfazer', restaurar=idiomas.sem_icone(t('bt_restaurar_missoes'))))
        self.texto_abrir = texto_abrir_jogo(app)
        _linha_com_icone(checks, 'atual', self.texto_abrir)
        total = len([m for m in app.mapas.values() if not m.resetado])
        self.extra = app.zoeira.texto('J03' if n > 1 and n >= total else 'J01')
        if self.extra:
            rotulo(corpo, self.extra, 'fraco', 9, wraplength=px(500), justify='left').pack(anchor='w', pady=(px(10), 0))

        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(18), 0))
        self.bt_sim = ttk.Button(bts, text=t('conf_sim_um') if n == 1 else t('conf_sim_varios', n=n),
                                 style='Primario.TButton', command=self.confirmar)
        self.bt_sim.pack(side='right')
        ttk.Button(bts, text=t('bt_cancelar'), command=self.cancelar).pack(side='right', padx=(0, px(10)))
        self.bind('<Escape>', lambda e: self.cancelar())
        _centralizar(self, app)
        self.bt_sim.focus_set()

    def confirmar(self):
        self.confirmado = True
        self.destroy()

    def cancelar(self):
        self.confirmado = False
        self.destroy()


def texto_abrir_jogo(app, agora=False):
    """'Depois, abra o jogo pela STEAM.' (ou EPIC), para não mexer num save e abrir o jogo pela outra."""
    s = app.save_atual
    plat = s.plataforma if s is not None and s.plataforma in ('Steam', 'Epic') else None
    if agora:
        return t('il_abra_jogo_pela', plat=plat.upper()) if plat else t('il_abra_jogo')
    return t('abrir_pela', plat=plat.upper()) if plat else t('abrir_pelo_jogo')


def _linhas_fixas_do_pronto(corpo, app):
    """No "Pronto!": como desfazer."""
    # (o "abra o jogo pela ..." já é o passo 1 do quadro, então fica só o lembrete de desfazer)
    rotulo(corpo, app.zoeira.texto('J10'), 'fraco', 9, wraplength=px(500), justify='left').pack(
        anchor='w', pady=(px(8), 0))


def _link_do_canal(pai):
    """▶ discreto para o canal do Sherpa (no "Pronto!")."""
    if LINK_YOUTUBE:
        comp.Link(pai, t('pronto_canal'), lambda: abrir_link(LINK_YOUTUBE), tamanho=8, cor=temas.cor('fraquinho'),
                  sublinhado=False).pack(side='left', padx=(px(14), 0))


class JanelaPronto(Janela):
    """Depois do reset: "Pronto!" e o que fazer agora."""

    def __init__(self, app, chaves):
        super().__init__(app, t('pronto_janela'))
        n = len(chaves)
        c = temas.CORES[temas.atual()]
        corpo = ttk.Frame(self, padding=(px(30), px(24), px(30), px(20)))
        corpo.pack(fill='both', expand=True)
        icone = comp.Circulo(corpo, '', tam=px(56))
        icone.definir('feito')
        icone.pack(anchor='w')
        zo = app.zoeira
        if n == 1:
            self.titulo = zo.texto_do_baralho('pronto_um', ('J04', 'J05', 'J06'), mapa=core.nome_do_mapa(chaves[0]))
        else:
            self.titulo = zo.texto('J07', n=n)
        self.titulo = self.titulo.upper()
        rotulo(corpo, self.titulo, negrito=True, tamanho=14, wraplength=px(500), justify='left').pack(
            anchor='w', pady=(px(14), px(4)))
        nomes = juntar_nomes(core.nome_do_mapa(k) for k in chaves)
        rotulo(corpo, f'{nomes}. ' + t('pronto_sub'), 'fraco', 10, wraplength=px(500), justify='left').pack(
            anchor='w')

        sup = c['sup']
        agora = tk.Frame(corpo, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        agora.pack(fill='x', pady=(px(18), 0))
        dentro = tk.Frame(agora, bg=sup)
        dentro.pack(fill='x', padx=px(16), pady=px(14))
        rotulo(dentro, t('pronto_agora').upper(), negrito=True, tamanho=9, fundo=sup).pack(anchor='w',
                                                                                          pady=(0, px(6)))
        self.texto_abrir = texto_abrir_jogo(app, agora=True)
        for i, texto in enumerate((self.texto_abrir, t('il_local'), t('il_entre_mapa')), start=1):
            _linha_com_icone(dentro, 'atual' if i == 1 else 'espera', texto, simbolo=str(i), fundo=sup)
        _linhas_fixas_do_pronto(corpo, app)

        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(20), 0))
        ttk.Button(bts, text=t('pronto_outros'), style='Primario.TButton', command=self.destroy).pack(side='right')
        ttk.Button(bts, text=t('pronto_desfazer'), command=self.desfazer).pack(side='left')
        _link_do_canal(bts)
        _centralizar(self, app)

    def desfazer(self):
        self.destroy()
        self.app.janela_restaurar()


class JanelaConfirmarVoltar(Janela):
    """Confirmação do "Voltar missões": de onde para onde, o que volta junto e os avisos."""

    def __init__(self, app, chave, n, de, para, secundarias):
        super().__init__(app, t('conf_janela'))
        self.confirmado = False
        self.protocol('WM_DELETE_WINDOW', self.cancelar)
        c = temas.CORES[temas.atual()]
        sup = c['sup']
        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        cab = ttk.Frame(corpo)
        cab.pack(fill='x')
        icone = comp.Circulo(cab, '⏪', tam=px(40))
        icone.definir('aviso')
        icone.itemconfigure(icone._txt, font=temas.fonte(13, 'bold'))
        icone.pack(side='left', padx=(0, px(14)))
        textos = ttk.Frame(cab)
        textos.pack(side='left', fill='x')
        self.titulo = (t('confv_titulo_0') if n == 0 else t('confv_titulo_1') if n == 1
                       else t('confv_titulo', n=n)).upper()
        rotulo(textos, self.titulo, negrito=True, tamanho=13).pack(anchor='w')
        rotulo(textos, f'{core.nome_do_mapa(chave)}  ·  ' + t('conf_save', save=app.save_atual.nome_curto()),
               'fraco', 9).pack(anchor='w')

        quadro = tk.Frame(corpo, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        quadro.pack(fill='x', pady=(px(16), px(4)))
        quadro.columnconfigure(1, weight=1)
        rotulo(quadro, t('confv_de'), 'fraco', 9, fundo=sup).grid(row=0, column=0, sticky='w', padx=(px(14), px(10)),
                                                                pady=(px(10), px(3)))
        rotulo(quadro, de, negrito=True, fundo=sup).grid(row=0, column=1, sticky='w', pady=(px(10), px(3)))
        rotulo(quadro, t('confv_para'), 'aviso', 9, negrito=True, fundo=sup).grid(
            row=1, column=0, sticky='w', padx=(px(14), px(10)), pady=(px(3), px(10)))
        rotulo(quadro, para, 'aviso', 11, negrito=True, fundo=sup).grid(row=1, column=1, sticky='w',
                                                                       pady=(px(3), px(10)), padx=(0, px(14)))
        checks = ttk.Frame(corpo)
        checks.pack(fill='x', pady=(px(12), 0))
        if secundarias:
            _linha_com_icone(checks, 'aviso', t('confv_sec', nomes=juntar_nomes(secundarias)))
        _linha_com_icone(checks, 'feito', t('confv_outros'))
        _linha_com_icone(checks, 'feito', t('conf_backup'))
        _linha_com_icone(checks, 'aviso', t('confv_xp'))
        self.texto_abrir = texto_abrir_jogo(app)
        _linha_com_icone(checks, 'atual', self.texto_abrir)
        self.extra = app.zoeira.texto('J02')
        if self.extra:
            rotulo(corpo, self.extra, 'fraco', 9, wraplength=px(500), justify='left').pack(anchor='w', pady=(px(10), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(18), 0))
        self.bt_sim = ttk.Button(bts, text=t('confv_sim'), style='Voltar.TButton', command=self.confirmar)
        self.bt_sim.pack(side='right')
        ttk.Button(bts, text=t('bt_cancelar'), command=self.cancelar).pack(side='right', padx=(0, px(10)))
        self.bind('<Escape>', lambda e: self.cancelar())
        _centralizar(self, app)
        self.bt_sim.focus_set()

    def confirmar(self):
        self.confirmado = True
        self.destroy()

    def cancelar(self):
        self.confirmado = False
        self.destroy()


class JanelaProntoVoltar(Janela):
    """Depois do "Voltar missões": "Pronto!" e o que fazer agora."""

    def __init__(self, app, chave, nome, n=1):
        super().__init__(app, t('pronto_janela'))
        c = temas.CORES[temas.atual()]
        corpo = ttk.Frame(self, padding=(px(30), px(24), px(30), px(20)))
        corpo.pack(fill='both', expand=True)
        icone = comp.Circulo(corpo, '', tam=px(56))
        icone.definir('feito')
        icone.pack(anchor='w')
        self.titulo = app.zoeira.texto_do_baralho('pronto_voltar', ('J08', 'J09'), n=n, mapa=core.nome_do_mapa(chave),
                                                  missao=nome).upper()
        rotulo(corpo, self.titulo, negrito=True, tamanho=14, wraplength=px(500), justify='left').pack(
            anchor='w', pady=(px(14), px(4)))
        rotulo(corpo, t('prontov_sub', mapa=core.nome_do_mapa(chave), nome=nome), 'fraco', 10, wraplength=px(500),
               justify='left').pack(anchor='w')
        sup = c['sup']
        agora = tk.Frame(corpo, bg=sup, highlightbackground=c['borda'], highlightthickness=1)
        agora.pack(fill='x', pady=(px(18), 0))
        dentro = tk.Frame(agora, bg=sup)
        dentro.pack(fill='x', padx=px(16), pady=px(14))
        rotulo(dentro, t('pronto_agora').upper(), negrito=True, tamanho=9, fundo=sup).pack(anchor='w', pady=(0, px(6)))
        self.texto_abrir = texto_abrir_jogo(app, agora=True)
        for i, texto in enumerate((self.texto_abrir, t('il_local'), t('prontov_entre')), start=1):
            _linha_com_icone(dentro, 'atual' if i == 1 else 'espera', texto, simbolo=str(i), fundo=sup)
        _linhas_fixas_do_pronto(corpo, app)
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(20), 0))
        ttk.Button(bts, text=t('bt_fechar'), style='Primario.TButton', command=self.destroy).pack(side='right')
        ttk.Button(bts, text=t('pronto_desfazer'), command=self.desfazer).pack(side='left')
        _link_do_canal(bts)
        _centralizar(self, app)

    def desfazer(self):
        self.destroy()
        self.app.janela_restaurar()


class JanelaApelido(Janela):
    """Antes do backup completo: um nome opcional para reconhecer o backup depois."""

    def __init__(self, app, parent=None):
        super().__init__(app, t('apelido_janela'), parent=parent)
        self.apelido = None
        self.protocol('WM_DELETE_WINDOW', self.cancelar)
        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, t('apelido_titulo').upper(), negrito=True, tamanho=13).pack(anchor='w')
        rotulo(corpo, t('apelido_texto'), 'fraco', 10, wraplength=px(420), justify='left').pack(
            anchor='w', pady=(px(6), px(12)))
        self.var = tk.StringVar()
        self.var.trace_add('write', lambda *a: len(self.var.get()) > 40 and self.var.set(self.var.get()[:40]))
        self.campo = ttk.Entry(corpo, textvariable=self.var, width=46, font=temas.fonte(10))
        self.campo.pack(fill='x')
        rotulo(corpo, t('apelido_exemplo'), 'fraquinho', 9).pack(anchor='w', pady=(px(4), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(18), 0))
        ttk.Button(bts, text=t('apelido_fazer'), style='Primario.TButton', command=self.ok).pack(side='right')
        ttk.Button(bts, text=t('bt_cancelar'), command=self.cancelar).pack(side='right', padx=(0, px(10)))
        self.bind('<Return>', lambda e: self.ok())
        self.bind('<Escape>', lambda e: self.cancelar())
        _centralizar(self, parent or app)
        self.campo.focus_set()

    def ok(self):
        self.apelido = self.var.get().strip()
        self.destroy()

    def cancelar(self):
        self.apelido = None
        self.destroy()


class ChaveTema(tk.Canvas):
    """Chave liga/desliga (claro ↔ escuro): a bolinha desliza e depois avisa quem pediu."""

    def __init__(self, pai, ligada=False, fundo=None, ao_mudar=None):
        self.w, self.h = px(52), px(28)
        super().__init__(pai, width=self.w, height=self.h, bg=fundo or temas.cor('fundo'), highlightthickness=0,
                         bd=0, cursor='hand2', takefocus=1)
        self.ligada = ligada
        self.ao_mudar = ao_mudar
        self._andando = False
        self._desenhar(1.0 if ligada else 0.0)
        self.bind('<Button-1>', lambda e: self.alternar())
        self.bind('<space>', lambda e: self.alternar())
        self.bind('<Return>', lambda e: self.alternar())

    def _desenhar(self, f):
        """f = 0 (claro, bolinha à esquerda) ... 1 (escuro, bolinha à direita)."""
        self.delete('all')
        c = temas.CORES[temas.atual()]
        w, h, r = self.w, self.h, self.h // 2
        trilho = temas._misturar(c['borda'], c['destaque'], f)
        self.create_oval(0, 0, h, h - 1, fill=trilho, outline='')
        self.create_oval(w - h, 0, w - 1, h - 1, fill=trilho, outline='')
        self.create_rectangle(r, 0, w - r, h - 1, fill=trilho, outline='')
        m = px(3)
        x = m + (w - h) * f
        self.create_oval(x, m, x + h - 2 * m, h - 1 - m, fill='#ffffff', outline='')
        self.create_text(x + (h - 2 * m) / 2, h / 2, text='🌙' if f > 0.5 else '☀', font=temas.fonte(8),
                         fill='#5c5a52')

    def alternar(self):
        if self._andando:
            return
        self.ligada = not self.ligada
        ini, fim = (0.0, 1.0) if self.ligada else (1.0, 0.0)
        passos = 1 if temas.menos_animacoes() else 8
        self._andando = True
        raiz = self._root()

        def andar(i=1):
            try:
                self._desenhar(ini + (fim - ini) * i / passos)
            except tk.TclError:
                return
            if i < passos:
                raiz.after(22, lambda: andar(i + 1))
            else:
                self._andando = False
                if self.ao_mudar:
                    raiz.after(180, lambda: self.ao_mudar(self.ligada))   # dá para ver a chave virar
        andar()


class JanelaAviso(Janela):
    """"Antes de começar": aparece toda vez que o programa abre."""

    def __init__(self, app, depois=None, primeira_vez=None, fez_backup=False):
        super().__init__(app, idiomas.sem_icone(t('aviso_titulo')))
        self.depois = depois
        self.protocol('WM_DELETE_WINDOW', self.fechar)
        c = temas.CORES[temas.atual()]
        larg_texto = px(470)

        corpo = ttk.Frame(self, padding=(px(28), px(24), px(28), px(20)))
        corpo.pack(fill='both', expand=True)
        cab = ttk.Frame(corpo)
        cab.pack(fill='x')
        icone = comp.Circulo(cab, '!', tam=px(40))
        icone.definir('aviso')
        icone.itemconfigure(icone._txt, font=temas.fonte(15, 'bold'))
        icone.pack(side='left', padx=(0, px(14)))
        rotulo(cab, idiomas.sem_icone(t('aviso_titulo')).upper(), negrito=True, tamanho=14).pack(side='left')

        self.textos = []
        self.primeira_vez = (not idiomas.ler_config().get('backup_todos_oferecido') and bool(app.saves)
                             if primeira_vez is None else primeira_vez)
        self.fez_backup = fez_backup
        zo = app.zoeira
        if self.primeira_vez:
            texto_intro = zo.texto('B01') + chr(10) * 2 + zo.texto('B02')
        else:
            texto_intro = zo.texto_do_baralho('aviso_volta', ('B06', 'B07'))
        intro = rotulo(corpo, texto_intro, tamanho=11, wraplength=larg_texto + px(54), justify='left',
                       anchor='w')
        intro.pack(fill='x', pady=(px(14), px(12)))
        self.textos.append(intro.cget('text'))
        # 1ª vez: escolher o tema (começa no claro) e saber onde fica a acessibilidade
        self.chave_tema = None
        if self.primeira_vez:
            fundo = c['sup']
            caixa = tk.Frame(corpo, bg=fundo, highlightbackground=c['borda'], highlightthickness=1)
            caixa.pack(fill='x', pady=(0, px(12)))
            topo = tk.Frame(caixa, bg=fundo)
            topo.pack(fill='x', padx=px(14), pady=(px(10), px(2)))
            rotulo(topo, t('tema_escolha_titulo').upper(), 'destaque', 9, negrito=True, fundo=fundo).pack(side='left')
            chave = tk.Frame(topo, bg=fundo)
            chave.pack(side='right')
            rotulo(chave, '☀ ' + t('tema_claro'), tamanho=10, fundo=fundo).pack(side='left')
            self.chave_tema = ChaveTema(chave, ligada=temas.atual() == 'escuro', fundo=fundo,
                                        ao_mudar=self._trocar_tema)
            self.chave_tema.pack(side='left', padx=px(10))
            rotulo(chave, '🌙 ' + t('tema_escuro'), tamanho=10, fundo=fundo).pack(side='left')
            rotulo(caixa, t('tema_escolha_texto'), tamanho=10, fundo=fundo, wraplength=larg_texto + px(30),
                   justify='left').pack(anchor='w', padx=px(14), pady=(0, px(10)))
        bt_backup = idiomas.sem_icone(t('bt_backup_save'))
        for estado, chave in (('feito', 'aviso_ponto_1'), ('feito', 'aviso_ponto_2'), ('aviso', 'aviso_ponto_3')):
            linha = ttk.Frame(corpo)
            linha.pack(fill='x', pady=px(5))
            circ = comp.Circulo(linha, '!', tam=px(22))
            circ.definir(estado)
            circ.itemconfigure(circ._txt, font=temas.fonte(9, 'bold'))
            circ.pack(side='left', anchor='n', padx=(0, px(12)))
            texto = t(chave, bt_backup=bt_backup) if chave == 'aviso_ponto_3' else t(chave)
            rotulo(linha, texto, wraplength=larg_texto, justify='left', anchor='w').pack(side='left', fill='x')
            self.textos.append(texto)

        # faixa quente: "é gratuito... Apoiar"
        quente = tk.Frame(corpo, bg=c['quente_suave'], highlightbackground=c['quente_borda'], highlightthickness=1)
        quente.pack(fill='x', pady=(px(16), 0))
        rotulo(quente, '☕', 'quente', 13, fundo=c['quente_suave']).pack(side='left', padx=(px(14), px(8)),
                                                                        pady=px(10))
        texto_apoio = zo.texto('B03')
        rotulo(quente, texto_apoio, fundo=c['quente_suave'], wraplength=px(330), justify='left',
               anchor='w').pack(side='left', fill='x', expand=True, pady=px(10))
        self.bt_apoiar = ttk.Button(quente, text=t('bt_apoiar_curto'), style='Quente.TButton',
                                    command=lambda: JanelaApoio(self.app, parent=self))
        self.bt_apoiar.pack(side='right', padx=px(12))
        self.textos.append(texto_apoio)

        # Primeira vez: ofereço um backup completo de TODOS os saves encontrados (depois, só por save)
        self.caixa_todos = None
        if self.primeira_vez:
            fundo = c['destaque_suave']
            self.caixa_todos = tk.Frame(corpo, bg=fundo, highlightbackground=c['destaque'], highlightthickness=1)
            self.caixa_todos.pack(fill='x', pady=(px(14), 0))
            rotulo(self.caixa_todos, t('todos_titulo').upper(), 'destaque', 9, negrito=True, fundo=fundo).pack(
                anchor='w', padx=px(14), pady=(px(10), px(2)))
            self.todos_texto = rotulo(self.caixa_todos, t('todos_texto', n=len(app.saves)), fundo=fundo,
                                      wraplength=larg_texto + px(30), justify='left')
            self.todos_texto.pack(anchor='w', padx=px(14))
            linha_bt = tk.Frame(self.caixa_todos, bg=fundo)
            linha_bt.pack(fill='x', padx=px(14), pady=(px(8), px(10)))
            self.bt_todos = ttk.Button(linha_bt, text=t('bt_backup_todos', n=len(app.saves)),
                                       style='Primario.TButton', command=self.fazer_backup_todos)
            self.bt_todos.pack(side='left')
            self.todos_resultado = rotulo(linha_bt, '', 'destaque', 9, negrito=True, fundo=fundo)
            self.todos_resultado.pack(side='left', padx=(px(12), 0))

        if LINK_GITHUB:
            self.link_github = comp.Link(corpo, t('aviso_github'), lambda: abrir_link(LINK_GITHUB), tamanho=9)
            self.link_github.pack(anchor='w', pady=(px(14), 0))

        if not self.primeira_vez:
            rotulo(corpo, zo.texto('B08'), tamanho=10, wraplength=larg_texto + px(54), justify='left').pack(
                anchor='w', pady=(px(14), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(18), 0))
        ttk.Button(bts, text=t('aviso_entendi'), style='Primario.TButton', command=self.fechar).pack(side='right')
        if not self.primeira_vez:
            ttk.Button(bts, text=t('bt_backup_agora'), command=self.fazer_backup).pack(side='right',
                                                                                     padx=(0, px(10)))
        if self.fez_backup and self.caixa_todos is not None:     # reaberta depois de trocar o tema
            self.bt_todos.state(['disabled'])
            self.todos_texto.config(text=zo.texto('B04'))
            self.todos_resultado.config(text='✔')
        _centralizar(self, app)

    def _trocar_tema(self, escuro):
        """A chave mudou: troca o tema da janela principal e reabre esta janela já no tema novo."""
        app, depois, primeira, fez = self.app, self.depois, self.primeira_vez, self.fez_backup
        self.depois = None
        self.destroy()
        temas.definir('escuro' if escuro else 'claro')
        app.reconstruir()
        JanelaAviso(app, depois=depois, primeira_vez=primeira, fez_backup=fez)

    def fazer_backup_todos(self):
        self.bt_todos.state(['disabled'])
        self.todos_resultado.config(text=t('todos_fazendo'), fg=temas.cor('fraco'))
        self.update_idletasks()
        feitos, tamanho, falhas = self.app.fazer_backup_de_todos(parent=self)
        if feitos is None:          # cancelado (ex.: o jogo está aberto)
            self.bt_todos.state(['!disabled'])
            self.todos_resultado.config(text='')
            return
        idiomas.salvar_config(backup_todos_oferecido=True)
        if falhas:
            self.todos_resultado.config(text=t('todos_falhas', n=feitos, f=falhas), fg=temas.cor('aviso'))
            self.bt_todos.state(['!disabled'])
        else:
            self.todos_resultado.config(text='✔ ' + t('todos_ok', n=feitos, tamanho=idiomas.tamanho(tamanho)),
                                        fg=temas.cor('destaque'))
            self.fez_backup = True
            self.todos_texto.config(text=self.app.zoeira.texto('B04'))

    def fazer_backup(self):
        self.app.pedir_backup_save(parent=self)

    def fechar(self):
        if getattr(self, 'primeira_vez', False):
            idiomas.salvar_config(backup_todos_oferecido=True)   # a oferta aparece só na primeira vez
            if not self.fez_backup:
                self.app.falar(self.app.zoeira.fala('B05'), livre=True)
        self.destroy()
        if self.depois:
            try:
                self.app._agendados.append(self.app.after(150, self.depois))
            except tk.TclError:
                pass  # a janela principal já foi fechada


class JanelaIntro(Janela):
    """Tutorial em 7 telas, que acompanham a janela de cima para baixo. Abre sozinho só na
    primeira vez; sempre abre pelo "Como usar" do topo. O texto é o próprio programa falando."""

    TOTAL = 7
    PREFIXO = 'intro'             # chaves dos textos: intro_passo_N, intro_titulo_N, intro_texto_N
    TITULO_JANELA = 'intro_titulo'
    CONFIG_VISTO = 'visto_intro_1_0'   # já foi visto (a versão refeita na 1.0)

    @classmethod
    def mostrar_sozinho(cls):
        """Abre sozinho? Só se ainda não foi visto."""
        return not idiomas.ler_config().get(cls.CONFIG_VISTO)

    def __init__(self, app):
        super().__init__(app, t(self.TITULO_JANELA))
        self.pagina = 1
        self.protocol('WM_DELETE_WINDOW', self.fechar)
        self.larg_il, self.alt_il = px(520), px(190)

        corpo = ttk.Frame(self, padding=(px(28), px(22), px(28), px(18)))
        corpo.pack(fill='both', expand=True)
        cima = ttk.Frame(corpo)
        cima.pack(fill='x')
        self.bt_pular = comp.Link(cima, t('intro_pular'), self.fechar, tamanho=9)
        self.bt_pular.pack(side='right')
        self.passo = rotulo(cima, '', 'destaque', 9, negrito=True)
        self.passo.pack(side='left')

        self.desenho = tk.Canvas(corpo, width=self.larg_il, height=self.alt_il, bg=temas.cor('sup'),
                                 highlightthickness=1, highlightbackground=temas.cor('borda'), bd=0)
        self.desenho.pack(pady=(px(10), px(16)))
        self.titulo = rotulo(corpo, '', negrito=True, tamanho=14, anchor='w')
        self.titulo.pack(fill='x')
        self.texto = rotulo(corpo, '', 'fraco', 10, wraplength=self.larg_il, justify='left', anchor='nw',
                            height=6)
        self.texto.pack(fill='x', pady=(px(8), px(10)))

        rodape = ttk.Frame(corpo)
        rodape.pack(fill='x', side='bottom')
        self.pontos = tk.Canvas(rodape, width=px(16) * self.TOTAL, height=px(10), bg=temas.cor('fundo'),
                                highlightthickness=0, bd=0)
        self.pontos.pack(side='left')
        self.contador = rotulo(rodape, '', 'fraquinho', 9)
        self.contador.pack(side='left', padx=(px(8), 0))
        self.bt_proximo = ttk.Button(rodape, style='Primario.TButton', command=self.proximo)
        self.bt_proximo.pack(side='right')
        self.bt_voltar = ttk.Button(rodape, text=t('intro_voltar'), command=self.voltar)
        self.bt_voltar.pack(side='right', padx=px(8))
        self.mostrar()
        _centralizar(self, app)
        # Desenha as outras páginas escondido, uma de cada vez, enquanto a pessoa lê a primeira: a
        # 1ª vez de cada desenho levava até 0,1 s e a troca de página parecia travar.
        self._rascunho = tk.Canvas(self, width=self.larg_il, height=self.alt_il)
        self._root().after(250, lambda: self._preparar_pagina(2))

    def _preparar_pagina(self, n):
        try:
            if not self.winfo_exists() or n > self.TOTAL:
                return
            Ilustracoes(self._rascunho, self.larg_il, self.alt_il).pagina(self.PREFIXO, n)
            self._rascunho.delete('all')
        except (tk.TclError, AttributeError, KeyError):
            return
        self._root().after(60, lambda: self._preparar_pagina(n + 1))

    def campos(self):
        return {'limite_missoes': core.LIMITE_MISSOES, 'limite_save': core.LIMITE_SAVE,
                'trocar': t('link_trocar'), 'escolher_pasta': t('link_escolher_pasta'),
                'resetado': t('mapa_resetado_curto'), 'resetar': t('passo4_titulo'),
                'restaurar': idiomas.sem_icone(t('bt_restaurar_missoes')),
                'restaurar_save': idiomas.sem_icone(t('bt_restaurar_save_curto')),
                'backup_save': idiomas.sem_icone(t('bt_backup_save')), 'ajuda': t('link_como_usar'),
                'detalhes': t('bt_ver_detalhes'), 'verificar': t('link_verificar_de_novo'),
                'como_desfazer': t('link_como_desfazer'), 'novo_backup': idiomas.sem_icone(t('bt_novo_backup')),
                'dias': core.DIAS_PROTECAO_SAVE, 'desfazer': t('desfazer'),
                'e_este': t('bt_e_este_save'), 'dias_velho': core.DIAS_BACKUP_VELHO,
                'qual_escolher': t('link_qual_escolher')}

    def mostrar(self):
        n = self.pagina
        p = self.PREFIXO
        self.passo.config(text=t(f'{p}_passo_{n}'))
        self.titulo.config(text=t(f'{p}_titulo_{n}').upper())
        texto = idiomas.TEXTOS[idiomas.atual()][f'{p}_texto_{n}']
        self.texto.config(text=texto.format(**self.campos()))
        self.contador.config(text=t('intro_pagina', n=n, total=self.TOTAL))
        self.bt_voltar.state(['disabled'] if n == 1 else ['!disabled'])
        ultima = n == self.TOTAL
        self.bt_proximo.config(text=t(f'{p}_ultimo_botao') if ultima else t('intro_proximo'))
        if ultima:
            self.bt_pular.pack_forget()
        elif not self.bt_pular.winfo_manager():
            self.bt_pular.pack(side='right')
        # bolinhas de progresso
        self.pontos.delete('all')
        c = temas.CORES[temas.atual()]
        for i in range(self.TOTAL):
            x, y, r = px(5) + i * px(16), px(5), px(3.5) if i + 1 == n else px(3)
            cor = c['destaque'] if i + 1 == n else (c['fraco'] if i + 1 < n else c['fraquinho'])
            self.pontos.create_oval(x - r, y - r, x + r, y + r, fill=cor, outline=cor)
        Ilustracoes(self.desenho, self.larg_il, self.alt_il).pagina(p, n)
        deslizar(self.desenho, getattr(self, '_ultima_pagina', n), n)
        self._ultima_pagina = n

    def proximo(self):
        if self.pagina == self.TOTAL:
            self.fechar()
            return
        self.pagina += 1
        self.mostrar()

    def voltar(self):
        if self.pagina > 1:
            self.pagina -= 1
            self.mostrar()

    def fechar(self):
        idiomas.salvar_config(**{self.CONFIG_VISTO: True})
        self.destroy()


class JanelaModos(JanelaIntro):
    """Tutorial "Resetar tudo × Voltar missões da história". Abre sozinho quando o passo 4 (escolher
    o mapa) é liberado, até marcar "Não mostrar mais"; sempre abre pelo "Qual escolher?"."""

    TOTAL = 4
    PREFIXO = 'modos'
    TITULO_JANELA = 'modos_janela'
    CONFIG_VISTO = 'visto_modos_1_0'


class JanelaComoDesfazer(JanelaIntro):
    """Tutorial ilustrado: como restaurar as missões, o backup original 🔒 e o save completo.
    Abre sozinho depois de cada mudança (reset ou voltar missões), até marcar "Não mostrar mais";
    sempre abre pelo "Como funciona?" do quadro "Precisa desfazer?"."""

    TOTAL = 6
    PREFIXO = 'desfazer'
    TITULO_JANELA = 'desfazer_janela'
    CONFIG_VISTO = 'visto_desfazer_1_0'


class Ilustracoes:
    """Desenhos simples (no estilo da própria janela) do tutorial e do guia do Defender."""

    def __init__(self, canvas, largura, altura):
        self.cv, self.w, self.h = canvas, largura, altura
        self.c = temas.CORES[temas.atual()]
        self.cv.delete('all')
        self.cv.imagens = []      # guarda as imagens enquanto o desenho existir

    # --- peças
    def img(self, x, y, imagem, anchor='nw'):
        self.cv.imagens.append(imagem)
        self.cv.create_image(x, y, image=imagem, anchor=anchor)

    def texto(self, x, y, texto, cor='texto', tamanho=10, negrito=False, anchor='w', largura=None):
        opcoes = {'width': largura} if largura else {}
        return self.cv.create_text(x, y, text=texto, fill=self.c[cor], anchor=anchor,
                                   font=temas.fonte(tamanho, 'bold') if negrito else temas.fonte(tamanho), **opcoes)

    def caixa(self, x0, y0, x1, y1, fundo='sup', borda='borda', largura=1):
        return self.cv.create_rectangle(x0, y0, x1, y1, fill=self.c[fundo] if fundo else '',
                                        outline=self.c[borda] if borda else '', width=largura)

    def circulo(self, x, y, estado, numero, fundo='sup', tam=None):
        tam = tam or px(26)
        self.img(x, y, comp.img_circulo(self.cv, estado, self.c[fundo], tam))
        if estado != 'feito':
            cor = self.c['destaque_texto'] if estado == 'atual' else ('#ffffff' if estado in ('aviso', 'quente')
                                                                      else self.c['fraco'])
            self.cv.create_text(x + tam / 2, y + tam / 2, text=str(numero), fill=cor, font=temas.fonte(9, 'bold'))

    def botao(self, x, y, texto, principal=True, tamanho=10):
        f = temas.fonte(tamanho, 'bold') if principal else temas.fonte(tamanho)
        item = self.cv.create_text(0, 0, text=texto, font=f, anchor='nw')
        x0, y0, x1, y1 = self.cv.bbox(item)
        self.cv.delete(item)
        lw, lh = x1 - x0 + px(28), y1 - y0 + px(14)
        fundo = self.c['destaque'] if principal else self.c['sup']
        self.img(x, y, comp.img_ret(self.cv, lw, lh, px(6), fundo, self.c['sup'],
                                    None if principal else self.c['borda'], 1.0))
        self.cv.create_text(x + lw / 2, y + lh / 2, text=texto, font=f,
                            fill=self.c['destaque_texto'] if principal else self.c['texto'])
        return x + lw, y + lh

    def anel(self, x0, y0, x1, y1):
        """Destaque verde em volta do que deve ser clicado."""
        self.cv.create_rectangle(x0, y0, x1, y1, outline=self.c['destaque'], width=max(2, px(2)))

    def faixa_passos(self, atual, valores):
        """Miniatura da faixa de cima (Verificação · Seu save · Backup completo).
        valores = [(estado do círculo, valor)]; o passo `atual` fica com fundo destacado."""
        c = self.c
        x0, y0, x1, alt = px(14), px(8), self.w - px(14), px(46)
        self.img(x0, y0, comp.img_ret(self.cv, x1 - x0, alt, px(6), c['sup'], c['sup'], c['borda'], 1.0))
        larg = (x1 - x0) / 3
        for i, (chave, (estado, valor)) in enumerate(zip(('p1_titulo', 'p2_titulo', 'p3_titulo'), valores)):
            ex = x0 + i * larg
            fundo = 'sup'
            if i == atual:
                fundo = 'destaque_suave'
                self.img(ex + px(4), y0 + px(4), comp.img_ret(self.cv, larg - px(8), alt - px(8), px(5),
                                                              c['destaque_suave'], c['sup'], None, 1.0))
            elif i:
                self.cv.create_line(ex, y0 + px(10), ex, y0 + alt - px(10), fill=c['borda'])
            self.circulo(ex + px(12), y0 + px(12), estado, i + 1, fundo=fundo, tam=px(22))
            self.texto(ex + px(42), y0 + px(16), t(chave), 'fraco', 7)
            espera = estado == 'espera'
            self.texto(ex + px(42), y0 + px(31), valor, 'fraquinho' if espera else 'texto', 8, not espera)
        return y0 + alt

    def valores_passos(self, ate):
        """Como a faixa fica quando os passos antes de `ate` já foram feitos."""
        ok = ('feito', t('chip_verif_ok'))
        save = ('feito', 'Steam  ·  ' + t('chip_save_nivel', n=60))
        travado = ('espera', t('chip_travado'))
        if ate == 1:
            return [ok, ('atual', 'Steam  ·  ' + t('chip_save_nivel', n=60)), travado]
        return [ok, save, ('atual', t('chip_backup_nenhum'))]

    def painel(self, y0, y1):
        """Área branca com borda, como o conteúdo que abre embaixo da faixa."""
        c = self.c
        self.img(px(14), y0, comp.img_ret(self.cv, self.w - px(28), y1 - y0, px(6), c['sup'], c['sup'],
                                          c['borda'], 1.0))

    def segmento(self, x, y, larg, escolhido):
        """Controle "Resetar tudo | Voltar missões" (escolhido = 0 ou 1)."""
        c = self.c
        alt = px(34)
        self.img(x, y, comp.img_ret(self.cv, larg, alt, px(6), c['fundo'], c['sup'], c['borda'], 1.0))
        meio = larg / 2
        for i, (icone, chave) in enumerate((('↻', 'seg_resetar'), ('⏪', 'seg_voltar'))):
            bx = x + i * meio
            if i == escolhido:
                self.img(bx + px(3), y + px(3), comp.img_ret(self.cv, meio - px(6), alt - px(6), px(5), c['sup'],
                                                             c['fundo'], c['borda'], 1.0))
            cor = ('voltar' if i else 'destaque') if i == escolhido else 'fraco'
            self.texto(bx + meio / 2, y + alt / 2, icone + '  ' + t(chave), cor, 9, i == escolhido, anchor='center')
        return y + alt

    # --- telas do tutorial
    def pagina(self, prefixo, n):
        getattr(self, f'_{prefixo}_{n}')()

    def intro(self, n):
        self.pagina('intro', n)

    def _intro_1(self):
        w, h = self.w, self.h
        cartoes = (('Yukon Valley', False), ('Te Awaroa', True), ('Intisuyu', False))
        cw, ch, gap = px(140), px(96), px(22)
        x = (w - (3 * cw + 2 * gap)) / 2
        y = (h - ch) / 2 - px(6)
        for nome, recomeca in cartoes:
            if recomeca:
                self.img(x, y, comp.img_ret(self.cv, cw, ch, px(8), self.c['destaque_suave'], self.c['sup'],
                                            self.c['destaque'], 1.5))
            else:
                self.img(x, y, comp.img_ret(self.cv, cw, ch, px(8), self.c['fundo'], self.c['sup'],
                                            self.c['borda'], 1.0))
            self.texto(x + cw / 2, y + px(30), nome, negrito=True, anchor='center')
            if recomeca:
                self.texto(x + cw / 2, y + px(62), t('il_recomeca'), 'destaque', 10, True, anchor='center')
            else:
                self.texto(x + cw / 2, y + px(62), t('il_mantem'), 'fraco', 10, anchor='center')
            x += cw + gap


    def _intro_3(self):
        c = self.c
        fim = self.faixa_passos(1, self.valores_passos(1))
        y0 = fim + px(10)
        self.painel(y0, self.h - px(8))
        x = px(28)
        # etiqueta grande da plataforma + conta + selo
        f = temas.fonte(10, 'bold')
        item = self.cv.create_text(0, 0, text='STEAM', font=f, anchor='nw')
        b = self.cv.bbox(item)
        self.cv.delete(item)
        tw = b[2] - b[0] + px(20)
        self.img(x, y0 + px(8), comp.img_ret(self.cv, tw, px(26), px(5), c['destaque'], c['sup'], None, 1.0))
        self.cv.create_text(x + tw / 2, y0 + px(21), text='STEAM', font=f, fill=c['destaque_texto'])
        conta = self.texto(x + tw + px(10), y0 + px(14), t('cartao_conta', id='7656…0000'), negrito=True,
                           tamanho=9)
        fim_conta = self.cv.bbox(conta)[2]
        selo = self.texto(fim_conta + px(14), y0 + px(14), t('selo_mais_recente'), 'destaque', 7, True)
        sb = self.cv.bbox(selo)
        self.cv.tag_lower(self.cv.create_rectangle(sb[0] - px(5), sb[1] - px(2), sb[2] + px(5), sb[3] + px(2),
                                                   fill=c['destaque_suave'], outline=''), selo)
        agora = t('jogado_em', quando=idiomas.data_hora(datetime.datetime.now()))
        self.texto(x + tw + px(10), y0 + px(28), agora, 'fraco', 8)
        # números do personagem
        bx, sy = x, y0 + px(40)
        for nome, valor in ((t('st_nivel'), '60'), (t('st_xp'), '293.384'), (t('st_dinheiro'), '$ 2.343.449'),
                            (t('st_missoes'), '412')):
            larg = px(22) + max(len(nome), len(valor)) * px(7)
            self.img(bx, sy, comp.img_ret(self.cv, larg, px(32), px(5), c['fundo'], c['sup'], c['borda'], 1.0))
            self.texto(bx + px(8), sy + px(9), nome, 'fraco', 7)
            self.texto(bx + px(8), sy + px(23), valor, negrito=True, tamanho=9)
            bx += larg + px(6)
        fx, fy = self.botao(x, sy + px(42), t('bt_e_este_save'), tamanho=9)
        self.anel(x - px(4), sy + px(38), fx + px(4), fy + px(4))
        self.texto(fx + px(16), (sy + px(42) + fy) / 2, t('link_trocar_save'), 'destaque', 9, True)

    def _intro_4(self):
        fim = self.faixa_passos(2, self.valores_passos(2))
        y0 = fim + px(10)
        self.painel(y0, self.h - px(8))
        x, larg = px(28), self.w - px(56)
        texto = self.texto(x, y0 + px(12), t('p3_obrigatorio'), 'fraco', 8, anchor='nw', largura=larg)
        by = self.cv.bbox(texto)[3] + px(10)
        fx, fy = self.botao(x, by, t('bt_backup_save'), tamanho=9)
        self.anel(x - px(5), by - px(5), fx + px(5), fy + px(5))

    def _intro_5(self):
        c = self.c
        x0, y0, x1 = px(14), px(8), self.w - px(14)
        self.img(x0, y0, comp.img_ret(self.cv, x1 - x0, self.h - px(16), px(6), c['sup'], c['sup'], c['borda'], 1.0))
        self.texto(x0 + px(14), y0 + px(16), t('mapas_titulo').upper(), 'fraco', 8, True)
        # busca + filtro
        by, bh = y0 + px(32), px(24)
        busca_larg = (x1 - x0) * 0.58
        self.img(x0 + px(14), by, comp.img_ret(self.cv, busca_larg, bh, px(5), c['fundo'], c['sup'], None, 1.0))
        self.texto(x0 + px(24), by + bh / 2, '🔍  ' + t('buscar_mapa'), 'fraco', 8)
        fx0 = x0 + px(24) + busca_larg
        self.img(fx0, by, comp.img_ret(self.cv, x1 - px(14) - fx0, bh, px(5), c['sup'], c['sup'], c['borda'], 1.0))
        self.texto(fx0 + px(10), by + bh / 2, t('filtro_progresso'), tamanho=8)
        self.texto(x1 - px(24), by + bh / 2, '▾', 'fraco', 8, anchor='e')
        self.anel(x0 + px(10), by - px(4), x1 - px(10), by + bh + px(4))
        # linhas de mapas (a escolhida em destaque; uma com ⚠ de atualização do jogo)
        linhas = (('Yukon Valley', 10, 10, False, False), ('Te Awaroa National Park', 5, 16, True, False),
                  ('New England Mountains', 6, 7, False, True), ('Intisuyu', 2, 8, False, False))
        ly = by + bh + px(10)
        for nome, feitas, total, escolhida, alerta in linhas:
            fundo = c['sup']
            if escolhida:
                fundo = c['destaque_suave']
                self.caixa(x0 + px(8), ly, x1 - px(8), ly + px(24), 'destaque_suave', None)
                self.caixa(x0 + px(8), ly, x0 + px(11), ly + px(24), 'destaque', None)
            self.texto(x0 + px(20), ly + px(12), nome, tamanho=9, negrito=escolhida)
            hx = x1 - px(16)
            self.texto(hx, ly + px(12), t('hist_n', c=feitas, t=total), 'fraco', 8, anchor='e')
            barra_x = hx - px(84) - px(64)
            self.img(barra_x, ly + px(10), comp.img_barra(self.cv, feitas / total, c['destaque'], fundo))
            if alerta:
                self.texto(barra_x - px(10), ly + px(12), '⚠', 'aviso', 9, True, anchor='e')
            ly += px(26)

    def _intro_6(self):
        c = self.c
        x, larg = px(30), self.w - px(60)
        self.texto(x, px(20), t('p5_titulo_um').upper(), 'fraco', 8, True)
        self.texto(x, px(42), 'Revontuli Coast', negrito=True, tamanho=13)
        self.texto(x, px(64), t('hist_n', c=5, t=8), 'fraco', 8)
        fim = self.segmento(x, px(80), larg, 1)
        self.anel(x - px(5), px(75), x + larg + px(5), fim + px(5))
        self.texto(x + larg, fim + px(18), t('link_qual_escolher'), 'destaque', 8, anchor='e')
        self.texto(x, fim + px(42), t('il_dois_caminhos'), 'destaque', 9, True, largura=larg)
    # --- tutorial "Resetar tudo × Voltar missões"
    def mini_historia(self, x, y, estados, titulo=None, cor_volta='aviso', alvo=None, atual=None, larg=None):
        """Linha do tempo pequena: estados = 'f' feita, 'v' volta, 'a' em andamento, 'z' zerada."""
        c = self.c
        larg = larg or px(200)
        if titulo:
            self.texto(x, y - px(12), titulo, negrito=True, tamanho=8)
        for i, e in enumerate(estados):
            ly = y + i * px(22)
            if e == 'v':
                self.caixa(x, ly, x + larg, ly + px(20), 'aviso_suave', 'aviso' if i == alvo else None)
            simbolo, cor = {'f': ('✓', 'destaque'), 'v': ('↺', cor_volta), 'a': ('▶', 'destaque'),
                            'z': ('○', 'fraquinho')}[e]
            self.texto(x + px(8), ly + px(10), str(i + 1), 'fraco', 7)
            self.texto(x + px(24), ly + px(10), simbolo, cor, 9, True)
            nome = t('missao_historia_n', n=i + 1)
            item = self.texto(x + px(42), ly + px(10), nome, 'fraquinho' if e == 'z' else 'texto', 8)
            tag = t('tag_recomeca') if i == alvo else (t('tag_voce_esta') if i == atual else '')
            if tag:
                etiqueta = self.texto(x + larg - px(6), ly + px(10), tag, 'aviso' if e == 'v' else 'destaque', 7, True,
                                      anchor='e')
                # em alguns idiomas o nome e a etiqueta não cabem juntos: encurta o nome com "…"
                limite = self.cv.bbox(etiqueta)[0] - px(6)
                while len(nome) > 4 and self.cv.bbox(item)[2] > limite:
                    nome = nome[:-1]
                    self.cv.itemconfigure(item, text=nome.rstrip() + '…')

    def _modos_1(self):
        larg = (self.w - px(84)) / 2
        x1, x2, y = px(30), px(30) + larg + px(24), px(30)
        self.texto(x1, y, '🔄 ' + t('modo_resetar'), negrito=True, tamanho=10)
        self.mini_historia(x1, y + px(24), 'zzzzzz', larg=larg)
        self.texto(x2, y, '⏪ ' + t('modo_voltar'), negrito=True, tamanho=10)
        self.mini_historia(x2, y + px(24), 'ffvvvz', alvo=2, atual=4, larg=larg)


    def _modos_2(self):
        """A linha do tempo do "Voltar missões": estava na 5, voltou 2, recomeça na 3."""
        c = self.c
        laranja = c.get('voltar', c['aviso'])
        x0, x1 = px(30), self.w - px(30)
        self.texto(x0, px(22), t('arraste_para_tras').upper(), 'fraco', 8, True)
        # − 2 +
        bx = x1 - px(110)
        for txt in ('−', '2', '+'):
            if txt == '2':
                self.texto(bx + px(17), px(22), txt, 'voltar', 14, True, anchor='center')
                bx += px(34)
            else:
                self.img(bx, px(8), comp.img_ret(self.cv, px(36), px(28), px(5), c['fundo'], c['sup'], None, 1.0))
                self.texto(bx + px(18), px(22), txt, tamanho=10, anchor='center')
                bx += px(40)
        # linha do tempo: 6 missões, você está na 5, recomeça na 3
        y = px(78)
        tipos = ('feito', 'feito', 'alvo', 'volta', 'atual', 'futuro')
        n = len(tipos)
        xs = [x0 + px(16) + i * (x1 - x0 - px(32)) / (n - 1) for i in range(n)]
        esp = max(2, px(3))
        for i in range(n - 1):
            cor = laranja if 1 <= i <= 3 else (c['destaque'] if i == 0 else c['trilho'])
            self.cv.create_line(xs[i], y, xs[i + 1], y, fill=cor, width=esp)
        for i in range(5):
            self.cv.create_line(xs[i], y - px(15), xs[i], y - px(11), fill=laranja if i == 2 else c['fraquinho'],
                                width=max(1, px(2)))
        self.texto(xs[2], y - px(26), '−2', 'voltar', 7, True, anchor='center')
        for i, tipo in enumerate(tipos):
            self.img(xs[i], y, img_ponto(self.cv, tipo, c['sup']), anchor='center')
            if tipo == 'alvo':
                self.cv.create_text(xs[i], y, text='⏪', fill='#ffffff', font=temas.fonte(8))
            self.texto(xs[i], y + px(20), str(i + 1), 'fraco', 7, anchor='center')
        self.texto(xs[2], y + px(36), t('tag_recomeca'), 'voltar', 8, anchor='center')
        self.texto(xs[4], y + px(36), t('tag_voce_esta'), 'fraco', 8, anchor='center')
        # "Você vai recomeçar em"
        fy = y + px(52)
        self.img(x0 - px(8), fy, comp.img_ret(self.cv, x1 - x0 + px(16), px(26), px(5), c['aviso_suave'], c['sup'],
                                              None, 1.0))
        rot = self.texto(x0, fy + px(13), t('recomecar_em').upper(), 'voltar', 7, True)
        self.texto(self.cv.bbox(rot)[2] + px(12), fy + px(13), t('missao_historia_n', n=3), negrito=True, tamanho=9)
        self.texto(x0 - px(8), fy + px(42), t('il_exemplo_voltar'), 'fraco', 8, largura=x1 - x0 + px(16))
    def _modos_3(self):
        c = self.c
        x, y = px(40), px(40)
        self.img(x, y, comp.img_ret(self.cv, px(170), px(30), px(5), c['aviso_suave'], c['sup'], c['aviso'], 1.0))
        self.texto(x + px(10), y + px(15), '↺  ' + t('missao_historia_n', n=3), 'texto', 9, True)
        for i, (volta, texto) in enumerate(((True, t('il_sec_ligada')), (False, t('il_sec_solta')))):
            yy = y + px(10) + i * px(62)
            xx = x + px(240)
            if volta:
                self.cv.create_line(x + px(170), y + px(15), xx, yy + px(15), fill=c['aviso'], width=max(1, px(1.5)),
                                    arrow='last')
            fundo, borda = (c['aviso_suave'], c['aviso']) if volta else (c['sup'], c['borda'])
            self.img(xx, yy, comp.img_ret(self.cv, px(210), px(30), px(5), fundo, c['sup'], borda, 1.0))
            self.texto(xx + px(10), yy + px(15), ('↺  ' if volta else '✓  ') + texto, 'texto', 8, volta)

    def _modos_4(self):
        x, y = px(48), px(30)
        for i, (estado, chave) in enumerate((('feito', 'il_seguro_backup'), ('feito', 'il_seguro_desfazer'),
                                            ('aviso', 'il_seguro_xp'))):
            yy = y + i * px(44)
            self.circulo(x, yy, estado, '!')
            self.texto(x + px(42), yy + px(13), t(chave), tamanho=10, largura=self.w - x - px(80))

    def quadro_desfazer(self, x, y, larg, destacar=None):
        """Miniatura do quadro "Precisa desfazer?" com os dois botões."""
        c = self.c
        alt = px(78)
        self.img(x, y, comp.img_ret(self.cv, larg, alt, px(6), c['sup'], c['sup'], c['borda'], 1.0))
        self.texto(x + px(12), y + px(16), '↩  ' + t('desfazer').upper(), negrito=True, tamanho=8)
        self.texto(x + larg - px(12), y + px(16), t('link_como_desfazer'), 'destaque', 8, anchor='e')
        meio = (larg - px(36)) / 2
        for i, chave in enumerate(('bt_restaurar_missoes', 'bt_restaurar_save_curto')):
            bx = x + px(12) + i * (meio + px(12))
            fim_x, fim_y = self.botao(bx, y + px(32), t(chave), principal=False, tamanho=8)
            if destacar == i:
                self.anel(bx - px(4), y + px(28), fim_x + px(4), fim_y + px(4))


    def _intro_2(self):
        c = self.c
        fim = self.faixa_passos(0, [('aviso', t('chip_verif_avisos', n=1)), ('espera', t('chip_travado')),
                                    ('espera', t('chip_travado'))])
        y0 = fim + px(10)
        self.painel(y0, self.h - px(8))
        for i, (estado, chave) in enumerate((('feito', 'il_verif_1'), ('feito', 'il_verif_2'),
                                            ('aviso', 'il_verif_3'))):
            ly = y0 + px(14) + i * px(26)
            self.img(px(30), ly, comp.img_circulo(self.cv, estado, c['sup'], px(16)))
            if estado == 'aviso':
                self.cv.create_text(px(38), ly + px(8), text='!', fill='#ffffff', font=temas.fonte(7, 'bold'))
            self.texto(px(54), ly + px(8), t(chave), 'texto' if estado == 'feito' else 'aviso', 9)
        # botão "Ver detalhes" à direita, com o anel
        item = self.cv.create_text(0, 0, text='🔎 ' + t('bt_ver_detalhes'), font=temas.fonte(9), anchor='nw')
        b = self.cv.bbox(item)
        self.cv.delete(item)
        bx = self.w - px(34) - (b[2] - b[0] + px(28))
        by = (y0 + self.h - px(8)) / 2 - px(14)
        fx, fy = self.botao(bx, by, '🔎 ' + t('bt_ver_detalhes'), principal=False, tamanho=9)
        self.anel(bx - px(5), by - px(5), fx + px(5), fy + px(5))
    # --- tutorial "Como desfazer"
    def lista_backups(self, x, y, larg, linhas, selecionada=None, titulo=None):
        """Miniatura da lista de backups. linhas = [(data, texto, destaque?)]."""
        c = self.c
        if titulo:
            self.texto(x, y - px(12), titulo.upper(), negrito=True, tamanho=8)
        alt = px(26) * len(linhas) + px(8)
        self.img(x, y, comp.img_ret(self.cv, larg, alt, px(6), c['sup'], c['sup'], c['borda'], 1.0))
        for i, (data, texto, original) in enumerate(linhas):
            ly = y + px(4) + i * px(26)
            if original:
                self.caixa(x + px(2), ly, x + larg - px(2), ly + px(24), 'destaque_suave', None)
            elif i == selecionada:
                self.caixa(x + px(2), ly, x + larg - px(2), ly + px(24), 'selecao', None)
            self.texto(x + px(12), ly + px(12), data, 'fraco', 8)
            self.texto(x + px(92), ly + px(12), texto, 'destaque' if original else 'texto', 8, negrito=original)
            if i == selecionada:
                self.anel(x, ly - px(1), x + larg, ly + px(25))
        return y + alt

    def _desfazer_1(self):
        larg = self.w - px(80)
        self.quadro_desfazer(px(40), px(26), larg)
        meio = (larg - px(36)) / 2
        for i, chave in enumerate(('desc_restaurar_missoes', 'desc_restaurar_save')):
            self.texto(px(52) + i * (meio + px(12)), px(122), t(chave), 'fraco', 8, anchor='nw', largura=meio)

    def _desfazer_2(self):
        hoje = datetime.date.today()
        d = lambda dias: idiomas.data(datetime.datetime.combine(hoje - datetime.timedelta(days=dias),
                                                                 datetime.time()))
        fim = self.lista_backups(px(36), px(36), self.w - px(72), [
            (d(9), '🔒 ' + t('backup_original'), True),
            (d(0), t('titulo_reset', nomes='Te Awaroa National Park'), False),
            (d(2), t('titulo_reset', nomes='Yukon Valley'), False)], selecionada=1, titulo=t('rest_titulo'))
        self.botao(px(36), fim + px(14), t('bt_restaurar_este'), tamanho=8)

    def _desfazer_3(self):
        c = self.c
        x, y, larg = px(30), px(28), self.w - px(60)
        cols = (x + px(12), x + px(220), x + px(330))
        self.texto(x, y - px(12), t('rest_passo2').split('(')[0].strip().upper(), negrito=True, tamanho=8)
        self.img(x, y, comp.img_ret(self.cv, larg, px(112), px(6), c['sup'], c['sup'], c['borda'], 1.0))
        for col, chave in zip(cols, ('col_mapa', 'col_agora', 'col_depois')):
            self.texto(col, y + px(14), t(chave), 'fraco', 8, True)
        linhas = (('Te Awaroa National Park', t('mapa_resetado_curto'), '16/23', True),
                  ('Yukon Valley', '22/52', '22/52', False),
                  ('Intisuyu', '11/94', '11/94', False))
        for i, (nome, agora, depois, muda) in enumerate(linhas):
            ly = y + px(30) + i * px(26)
            if muda:
                self.caixa(x + px(2), ly, x + larg - px(2), ly + px(24), 'diferente_fundo', None)
            self.texto(cols[0], ly + px(12), nome, tamanho=8, negrito=muda)
            self.texto(cols[1], ly + px(12), agora, 'fraco', 8)
            self.texto(cols[2], ly + px(12), depois, 'texto', 8, negrito=muda)
        self.texto(x, y + px(130), t('il_amarelo'), 'aviso', 9, True)

    def _desfazer_4(self):
        hoje = datetime.date.today()
        d = lambda dias: idiomas.data(datetime.datetime.combine(hoje - datetime.timedelta(days=dias),
                                                                 datetime.time()))
        fim = self.lista_backups(px(36), px(36), self.w - px(72), [
            (d(9), '🔒 ' + t('backup_original'), True),
            (d(0), t('titulo_reset', nomes='Te Awaroa National Park'), False),
            (d(2), t('titulo_reset', nomes='Yukon Valley'), False)], selecionada=0, titulo=t('rest_titulo'))
        self.texto(px(36), fim + px(22), t('il_original_sempre'), 'destaque', 9, True)

    def _desfazer_5(self):
        hoje = datetime.date.today()
        d = lambda dias: idiomas.data(datetime.datetime.combine(hoje - datetime.timedelta(days=dias),
                                                                 datetime.time()))
        fim = self.lista_backups(px(36), px(36), self.w - px(72), [
            (d(0), t('titulo_save_manual') + '  —  "' + t('il_apelido_exemplo') + '"  ·  13,1 MB', False),
            (d(1), t('titulo_save_manual') + '  ·  13,0 MB', False)], selecionada=0, titulo=t('rest_save_titulo'))
        self.texto(px(36), fim + px(22), t('il_save_aviso'), 'aviso', 9, True, largura=self.w - px(72))

    def _desfazer_6(self):
        x, y = px(48), px(30)
        for i, chave in enumerate(('il_abra_jogo', 'il_local', 'il_restaurado')):
            yy = y + i * px(48)
            self.circulo(x, yy, 'atual' if i == 0 else 'espera', i + 1)
            self.texto(x + px(42), yy + px(13), t(chave), tamanho=11, negrito=(i == 1))

    def _intro_7(self):
        x, y = px(48), px(30)
        for i, chave in enumerate(('il_abra_jogo', 'il_local', 'il_entre_mapa')):
            yy = y + i * px(48)
            self.circulo(x, yy, 'atual' if i == 0 else 'espera', i + 1)
            self.texto(x + px(42), yy + px(13), t(chave), tamanho=11, negrito=(i == 1))

    # --- guia do Windows Defender
    def defender(self, n):
        w, h = self.w, self.h
        c = self.c
        if n == 1:
            # menu Iniciar com a busca
            self.img(px(40), px(20), comp.img_ret(self.cv, w - px(80), h - px(40), px(10), c['fundo'], c['sup'],
                                                  c['borda'], 1.0))
            self.img(px(64), px(40), comp.img_ret(self.cv, w - px(128), px(34), px(17), c['sup'], c['fundo'],
                                                  c['borda'], 1.0))
            self.texto(px(84), px(57), '🔍  ' + t('win_seguranca'), tamanho=10)
            self.texto(px(70), px(100), t('win_melhor'), 'fraco', 8, negrito=True)
            self.caixa(px(64), px(112), w - px(64), px(150), 'sup', None)
            self.texto(px(80), px(131), '🛡  ' + t('win_seguranca'), tamanho=10, negrito=True)
            self.anel(px(62), px(110), w - px(62), px(152))
            return
        # janela da Segurança do Windows: menu à esquerda e conteúdo à direita
        self.img(px(16), px(12), comp.img_ret(self.cv, w - px(32), h - px(24), px(8), c['fundo'], c['sup'],
                                              c['borda'], 1.0))
        self.texto(px(30), px(28), t('win_seguranca'), 'fraco', 8)
        menu = ('win_inicio', 'win_virus', 'win_conta', 'win_firewall', 'win_aplicativos')
        for i, chave in enumerate(menu):
            yy = px(52) + i * px(24)
            ativo = (n >= 3 and chave == 'win_virus')
            if ativo:
                self.caixa(px(26), yy - px(10), px(150), yy + px(10), 'sup', None)
            nome = t(chave) if len(t(chave)) <= 17 else t(chave)[:16] + '…'
            self.texto(px(34), yy, nome, 'texto' if ativo else 'fraco', 8)
        x0 = px(172)
        if n == 2:
            self.texto(x0, px(40), t('win_seguranca_rapida'), negrito=True, tamanho=10)
            for i, chave in enumerate(('win_virus', 'win_conta', 'win_firewall', 'win_aplicativos')):
                cx = x0 + (i % 2) * px(170)
                cy = px(62) + (i // 2) * px(58)
                self.caixa(cx, cy, cx + px(158), cy + px(48), 'sup', 'borda')
                self.texto(cx + px(10), cy + px(24), ('🛡  ' if i == 0 else '▫  ') + t(chave), tamanho=8,
                           largura=px(140), negrito=(i == 0))
                if i == 0:
                    self.anel(cx - px(3), cy - px(3), cx + px(161), cy + px(51))
        elif n == 3:
            self.texto(x0, px(40), t('win_virus'), negrito=True, tamanho=10)
            for i in range(3):
                self.caixa(x0, px(60) + i * px(12), x0 + px(240 - i * 50), px(64) + i * px(12), 'borda', None)
            self.texto(x0, px(114), t('win_ransomware_titulo'), negrito=True, tamanho=9)
            self.texto(x0, px(136), t('win_ransomware'), 'destaque', 9)
            bb = self.cv.bbox(self.cv.find_all()[-1])
            self.anel(bb[0] - px(5), bb[1] - px(4), bb[2] + px(5), bb[3] + px(4))
        elif n == 4:
            self.texto(x0, px(40), t('win_ransomware_titulo'), negrito=True, tamanho=10)
            self.texto(x0, px(66), t('win_cfa'), tamanho=9)
            # chave "Ativado"
            ky = px(88)
            self.img(x0, ky - px(8), comp.img_ret(self.cv, px(36), px(16), px(8), c['destaque'], c['fundo']))
            self.cv.create_oval(x0 + px(22), ky - px(5), x0 + px(32), ky + px(5), fill='#ffffff', outline='#ffffff')
            self.texto(x0 + px(46), ky, t('win_ligado'), 'fraco', 8)
            self.texto(x0, px(112), t('win_historico'), 'fraco', 8)
            self.texto(x0, px(148), t('win_permitir'), 'destaque', 9, largura=w - x0 - px(40))
            bb = self.cv.bbox(self.cv.find_all()[-1])
            self.anel(bb[0] - px(5), bb[1] - px(4), bb[2] + px(5), bb[3] + px(4))
        elif n == 5:
            # "Aplicativos bloqueados recentemente": a linha do programa, com caminho, data e hora
            exe = os.path.basename(caminho_do_programa())
            quando = getattr(getattr(self.cv, 'app', None), 'bloqueado_em', None) or datetime.datetime.now()
            self.texto(x0, px(40), t('win_recentes'), negrito=True, tamanho=9, largura=w - x0 - px(40))
            self.caixa(x0, px(62), w - px(30), px(118), 'sup', 'borda')
            self.texto(x0 + px(12), px(78), exe, tamanho=9, negrito=True)
            self.texto(x0 + px(12), px(96), 'C:' + chr(92) + '…' + chr(92) + exe, 'fraco', 8)
            self.texto(x0 + px(12), px(110), f'{quando:%d/%m/%Y  %H:%M}', 'fraco', 8)
            bx, by = w - px(54), px(90)
            self.cv.create_oval(bx - px(11), by - px(11), bx + px(11), by + px(11), fill=self.c['destaque'],
                                outline=self.c['destaque'])
            self.texto(bx, by, '+', 'destaque_texto', 11, negrito=True, anchor='center')
            self.anel(bx - px(15), by - px(15), bx + px(15), by + px(15))
            self.caixa(x0, px(128), w - px(30), px(150), 'fundo', 'borda')
            self.texto(x0 + px(12), px(139), 'OneDrive.exe  ·  …', 'fraquinho', 8)
        else:
            # "Procurar todos os aplicativos": colar a pasta na barra de endereço, lá em cima
            exe = os.path.basename(caminho_do_programa())
            self.texto(x0, px(36), t('win_procurar'), negrito=True, tamanho=9)
            self.caixa(x0, px(52), w - px(30), px(74), 'fundo', 'borda')
            self.texto(x0 + px(8), px(63), '📁  C:' + chr(92) + '…' + chr(92) + os.path.basename(os.path.dirname(caminho_do_programa())),
                       tamanho=8)
            self.anel(x0 - px(3), px(49), w - px(27), px(77))
            self.texto(w - px(36), px(63), 'Enter ↵', 'destaque', 8, negrito=True, anchor='e')
            self.caixa(x0, px(84), w - px(30), px(106), 'sup', None)
            self.texto(x0 + px(8), px(95), '▣  ' + exe, tamanho=8, negrito=True)
            self.texto(x0, px(126), t('win_nome') + ':', 'fraco', 8)
            self.caixa(x0 + px(44), px(116), w - px(110), px(136), 'fundo', 'borda')
            self.texto(x0 + px(52), px(126), exe, tamanho=8)
            self.caixa(w - px(100), px(114), w - px(30), px(138), 'destaque', None)
            self.texto(w - px(65), px(126), t('win_abrir'), 'destaque_texto', 8, negrito=True, anchor='center')


class JanelaDefender(Janela):
    """Passo a passo para liberar o programa no "Acesso Controlado a Pastas" do Windows Defender."""

    TOTAL = 6

    def __init__(self, app):
        super().__init__(app, t('guia_titulo'))
        self.pagina = 1
        c = temas.CORES[temas.atual()]
        self.larg_il, self.alt_il = px(470), px(190)

        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, t('guia_titulo').upper(), negrito=True, tamanho=14).grid(row=0, column=0, columnspan=2, sticky='w')
        rotulo(corpo, t('guia_intro'), 'fraco', 10).grid(row=1, column=0, columnspan=2, sticky='w',
                                                          pady=(px(4), px(16)))
        # lista dos passos à esquerda
        lado = ttk.Frame(corpo)
        lado.grid(row=2, column=0, sticky='nw', padx=(0, px(26)))
        self.itens = []
        for i in range(1, self.TOTAL + 1):
            linha = ttk.Frame(lado)
            linha.pack(fill='x', pady=px(4))
            circ = comp.Circulo(linha, i, tam=px(24))
            circ.itemconfigure(circ._txt, font=temas.fonte(9, 'bold'))
            circ.pack(side='left')
            nome = rotulo(linha, t(f'guia_passo_{i}'), 'fraco', 10, cursor='hand2', wraplength=px(190),
                          justify='left', anchor='w')
            nome.pack(side='left', padx=(px(10), 0))
            for w in (circ, nome):
                w.bind('<Button-1>', lambda e, n=i: self.ir(n))
            self.itens.append((circ, nome))

        # instrução à direita
        direita = ttk.Frame(corpo)
        direita.grid(row=2, column=1, sticky='nsew')
        self.contador = rotulo(direita, '', 'destaque', 9, negrito=True, anchor='w')
        self.contador.pack(fill='x')
        self.instrucao = rotulo(direita, '', wraplength=self.larg_il, justify='left', anchor='nw', height=4)
        self.instrucao.pack(fill='x', pady=(px(4), px(10)))
        self.desenho = tk.Canvas(direita, width=self.larg_il, height=self.alt_il, bg=c['sup'],
                                 highlightthickness=1, highlightbackground=c['borda'], bd=0)
        self.desenho.pack()
        rotulo(direita, t('guia_caminho'), 'fraco', 9, anchor='w').pack(fill='x', pady=(px(14), px(4)))
        caixa = ttk.Frame(direita)
        caixa.pack(fill='x')
        self.caminho = ttk.Entry(caixa)
        self.caminho.insert(0, os.path.dirname(caminho_do_programa()))   # a pasta, para a barra de endereço
        self.caminho.state(['readonly'])
        self.caminho.pack(side='left', fill='x', expand=True)
        self.bt_copiar = ttk.Button(caixa, text=t('bt_copiar'), command=self.copiar)
        self.bt_copiar.pack(side='left', padx=(px(8), 0))
        self.copiado = rotulo(direita, '', 'destaque', 9, anchor='w')
        self.copiado.pack(fill='x', pady=(px(4), 0))
        rotulo(direita, t('guia_aviso_mover'), 'aviso', 9, wraplength=self.larg_il, justify='left').pack(
            fill='x', pady=(px(6), 0))

        bts = ttk.Frame(corpo)
        bts.grid(row=3, column=0, columnspan=2, sticky='ew', pady=(px(14), 0))
        self.bt_seguranca = ttk.Button(bts, text=t('bt_abrir_seguranca'), command=app.abrir_seguranca)
        self.bt_seguranca.pack(side='left')
        self.bt_proximo = ttk.Button(bts, style='Primario.TButton', command=self.proximo)
        self.bt_proximo.pack(side='right')
        self.bt_voltar = ttk.Button(bts, text=t('intro_voltar'), command=self.voltar)
        self.bt_voltar.pack(side='right', padx=px(8))
        corpo.columnconfigure(1, weight=1)
        self.mostrar()
        _centralizar(self, app)

    def mostrar(self):
        n = self.pagina
        for i, (circ, nome) in enumerate(self.itens, start=1):
            circ.definir('feito' if i < n else ('atual' if i == n else 'espera'))
            nome.config(fg=temas.cor('texto') if i == n else temas.cor('fraco'),
                        font=temas.fonte(10, 'bold') if i == n else temas.fonte(10))
        self.contador.config(text=t('guia_contador', n=n, total=self.TOTAL))
        self.instrucao.config(text=self.texto_do_passo(n))
        self.bt_voltar.state(['disabled'] if n == 1 else ['!disabled'])
        self.bt_proximo.config(text=t('bt_testar_de_novo') if n == self.TOTAL else t('intro_proximo'))
        self.desenho.app = self.app
        _antes = getattr(self, "_ultima_pagina", n)
        Ilustracoes(self.desenho, self.larg_il, self.alt_il).defender(n)
        deslizar(self.desenho, _antes, n)
        self._ultima_pagina = n

    def ir(self, n):
        self.pagina = n
        self.mostrar()

    def proximo(self):
        if self.pagina == self.TOTAL:
            if self.app.testar_de_novo(parent=self):
                self.destroy()
            return
        self.ir(self.pagina + 1)

    def voltar(self):
        if self.pagina > 1:
            self.ir(self.pagina - 1)

    def texto_do_passo(self, n):
        exe = os.path.basename(caminho_do_programa())
        if n == 5:
            quando = getattr(self.app, 'bloqueado_em', None)
            extra = t('guia_quando', data=f'{quando:%d/%m/%Y}', hora=f'{quando:%H:%M}') if quando else ''
            return t('guia_texto_5', exe=exe, quando=extra)
        if n == 6:
            return t('guia_texto_6', exe=exe)
        return t(f'guia_texto_{n}')

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(os.path.dirname(caminho_do_programa()))
        self.copiado.config(text=t('copiado'))


class JanelaVerificacao(Janela):
    """Tela "Verificação antes de começar".

    modo 'info'  : só mostra (ao abrir o programa ou pelo link "detalhes");
    modo 'antes' : aparece antes de alterar o save quando algo impede; termina com
                   self.continuar = True (seguir) ou False (cancelar).
    Regras: nada é fechado sem o clique do usuário, nada é fechado à força, e depois
    de cada botão a verificação é feita de novo."""

    BOTOES_FECHAR = {'steam': 'bt_fechar_steam', 'onedrive': 'bt_fechar_onedrive', 'epic': 'bt_fechar_epic',
                     'googledrive': 'bt_fechar_googledrive', 'dropbox': 'bt_fechar_dropbox'}

    def __init__(self, app, modo, resultado, depois=None):
        super().__init__(app, t('verif_titulo'), redimensionar=True)
        self.modo, self.resultado, self.depois = modo, resultado, depois
        self.continuar = False
        self._espera = None
        self._auto = None             # nova verificação sozinha enquanto algo impede
        self.botoes_itens = []        # botões de cada item ("Fechar Steam", "Corrigir"...)
        self.geometry(f'{px(720)}x{px(600)}')
        self.minsize(px(620), px(460))
        self.protocol('WM_DELETE_WINDOW', self._ao_fechar_no_x)

        corpo = ttk.Frame(self, padding=px(22))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, t('verif_titulo').upper(), 'fraco', 9, negrito=True).pack(anchor='w')
        # cabeçalho grande com o estado: tudo pronto / precisa resolver / leia antes de seguir
        cab = ttk.Frame(corpo)
        cab.pack(fill='x', pady=(px(6), px(10)))
        self.icone_estado = comp.Circulo(cab, '!', tam=px(40))
        self.icone_estado.pack(side='left', anchor='n', padx=(0, px(14)))
        textos = ttk.Frame(cab)
        textos.pack(side='left', fill='x', expand=True)
        self.titulo_estado = rotulo(textos, '', negrito=True, tamanho=15)
        self.titulo_estado.pack(anchor='w')
        self.texto_estado = rotulo(textos, '', 'fraco', 10, wraplength=px(600), justify='left')
        self.texto_estado.pack(anchor='w', fill='x')
        self.area = comp.AreaRolavel(corpo, largura=None, fundo=temas.cor('fundo'), margem=0)
        self.area.pack(fill='both', expand=True)
        self.mensagem = rotulo(corpo, '', 'aviso', 10, anchor='w', justify='left', wraplength=px(670))
        self.mensagem.pack(fill='x', pady=(px(6), 0))
        self.barra = ttk.Frame(corpo)
        self.barra.pack(fill='x', pady=(px(12), 0))
        self.desenhar()
        _centralizar(self, app)

    # -------------------------------------------------------------- desenho
    @property
    def estado(self):
        r = self.resultado
        return 'impede' if r.impedimentos else ('atencao' if r.avisos else 'ok')

    def desenhar(self):
        dentro = self.area.dentro
        for w in dentro.winfo_children() + self.barra.winfo_children():
            w.destroy()
        self.botoes_itens = []
        r = self.resultado
        estado = self.estado
        self.icone_estado.definir({'ok': 'feito', 'impede': 'erro', 'atencao': 'aviso'}[estado])
        self.titulo_estado.config(text=t(f'verif_estado_{estado}'),
                                  fg=temas.cor({'ok': 'destaque', 'impede': 'erro', 'atencao': 'aviso'}[estado]))
        texto = t(f'verif_estado_{estado}_texto')
        if self.modo == 'antes' and estado != 'ok':
            texto = t(f'verif_antes_{estado}_texto')
        self.texto_estado.config(text=texto)
        if estado == 'ok':
            rotulo(dentro, t('verif_ok_lista'), 'fraco', 10, wraplength=px(620), justify='left').pack(
                anchor='w', pady=(px(6), 0))
        for titulo, itens, cor in ((t('verif_impede'), r.impedimentos, 'erro'),
                                   (t('verif_atencao'), r.avisos, 'aviso')):
            if not itens:
                continue
            rotulo(dentro, titulo.upper(), cor, 9, negrito=True).pack(anchor='w', pady=(px(10), px(4)))
            for item in itens:
                self._linha(dentro, item)
        if self.app.onedrive_fechado and not diagnostico.esta_aberto('onedrive.exe'):
            linha = ttk.Frame(dentro)
            linha.pack(fill='x', pady=(px(8), 0))
            ttk.Button(linha, text=t('bt_reabrir_onedrive'), command=self.reabrir_onedrive).pack(side='right')
        ttk.Button(self.barra, text=t('bt_verificar_de_novo'), command=self.verificar_de_novo).pack(side='left')
        self.bt_seguir = None
        if self.modo == 'antes':
            ttk.Button(self.barra, text=t('bt_cancelar'), command=self.cancelar).pack(side='right')
            if r.impedimentos:
                bt = ttk.Button(self.barra, text=t('bt_continuar_mesmo_assim'), command=self.continuar_mesmo_assim)
                if r.jogo_aberto:
                    bt.state(['disabled'])   # com o jogo aberto, a alteração seria recusada de qualquer jeito
            else:
                bt = ttk.Button(self.barra, text=t('bt_continuar'), style='Primario.TButton', command=self.seguir)
            bt.pack(side='right', padx=px(8))
            self.bt_seguir = bt
        elif estado == 'impede':
            # o que é obrigatório só fecha quando for resolvido (ou saindo do programa)
            self.link_sair = comp.Link(self.barra, t('verif_sair_do_programa'), self.sair_do_programa, tamanho=9)
            self.link_sair.pack(side='right', padx=(px(12), 0))
        elif estado == 'atencao':
            self.bt_seguir = ttk.Button(self.barra, text=t('bt_li_pode_seguir'), style='Primario.TButton',
                                        command=self.li_os_avisos)
            self.bt_seguir.pack(side='right')
        else:
            self.bt_seguir = ttk.Button(self.barra, text=t('bt_fechar'), style='Primario.TButton',
                                        command=self.cancelar)
            self.bt_seguir.pack(side='right')
        self._agendar_auto()

    def _linha(self, pai, item):
        """Um cartão por item: título, o que está acontecendo e o botão que resolve (quando houver)."""
        c = temas.CORES[temas.atual()]
        grave = item.nivel == 'impede'
        fundo = c['erro_suave'] if grave else c['aviso_suave']
        cartao = tk.Frame(pai, bg=fundo, highlightbackground=c['erro'] if grave else c['aviso_borda'],
                          highlightthickness=1)
        cartao.pack(fill='x', pady=px(4))
        botoes = tk.Frame(cartao, bg=fundo)
        botoes.pack(side='right', anchor='n', padx=px(10), pady=px(10))
        textos = tk.Frame(cartao, bg=fundo)
        textos.pack(side='left', fill='x', expand=True, padx=px(12), pady=px(8))
        icone = '⛔' if grave else '⚠'
        titulo = t(f'item_titulo_{item.tipo}') if f'item_titulo_{item.tipo}' in idiomas.TEXTOS['pt'] else item.tipo
        rotulo(textos, f'{icone}  {titulo}', 'erro' if grave else 'aviso', 10, negrito=True, fundo=fundo).pack(
            anchor='w')
        corpo_txt = rotulo(textos, item.texto, 'texto', 9, fundo=fundo, wraplength=px(470), justify='left')
        corpo_txt.pack(anchor='w', fill='x', pady=(px(2), 0))
        chave = item.tipo
        if item.tipo == 'em_uso':
            chave = item.dados['programa'].chave
        bt = None
        if chave in self.BOTOES_FECHAR:
            bt = ttk.Button(botoes, text=t(self.BOTOES_FECHAR[chave]),
                            command=lambda c=chave: self.fechar_programa(c))
        elif item.tipo == 'somente_leitura':
            bt = ttk.Button(botoes, text=t('bt_corrigir'), command=lambda i=item: self.corrigir(i))
        if bt is not None:
            bt.pack()
            self.botoes_itens.append(bt)

    def _agendar_auto(self):
        """Enquanto algo impede, confere de novo sozinho a cada 3 s (ex.: quando o jogo é fechado)."""
        if self._auto:
            try:
                self.after_cancel(self._auto)
            except tk.TclError:
                pass
            self._auto = None
        if self.estado == 'impede' and self.verificar_sozinho:
            self._auto = self.after(3000, self._auto_verificar)

    # Nova verificação automática enquanto algo impede (os testes desligam isto).
    verificar_sozinho = True

    def _auto_verificar(self):
        self._auto = None
        if not self.winfo_exists() or self._espera:
            return
        antes = self.estado
        self.verificar_de_novo()
        if antes == 'impede' and self.estado != 'impede':
            self.mensagem.config(text='✔ ' + t('verif_resolvido'), fg=temas.cor('destaque'))

    def _ao_fechar_no_x(self):
        if self.modo == 'info' and self.estado == 'impede':
            self.mensagem.config(text=t('verif_nao_fecha'), fg=temas.cor('erro'))
            return
        if self.modo == 'info' and self.estado == 'atencao':
            self.li_os_avisos()
            return
        self.cancelar()

    def li_os_avisos(self):
        self.app.aceitar_avisos()
        self.continuar = True
        self._fechar()

    def sair_do_programa(self):
        if messagebox.askyesno(TITULO, t('verif_sair_confirmar'), parent=self):
            self._fechar(sem_depois=True)
            self.app.destroy()

    # --------------------------------------------------------------- botões
    def verificar_de_novo(self, mensagem=''):
        self.resultado = self.app.verificar_agora()
        self.mensagem.config(text=mensagem, fg=temas.cor('aviso'))
        self.desenhar()

    def corrigir(self, item):
        n = diagnostico.corrigir_somente_leitura(item.dados['itens'])
        self.verificar_de_novo(t('corrigidos', n=n))

    def fechar_programa(self, chave):
        exe, nome = diagnostico.PROGRAMAS[chave]
        if chave == 'steam':
            pediu = diagnostico.fechar_steam()
        elif chave == 'onedrive':
            caminho = diagnostico.fechar_onedrive()
            if caminho:
                self.app.onedrive_fechado = caminho
            pediu = bool(caminho)
        else:
            pediu = diagnostico.fechar_normalmente(exe)
            if not pediu:
                self.verificar_de_novo(t('nao_fechou', programa=nome))
                return
        if not pediu:
            self.verificar_de_novo(t('nao_achei_programa', programa=nome))
            return
        self.mensagem.config(text=t('fechando', programa=nome))
        self._aguardar_fechar(exe, nome, tentativas=20)

    def _aguardar_fechar(self, exe, nome, tentativas):
        if not self.winfo_exists():
            return
        if not diagnostico.esta_aberto(exe):
            self.verificar_de_novo()
        elif tentativas <= 0:
            self.verificar_de_novo(t('nao_fechou', programa=nome))
        else:
            self._espera = self.after(1000, lambda: self._aguardar_fechar(exe, nome, tentativas - 1))

    def reabrir_onedrive(self):
        diagnostico.reabrir_onedrive(self.app.onedrive_fechado)
        self.app.onedrive_fechado = None
        self.after(1500, self.verificar_de_novo)

    def continuar_mesmo_assim(self):
        if messagebox.askyesno(TITULO, t('confirmar_continuar_risco'), icon='warning', parent=self):
            registro.log('Verificação: o usuário escolheu "Continuar mesmo assim".', 'AVISO')
            self.seguir()

    def seguir(self):
        self.continuar = True
        self._fechar()

    def cancelar(self):
        self.continuar = False
        self._fechar()

    def _fechar(self, sem_depois=False):
        for job in (self._espera, self._auto):
            if job:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        self._espera = self._auto = None
        self.destroy()
        if self.depois and not sem_depois:
            try:
                self.app._agendados.append(self.app.after(150, self.depois))
            except tk.TclError:
                pass


class JanelaErro(Janela):
    """Janela de erro: o que aconteceu, a causa encontrada (quando der) e "Copiar detalhes"."""

    def __init__(self, app, mensagem, causa, erro, contexto, parent=None):
        super().__init__(app, t('erro_titulo'), parent=parent, redimensionar=True)
        self.minsize(px(560), px(320))
        c = temas.CORES[temas.atual()]

        corpo = ttk.Frame(self, padding=px(22))
        corpo.pack(fill='both', expand=True)
        cab = ttk.Frame(corpo)
        cab.pack(fill='x')
        icone = comp.Circulo(cab, '!', tam=px(32))
        icone.definir('aviso')
        icone.itemconfigure(icone._img, image=comp.guardar_imagem(
            icone, ('erro_ic', px(32)), lambda: _circulo_cheio(px(32), c['erro'], c['fundo'])))
        icone.itemconfigure(icone._txt, fill='#ffffff')
        icone.pack(side='left', padx=(0, px(12)))
        rotulo(cab, t('erro_titulo').upper(), 'erro', 14, negrito=True).pack(side='left')
        self.frase = app.zoeira.texto('J12')
        if self.frase:
            rotulo(corpo, self.frase, 'fraco', 10, wraplength=px(620), justify='left').pack(anchor='w', pady=(px(10), 0))
        texto = mensagem
        if causa and causa.textos:
            titulo = t('erro_causa_encontrada') if causa.encontrada else t('erro_causas_possiveis')
            texto += '\n\n' + titulo + '\n' + '\n'.join('•  ' + c for c in causa.textos)
            if causa.cfa_confirmado:
                texto += '\n\n' + core.mensagem_acesso_controlado(caminho_do_programa())
        self.texto = texto
        caixa = tk.Text(corpo, wrap='word', height=14, width=78, relief='flat', borderwidth=0, padx=px(12),
                        pady=px(10), font=temas.fonte(10), bg=c['sup'], fg=c['texto'],
                        highlightthickness=1, highlightbackground=c['borda'])
        caixa.insert('1.0', texto)
        caixa.config(state='disabled')
        caixa.pack(fill='both', expand=True, pady=(px(14), px(10)))
        self.aviso = ttk.Label(corpo, text='', style='Fraco.TLabel')
        self.aviso.pack(anchor='w')
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(8), 0))
        ttk.Button(bts, text=t('bt_copiar_detalhes'), command=self.copiar).pack(side='left')
        ttk.Button(bts, text=t('bt_abrir_pasta_logs'), command=app.abrir_logs).pack(side='left', padx=px(8))
        ttk.Button(bts, text=t('bt_fechar'), command=self.destroy).pack(side='right')
        self.bt_enviar_erro = ttk.Button(bts, text=t('bt_enviar_erro'), style='Primario.TButton',
                                         command=lambda: JanelaSugestao(app, 'erro', self.detalhes_sem_log,
                                                                        parent=self))
        self.bt_enviar_erro.pack(side='right', padx=(0, px(8)))
        self.detalhes = self._montar_detalhes(erro, contexto)
        _centralizar(self, app)

    def _montar_detalhes(self, erro, contexto):
        import traceback
        linhas = [f'Mission Rewind {VERSAO}', f'Operação: {contexto}', '', self.texto, '',
                  'Erro técnico: ' + repr(erro)]
        original = getattr(erro, 'original', None)
        if original is not None:
            linhas.append('Erro original: ' + repr(original))
        if isinstance(erro, BaseException) and erro.__traceback__:
            linhas.append(''.join(traceback.format_exception(type(erro), erro, erro.__traceback__)).rstrip())
        self.detalhes_sem_log = registro.mascarar('\n'.join(linhas))   # "Enviar este erro" (log só com a caixinha)
        log = registro.conteudo_atual(limite=8000)
        if log:
            linhas += ['', '----- log -----', log]
        return registro.mascarar('\n'.join(linhas))

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.detalhes)
        self.aviso.config(text=t('detalhes_copiados'))


class Caixa(Janela):
    """Caixinha de mensagem no visual do app (no lugar das caixas padrão do Windows).
    tipo: 'info', 'aviso', 'erro' ou 'pergunta'. O 1º parágrafo do texto fica em destaque."""

    ICONES = {'info': ('atual', 'i'), 'aviso': ('aviso', '!'), 'erro': ('erro', '!'), 'pergunta': ('atual', '?')}

    def __init__(self, app, texto, tipo='info', perguntar=False, parent=None):
        super().__init__(app, TITULO, parent=parent)
        self.resposta = False
        self.protocol('WM_DELETE_WINDOW', self.nao)
        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        linha = ttk.Frame(corpo)
        linha.pack(fill='x')
        estado, simbolo = self.ICONES.get(tipo, self.ICONES['info'])
        icone = comp.Circulo(linha, simbolo, tam=px(36))
        icone.definir(estado)
        icone.pack(side='left', anchor='n', padx=(0, px(16)))
        textos = ttk.Frame(linha)
        textos.pack(side='left', fill='x', expand=True)
        partes = [p for p in str(texto).split(chr(10) * 2) if p.strip()] or ['']
        self.textos = partes
        rotulo(textos, partes[0], negrito=True, tamanho=11, wraplength=px(430), justify='left').pack(
            anchor='w', fill='x')
        for p in partes[1:]:
            rotulo(textos, p, tamanho=10, wraplength=px(430), justify='left').pack(anchor='w', fill='x',
                                                                                   pady=(px(8), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(20), 0))
        if perguntar:
            self.bt_sim = ttk.Button(bts, text=t('cx_sim'), style='Primario.TButton', command=self.sim)
            self.bt_sim.pack(side='right')
            ttk.Button(bts, text=t('cx_nao'), command=self.nao).pack(side='right', padx=(0, px(10)))
        else:
            self.bt_sim = ttk.Button(bts, text=t('cx_ok'), style='Primario.TButton', command=self.sim)
            self.bt_sim.pack(side='right')
        self.bind('<Return>', lambda e: self.sim())
        self.bind('<Escape>', lambda e: self.nao())
        _centralizar(self, parent or app)
        self.bt_sim.focus_set()

    def sim(self):
        self.resposta = True
        self.destroy()

    def nao(self):
        self.resposta = False
        self.destroy()


class _CaixasDoApp:
    """Mesmos nomes do tkinter.messagebox (showinfo, askyesno...), mas no visual do app.
    Os testes trocam estas funções (mock) do mesmo jeito que faziam com o messagebox."""

    @staticmethod
    def _mostrar(texto, tipo, perguntar, parent):
        raiz = tk._default_root
        dono = parent if parent is not None else raiz
        if dono is None:
            return False
        app = dono if isinstance(dono, App) else getattr(dono, 'app', raiz)
        caixa = Caixa(app, texto, tipo, perguntar, parent=parent if parent is not None else None)
        caixa.wait_window()
        return caixa.resposta

    def showinfo(self, titulo=None, texto='', parent=None, **_):
        self._mostrar(texto, 'info', False, parent)

    def showwarning(self, titulo=None, texto='', parent=None, **_):
        self._mostrar(texto, 'aviso', False, parent)

    def showerror(self, titulo=None, texto='', parent=None, **_):
        self._mostrar(texto, 'erro', False, parent)

    def askyesno(self, titulo=None, texto='', parent=None, icon=None, **_):
        return self._mostrar(texto, 'aviso' if icon == 'warning' else 'pergunta', True, parent)


messagebox = _CaixasDoApp()


def _linha_do_mapa(w):
    """Clique dentro de uma linha da lista de mapas: o balão aponta para a linha inteira."""
    x = w
    while x is not None:
        if isinstance(x, LinhaMapa):
            return x
        x = getattr(x, 'master', None)
    return w


def _dentro_de(w, pai):
    """True se o widget w é o próprio `pai` ou está dentro dele."""
    while w is not None:
        if w is pai:
            return True
        w = getattr(w, 'master', None)
    return False


def _visivel(w):
    try:
        return w is not None and bool(w.winfo_exists()) and bool(w.winfo_ismapped())
    except tk.TclError:
        return False


def _cor_de_fundo(w):
    """Cor do fundo de um widget (sobe pelos pais até achar)."""
    estilo = ttk.Style()
    while w is not None:
        try:
            cor = w.cget('background')
            if cor:
                return str(cor)
        except tk.TclError:
            try:
                cor = estilo.lookup(w.cget('style') or w.winfo_class(), 'background')
                if cor:
                    return str(cor)
            except tk.TclError:
                pass
        w = getattr(w, 'master', None)
    return temas.cor('fundo')


QUADRO = 15          # ms por quadro das animações (~60 por segundo)


class Pulso:
    """Moldura que "respira" em volta do lugar onde a pessoa deve clicar agora (o botão do próximo
    passo: verificação → "Sim, é este save" → backup → lista de mapas → botão principal). Quando
    o passo fica pronto, ela passa sozinha para o seguinte. Some com "Reduzir animações", com uma
    janela aberta na frente e enquanto não há nada a fazer.

    São 4 tirinhas finas postas por cima da janela principal, em volta do alvo (sem mexer no
    layout). A cada quadro elas acompanham o alvo (se a janela rolar ou mudar de tamanho)."""

    QUADRO = 30          # ms
    CICLO = 1400         # ms por "respiração"

    def __init__(self, app):
        self.app = app
        self.alvo = None
        self.linhas = []
        self._t = 0
        self._ligado = False

    def ligar(self):
        if not self._ligado:
            self._ligado = True
            self._quadro()

    def _criar_linhas(self):
        if self.linhas and all(self._existe(l) for l in self.linhas):
            return
        self.linhas = [tk.Frame(self.app, bd=0, highlightthickness=0) for _ in range(4)]

    @staticmethod
    def _existe(w):
        try:
            return bool(w.winfo_exists())
        except tk.TclError:
            return False

    def esconder(self):
        self._partes = None
        for l in self.linhas:
            try:
                l.place_forget()
            except tk.TclError:
                pass

    def _quadro(self):
        import math
        app = self.app
        try:
            if not app.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            alvo = None if temas.menos_animacoes() else app._alvo_do_pulso()
        except (tk.TclError, AttributeError):
            alvo = None
        if alvo is not self.alvo:
            self.alvo, self._t0 = alvo, time.perf_counter()
        if alvo is None:
            self.esconder()
        else:
            try:
                self._desenhar(alvo, math)
            except tk.TclError:
                self.esconder()
        try:
            app.after(self.QUADRO, self._quadro)
        except tk.TclError:
            pass

    def _desenhar(self, alvo, math):
        app = self.app
        self._criar_linhas()
        x = alvo.winfo_rootx() - app.winfo_rootx()
        y = alvo.winfo_rooty() - app.winfo_rooty()
        w, h = alvo.winfo_width(), alvo.winfo_height()
        # 0 → 1 → 0 suave; a moldura se afasta um pouco e acende junto
        t_ms = (time.perf_counter() - getattr(self, '_t0', 0.0)) * 1000
        f = (1 - math.cos(2 * math.pi * (t_ms % self.CICLO) / self.CICLO)) / 2
        fundo = _cor_de_fundo(alvo.master if alvo.master is not None else app)
        cor = temas._misturar(fundo, temas.cor('destaque'), 0.25 + 0.75 * f)
        gap = px(2) + round(px(3) * f)
        e = max(2, px(2))
        x0, y0, x1, y1 = x - gap - e, y - gap - e, x + w + gap, y + h + gap
        larg, alt = x1 - x0 + e, y1 - y0 + e
        partes = ((x0, y0, larg, e), (x0, y1, larg, e), (x0, y0, e, alt), (x1, y0, e, alt))
        novo = partes != getattr(self, '_partes', None) or not self.linhas[0].winfo_ismapped()
        for linha, (lx, ly, lw, lh) in zip(self.linhas, partes):
            linha.configure(bg=cor)
            if novo:            # só mexe no lugar quando o alvo andou (mexer sempre deixava tudo lento)
                linha.place(x=lx, y=ly, width=lw, height=lh)
                tk.Misc.lift(linha)
        self._partes = partes


class Balao:
    """Balão de mensagem que aparece PERTO de onde a pessoa está mexendo (botão, passo, lista,
    menu), com uma setinha apontando para lá. Sem um lugar, aparece no alto do painel do mapa.

    Nasce junto do lugar, some sozinho em ~6 s (a barrinha mostra o tempo) e espera enquanto o mouse
    está em cima. Estilos: 'comum', 'dica' (etiqueta laranja) e 'raro' (dourado, com um brilho
    que passa uma vez). Nunca há dois ao mesmo tempo: um novo substitui o anterior.
    Com "Reduzir animações", ele só aparece e some (sem subir, sem brilho, sem barrinha andando)."""

    DURACAO = 6000          # ms na tela para texto maior
    DURACAO_CURTA = 4000    # ms para texto curto (até LIMITE_CURTO letras, mais ou menos 2 linhas)
    LIMITE_CURTO = 60

    @classmethod
    def duracao_de(cls, fala):
        """Texto curto: 4 s; maior (ou achado raro, que tem link para a coleção): 6 s."""
        if fala.estilo == 'raro' or getattr(fala, 'colecao', False) or len(fala.texto) > cls.LIMITE_CURTO:
            return cls.DURACAO
        return cls.DURACAO_CURTA
    PASSO = 20          # ms entre um quadro e outro da barrinha do tempo (antes 100: andava aos pulos)
    ENTRADA = 200       # ms do esmaecer ao aparecer
    SAIDA = 170         # ms do esmaecer ao sumir

    def __init__(self, app):
        self.app = app
        self.canvas = None
        self.fala = None
        self._vez = 0
        self.depois = None      # balão que vem logo depois deste (ex.: "Psiu" do 1º achado raro)
        self.perto = None
        self.seta = None
        self.seta_jan = None
        self.seta_xy = (0, 0)
        self.janela = None
        self.x = self.y = 0
        self.lado = None
        app.bind('<Configure>', self._janela_mexeu, add='+')

    def mostrar(self, fala, perto=None, acima=False):
        self.fechar()
        self.perto = perto
        app = self.app
        # cores INVERTIDAS (as do outro tema): balão escuro no app claro e claro no app escuro, para
        # destacar (com as cores do próprio tema, ele ficava apagado em cima do app)
        c = temas.CORES['escuro' if temas.atual() == 'claro' else 'claro']
        raro, dica = fala.estilo == 'raro', fala.estilo == 'dica'
        fundo = c['aviso_suave'] if raro else c['sup']
        borda = c['aviso_borda'] if raro else c['borda']
        cor_rot = c['aviso'] if raro else (c.get('voltar', c['aviso']) if dica else c['destaque'])
        rot = ('🥚 ' + t('balao_raro')) if raro else ('💡 ' + t('balao_dica')) if dica else NOME_BALAO
        if getattr(fala, 'rotulo', None):
            rot = '💡 ' + fala.rotulo
        if getattr(fala, 'selo', None):
            rot += '  ·  ' + fala.selo
        larg = px(340)
        pad = px(14)
        # O balão é uma janelinha própria (sem borda do Windows), por cima da principal: assim ele
        # pode esmaecer ao abrir e fechar e nunca fica escondido atrás do menu de configurações.
        jan = tk.Toplevel(app)
        jan.withdraw()
        jan.overrideredirect(True)
        jan.transient(app)
        jan.configure(bg=fundo)
        cv = tk.Canvas(jan, width=larg, height=px(60), bg=fundo, highlightthickness=1,
                       highlightbackground=borda, bd=0)
        cv.pack()
        self.janela, self.canvas, self.fala = jan, cv, fala
        self._vez += 1
        vez = self._vez
        cv.create_text(pad, pad, text=rot.upper(), anchor='nw', fill=cor_rot, font=temas.fonte(8, 'bold'),
                       tags='texto')
        txt = cv.create_text(pad, pad + px(18), text=fala.texto, anchor='nw', fill=c['texto'],
                             font=temas.fonte(10), width=larg - pad - px(30), tags='texto')
        x0, y0, x1, y1 = cv.bbox(txt)
        self.link_colecao = None
        if getattr(fala, 'colecao', False):    # achado raro: link para a coleção no Hall da fama
            self.link_colecao = cv.create_text(pad, y1 + px(6), text=t('balao_ver_colecao'), anchor='nw',
                                               fill=cor_rot, font=temas.fonte(9, 'bold', 'underline'),
                                               tags=('texto', 'colecao'))
            cv.tag_bind('colecao', '<Button-1>', lambda e: (self.fechar(), app.abrir_hall()))
            cv.tag_bind('colecao', '<Enter>', lambda e: cv.config(cursor='hand2'))
            cv.tag_bind('colecao', '<Leave>', lambda e: cv.config(cursor=''))
            y1 = cv.bbox(self.link_colecao)[3]
        alt = y1 + pad
        cv.config(height=alt)
        self.altura = alt
        self.x_fechar = cv.create_text(larg - px(12), px(12), text='✕', fill=c['fraquinho'],
                                       font=temas.fonte(10), tags=('texto', 'fechar'))
        cv.tag_bind('fechar', '<Button-1>', lambda e: self._terminar())
        self.barra = cv.create_rectangle(0, alt - max(2, px(3)), larg, alt + 1, fill=cor_rot, width=0)
        self.duracao = self.restante = self.duracao_de(fala)
        self.parado = False
        cv.bind('<Enter>', lambda e: setattr(self, 'parado', True))
        cv.bind('<Leave>', lambda e: setattr(self, 'parado', False))
        if fala.codigo.startswith('P'):     # recado do canal: clicar abre o YouTube
            cv.config(cursor='hand2')
            cv.tag_bind('texto', '<Button-1>', lambda e: abrir_link(LINK_YOUTUBE), add='+')
        app.update_idletasks()
        x, y, lado, seta = self._posicao(larg, alt, perto, acima)
        self.lado = lado
        self.x, self.y = x, y
        animar = not temas.menos_animacoes()
        # Já nasce no lugar certo (com a setinha) e só esmaece: nada desliza nem "pula"
        try:
            if animar:
                jan.attributes('-alpha', 0.0)
            self._colocar(jan, x, y)
            jan.deiconify()
        except tk.TclError:
            return
        if lado != 'dentro' and seta is not None:
            self._desenhar_seta(perto, x, y, larg, alt, lado, seta, fundo, borda, invisivel=animar)
        raiz = app._root()
        if animar:
            inicio = time.perf_counter()

            def surgir():
                if vez != self._vez:
                    return
                f = min(1.0, (time.perf_counter() - inicio) * 1000 / self.ENTRADA)
                f = 1 - (1 - f) ** 2                      # desacelera no fim
                try:
                    for j in (jan, self.seta_jan):
                        if j is not None:
                            j.attributes('-alpha', f)
                except tk.TclError:
                    return
                if f < 1.0:
                    raiz.after(QUADRO, surgir)
                elif raro:
                    self._brilho(vez, fundo, larg, alt)
            surgir()
        self._ultimo_tique = time.perf_counter()
        raiz.after(self.PASSO, lambda: self._contar(vez))

    def _colocar(self, jan, x, y):
        """Põe a janelinha em (x, y) contados a partir do canto da janela principal."""
        app = self.app
        jan.geometry(f'+{app.winfo_rootx() + int(x)}+{app.winfo_rooty() + int(y)}')

    def _janela_mexeu(self, evento):
        """A janela principal mudou de lugar ou de tamanho: o balão vai junto."""
        if evento.widget is not self.app or self.janela is None:
            return
        try:
            self._colocar(self.janela, self.x, self.y)
            if self.seta_jan is not None:
                self._colocar(self.seta_jan, *self.seta_xy)
        except tk.TclError:
            pass

    SETA = 9

    def _posicao(self, larg, alt, perto, acima=False):
        """(x, y, lado, ponto da seta). AO LADO do lugar (direita; sem espaço, esquerda), para não
        tampar onde a pessoa vai clicar em seguida; passos da faixa de cima: embaixo. Lugar grande:
        dentro dele, no alto à direita. Sem lugar: no painel do mapa. Nunca em cima da faixa do
        mapa (foto e brasão): se cobrir, desce para logo abaixo dela."""
        app = self.app
        W, H = app.winfo_width(), app.winfo_height()
        m, g = px(12), px(self.SETA) + px(3)
        protegidas = self._areas_protegidas(perto)
        evitar = protegidas[0] if protegidas else None

        def encosta(x, y, a):
            ex, ey, ew, eh = a
            return x < ex + ew and ex < x + larg and y < ey + eh and ey < y + alt

        def cobre(r):
            return any(encosta(r[0], r[1], a) for a in protegidas)

        def abaixo_da_faixa(r):
            x, y, lado, ponto = r
            y = evitar[1] + evitar[3] + m
            for a in sorted(protegidas[1:], key=lambda a: a[1]):    # e abaixo dos botões que vêm logo depois
                if encosta(x, y, a):
                    y = a[1] + a[3] + m
            y = min(y, max(m, H - alt - m))
            if lado in ('direita', 'esquerda'):
                if ponto is not None and not (y + px(14) <= ponto <= y + alt - px(14)):
                    ponto = None          # a seta já não apontaria para o lugar
            else:
                lado, ponto = 'dentro', None
            return x, y, lado, ponto

        if not _visivel(perto):
            perto = getattr(app, 'painel', None)
            if not _visivel(perto):
                return max(m, W - larg - m), m, 'dentro', None
        try:
            wx = perto.winfo_rootx() - app.winfo_rootx()
            wy = perto.winfo_rooty() - app.winfo_rooty()
            ww, wh = perto.winfo_width(), perto.winfo_height()
        except tk.TclError:
            return max(m, W - larg - m), m, 'dentro', None
        cx, cy = wx + ww // 2, wy + wh // 2

        def lado_vertical():
            x = min(max(m, cx - larg // 2), max(m, W - larg - m))
            seta_x = min(max(x + px(18), cx), x + larg - px(18))
            r = []
            if wy + wh + g + alt <= H - m:
                r.append((x, wy + wh + g, 'baixo', seta_x))
            if wy - g - alt >= m:
                r.append((x, wy - g - alt, 'cima', seta_x))
            return r

        def lado_horizontal():
            y = min(max(m, cy - alt // 2), max(m, H - alt - m))
            seta_y = min(max(y + px(14), cy), y + alt - px(14))
            r = []
            if wx + ww + g + larg <= W - m:
                r.append((wx + ww + g, y, 'direita', seta_y))
            if wx - g - larg >= m:
                r.append((wx - g - larg, y, 'esquerda', seta_y))
            return r

        if acima:
            # pedido para ficar logo ACIMA do lugar (ex.: o botão "Resetar tudo" / "Voltar missões"
            # clicado), com a seta apontando para ele, mesmo encostando na faixa do mapa
            for r in lado_vertical():
                if r[2] == 'cima':
                    return r

        opcoes = []
        if wh < px(160) or perto is getattr(app, 'menu_config', None):   # o menu ⚙: ao lado, sem tampar
            na_faixa = getattr(perto, 'eh_chip', False)
            for tentar in ((lado_vertical, lado_horizontal) if na_faixa else (lado_horizontal, lado_vertical)):
                opcoes += tentar()
        # lugar grande (ou sem espaço em volta): dentro dele, no alto à direita
        x = min(max(m, wx + ww - larg - m), max(m, W - larg - m))
        y = min(max(m, wy + m), max(m, H - alt - m))
        opcoes.append((x, y, 'dentro', None))
        def em_cima_do_lugar(r):
            # o balão nunca tampa o que ele aponta (ex.: os botões "Resetar tudo / Voltar missões")
            if r[2] == 'dentro' and wh >= px(160):
                return False
            x, y = r[0], r[1]
            return x < wx + ww and wx < x + larg and y < wy + wh and wy < y + alt

        for r in opcoes:
            if not cobre(r) and not em_cima_do_lugar(r):
                return r
            if r[2] in ('direita', 'esquerda'):
                # ao lado, mas descendo para logo abaixo da faixa (ex.: linha da lista de mapas:
                # fica ao lado da lista, sem tampar a foto nem os outros mapas)
                r2 = abaixo_da_faixa(r)
                if not cobre(r2) and not em_cima_do_lugar(r2):
                    return r2
        # sem lugar livre: logo abaixo do lugar (mesmo que encoste na borda da janela)
        if wh < px(160):
            x = min(max(m, cx - larg // 2), max(m, W - larg - m))
            y = min(wy + wh + g, max(m, H - alt - m))
            r = (x, y, 'baixo', min(max(x + px(18), cx), x + larg - px(18)))
            if not em_cima_do_lugar(r):
                return r
        return abaixo_da_faixa(opcoes[0])

    def _areas_protegidas(self, perto):
        """Lugares que o balão nunca cobre: a faixa do mapa (sempre a primeira da lista), os botões
        "Resetar tudo / Voltar missões" e os botões principais, a não ser que ele aponte para eles."""
        faixa = self._area_da_faixa(perto)
        if faixa is None:
            return []
        app = self.app
        areas = [faixa]
        for nome in ('cartoes_modo', 'bt_reset', 'bt_voltar'):
            w = getattr(app, nome, None)
            if w is None or perto is w or not _visivel(w) or (perto is not None and _dentro_de(perto, w)):
                continue
            try:
                areas.append((w.winfo_rootx() - app.winfo_rootx(), w.winfo_rooty() - app.winfo_rooty(),
                              w.winfo_width(), w.winfo_height()))
            except tk.TclError:
                pass
        return areas

    def _area_da_faixa(self, perto):
        """(x, y, largura, altura) da faixa do mapa, que o balão não pode cobrir."""
        app = self.app
        faixa = getattr(app, 'banner', None)
        if not _visivel(faixa) or perto is faixa:
            return None
        try:
            return (faixa.winfo_rootx() - app.winfo_rootx(), faixa.winfo_rooty() - app.winfo_rooty(),
                    faixa.winfo_width(), faixa.winfo_height())
        except tk.TclError:
            return None

    def _desenhar_seta(self, perto, x, y, larg_b, alt, lado, ponto, fundo, borda, invisivel=False):
        """Triângulo pequeno entre o balão e o lugar (outra janelinha, encostada no balão)."""
        s = px(self.SETA)
        try:
            fora = _cor_de_fundo(perto.master if perto is not None and perto.master is not None else self.app)
        except tk.TclError:
            fora = temas.cor('fundo')
        vertical = lado in ('baixo', 'cima')
        w, h = (s * 2, s + 1) if vertical else (s + 1, s * 2)
        if lado == 'baixo':            # balão embaixo do lugar: seta aponta para cima
            pts, base = (0, s + 1, s, 0, w, s + 1), (1, s, w - 1, s)
            px_, py_ = ponto - s, y - s
        elif lado == 'cima':           # balão em cima: seta aponta para baixo
            pts, base = (0, 0, s, s, w, 0), (1, 0, w - 1, 0)
            px_, py_ = ponto - s, y + alt + 1
        elif lado == 'direita':        # balão à direita: seta aponta para a esquerda
            pts, base = (s + 1, 0, 0, s, s + 1, h), (s, 1, s, h - 1)
            px_, py_ = x - s, ponto - s
        else:                          # balão à esquerda: seta aponta para a direita
            pts, base = (0, 0, s, s, 0, h), (0, 1, 0, h - 1)
            px_, py_ = x + larg_b + 1, ponto - s
        try:
            jan = tk.Toplevel(self.app)
            jan.withdraw()
            jan.overrideredirect(True)
            jan.transient(self.app)
            seta = tk.Canvas(jan, width=w, height=h, bg=fora, highlightthickness=0, bd=0)
            seta.pack()
            seta.create_polygon(*pts, fill=fundo, outline='')
            seta.create_line(*pts, fill=borda)
            seta.create_line(*base, fill=fundo)
            if invisivel:
                jan.attributes('-alpha', 0.0)
            self._colocar(jan, px_, py_)
            jan.deiconify()
        except tk.TclError:
            return
        self.seta, self.seta_jan, self.seta_xy = seta, jan, (px_, py_)

    def _brilho(self, vez, fundo, larg, alt):
        """Faixa clara que atravessa o balão dourado uma vez (por baixo do texto)."""
        cv = self.canvas
        claro = temas._misturar(fundo, '#ffffff', 0.55 if temas.atual() == 'claro' else 0.12)
        w = px(70)
        faixa = cv.create_polygon(-w, 0, 0, 0, -w * 0.4, alt, -w * 1.4, alt, fill=claro, width=0)
        cv.tag_lower(faixa)
        passos = 40
        dist = (larg + w * 2) / passos

        def andar(i=0):
            if vez != self._vez:
                return
            try:
                if i >= passos:
                    cv.delete(faixa)
                    return
                cv.move(faixa, dist, 0)
            except tk.TclError:
                return
            self.app._root().after(1100 // passos, lambda: andar(i + 1))
        self.app._root().after(120, andar)

    def _contar(self, vez):
        if vez != self._vez or self.canvas is None:
            return
        agora = time.perf_counter()
        passou = (agora - getattr(self, '_ultimo_tique', agora)) * 1000
        self._ultimo_tique = agora
        if not self.parado:
            self.restante -= min(passou, 200)
        if self.restante <= 0:
            self._terminar()
            return
        try:
            if not temas.menos_animacoes():
                larg = int(self.canvas.cget('width'))
                x0, y0, x1, y1 = self.canvas.coords(self.barra)
                self.canvas.coords(self.barra, 0, y0, larg * self.restante / self.duracao, y1)
        except tk.TclError:
            return
        self.app._root().after(self.PASSO, lambda: self._contar(vez))

    def _terminar(self):
        """Fim do balão (tempo acabou ou ✕): mostra o que estava esperando, se houver."""
        self.fechar()
        depois, self.depois = self.depois, None
        if depois is not None:
            perto = self.perto if _visivel(self.perto) else None
            self.app._root().after(400, lambda: self.app.falar(depois, perto=perto))

    def aberto(self):
        try:
            return self.canvas is not None and bool(self.canvas.winfo_exists())
        except tk.TclError:
            return False

    def fechar(self):
        """Fecha na hora para o programa (aberto() já é False) e some esmaecendo na tela."""
        self._vez += 1
        janelas = [j for j in (self.janela, self.seta_jan) if j is not None]
        self.canvas = self.seta = self.janela = self.seta_jan = None
        if not janelas:
            return
        if temas.menos_animacoes():
            return _apagar(janelas)
        try:
            raiz = self.app._root()
            inicio = time.perf_counter()
            try:
                de = float(janelas[0].attributes('-alpha'))
            except (tk.TclError, ValueError):
                de = 1.0

            def sumir():
                f = min(1.0, (time.perf_counter() - inicio) * 1000 / self.SAIDA)
                try:
                    for j in janelas:
                        j.attributes('-alpha', max(0.0, de * (1 - f) ** 1.6))
                except tk.TclError:
                    return _apagar(janelas)
                if f < 1.0:
                    raiz.after(QUADRO, sumir)
                else:
                    _apagar(janelas)
            sumir()
        except tk.TclError:
            _apagar(janelas)


def _apagar(janelas):
    for j in janelas:
        try:
            j.destroy()
        except tk.TclError:
            pass


# Chuva de corações: uma camada por vez; enquanto o mouse está no ♥, ela continua (com um limite
# de corações e brilhos ao mesmo tempo, para não pesar); tirando o mouse, os que estão caindo
# terminam e a camada some. Voltando o mouse, a chuva recomeça na hora.
_chuva = {'ativa': False, 'camada': None}
CORACOES_POR_CHUVA = 16      # corações ao mesmo tempo, no máximo
BRILHOS_POR_CHUVA = 22       # brilhos ao mesmo tempo, no máximo
QUADRO_CHUVA = 30            # ms por quadro (os passos abaixo são do tempo de 45 ms × 1,5)


def _cor_chave(fundo):
    """Cor "invisível" da camada da chuva: quase igual ao fundo da janela (o contorno suavizado
    dos corações se mistura com ela, então não aparece borda colorida)."""
    r, g, b = int(fundo[1:3], 16), int(fundo[3:5], 16), int(fundo[5:7], 16)
    b = b + 1 if b < 255 else b - 1
    return '#%02x%02x%02x' % (r, g, b)


def chover_coracoes(app, widget=None, quantos=CORACOES_POR_CHUVA, continuar=None):
    """Coraçõezinhos que caem pela janela inteira, do alto até o rodapé, com brilhinhos piscando
    (some com "Reduzir animações"). Ficam numa camada transparente por cima da janela: só os
    corações aparecem (sem quadrado de fundo) e os cliques passam direto para o app.
    `continuar()` diz se a chuva segue (padrão: o mouse está no ♥ do rodapé)."""
    import math
    import random as _r
    if temas.menos_animacoes() or _chuva['ativa']:
        return None
    if continuar is None:
        def continuar():
            return bool(getattr(app, '_no_coracao', False))
    try:
        app.update_idletasks()
        W, H = app.winfo_width(), app.winfo_height()
        x0, y0 = app.winfo_rootx(), app.winfo_rooty()
    except tk.TclError:
        return None
    if W < 50 or H < 50:
        return None
    chave = _cor_chave(temas.cor('fundo'))
    try:
        camada = tk.Toplevel(app)
        camada.withdraw()
        camada.overrideredirect(True)
        camada.configure(bg=chave)
        camada.attributes('-transparentcolor', chave)
        camada.transient(app)
        camada.geometry('%dx%d+%d+%d' % (W, H, x0, y0))
        cv = tk.Canvas(camada, width=W, height=H, bg=chave, highlightthickness=0, bd=0)
        cv.pack(fill='both', expand=True)
        camada.deiconify()
        camada.lift(app)
    except tk.TclError:
        return None
    camada.eh_chuva = True
    _chuva.update(ativa=True, camada=camada)
    raiz = app._root()
    ouro = temas.cor('aviso')
    coracoes, brilhos = [], []

    def novo_coracao(atraso=0):
        coracoes.append({
            'x': _r.randint(px(14), max(px(15), W - px(14))), 'balanco': _r.randint(px(8), px(26)),
            'fase': _r.random() * 6.28, 'k': -atraso, 'passos': _r.randint(63, 78),
            'item': cv.create_text(-50, -50, text='♥', fill=CORACAO,
                                   font=temas.fonte(_r.choice((8, 9, 10, 12, 14)))),
        })

    def novo_brilho(atraso=0):
        brilhos.append({
            'x': _r.randint(px(10), max(px(11), W - px(10))), 'y': _r.randint(px(10), max(px(11), H - px(10))),
            'k': -atraso, 'passos': _r.randint(15, 24),
            'cor': _r.choice((ouro, CORACAO, '#ffffff', ouro)), 'tam': _r.choice((7, 8, 9, 11)),
            'item': cv.create_text(-50, -50, text=_r.choice(('✦', '✧', '✦', '·')), fill=chave),
        })

    # a primeira leva sai logo (com saídas espalhadas no tempo, como antes)
    for _ in range(quantos):
        novo_coracao(_r.randint(0, 27))
    for _ in range(min(BRILHOS_POR_CHUVA, 10)):
        novo_brilho(_r.randint(0, 45))

    def fim():
        _chuva.update(ativa=False, camada=None)
        try:
            camada.destroy()
        except tk.TclError:
            pass

    def quadro():
        try:
            if not camada.winfo_exists() or not app.winfo_exists():
                return fim()
            # a camada acompanha a janela, se ela mudar de lugar
            onde = (app.winfo_rootx(), app.winfo_rooty())
            if onde != (x0, y0):
                camada.geometry('+%d+%d' % onde)
            seguir = continuar() and not temas.menos_animacoes()
            if seguir:
                if len(coracoes) < quantos and _r.random() < 0.3:
                    novo_coracao()
                if len(brilhos) < BRILHOS_POR_CHUVA and _r.random() < 0.33:
                    novo_brilho()
            for h in list(coracoes):
                h['k'] += 1
                k = h['k']
                if k < 0:
                    continue
                if k > h['passos']:
                    cv.delete(h['item'])
                    coracoes.remove(h)
                    continue
                f = k / h['passos']
                x = h['x'] + h['balanco'] * math.sin(h['fase'] + f * 7)
                y = px(4) + (H - px(12)) * f
                cv.coords(h['item'], x, y)
                if f > 0.75:     # esmaece no fim da queda
                    cv.itemconfigure(h['item'], fill=temas._misturar(CORACAO, chave, (f - 0.75) / 0.25))
            for b in list(brilhos):
                b['k'] += 1
                k = b['k']
                if k < 0:
                    continue
                if k > b['passos']:
                    cv.delete(b['item'])
                    brilhos.remove(b)
                    continue
                f = k / b['passos']
                luz = math.sin(f * math.pi)          # acende e apaga
                cv.coords(b['item'], b['x'], b['y'])
                cv.itemconfigure(b['item'], fill=temas._misturar(chave, b['cor'], luz),
                                 font=temas.fonte(max(5, int(b['tam'] * (0.6 + 0.6 * luz)))))
            if not seguir and not coracoes and not brilhos:
                return fim()
        except tk.TclError:
            return fim()
        raiz.after(QUADRO_CHUVA, quadro)

    quadro()
    return camada


def piscar(widget, cor, cor_final, widgets=(), duracao=700):
    """Fundo que acende e volta devagar (ex.: um passo que acabou de ficar pronto)."""
    if temas.menos_animacoes():
        return
    alvos = list(widgets) or [widget]
    passos = 10

    def passo(i=0):
        try:
            if not widget.winfo_exists():
                return
            tom = temas._misturar(cor, cor_final, i / passos)
            for w in alvos:
                w.configure(bg=tom)
        except tk.TclError:
            return
        if i < passos:
            widget._root().after(duracao // passos, lambda: passo(i + 1))
    passo()


def deslizar(canvas, de, para, distancia=None, duracao=240):
    """Desenho do tutorial entra deslizando (da direita ao avançar, da esquerda ao voltar).
    Pelo relógio, um quadro a cada QUADRO ms (antes eram 6 pulos de 30 ms: parecia travado)."""
    if temas.menos_animacoes() or de == para:
        return
    d = (distancia or px(36)) * (1 if para > de else -1)
    canvas.move('all', d, 0)
    feito = [0]
    vez = canvas._anim = getattr(canvas, '_anim', 0) + 1   # outra página aberta no meio: esta para
    inicio = [None]

    def passo():
        try:
            if not canvas.winfo_exists() or canvas._anim != vez:
                return
            if inicio[0] is None:          # conta a partir do 1º quadro (depois de desenhar a página)
                inicio[0] = time.perf_counter()
            f = min(1.0, (time.perf_counter() - inicio[0]) * 1000 / duracao)
            alvo = round(d * (1 - (1 - f) ** 3))        # desacelera suave no fim
            if alvo != feito[0]:
                canvas.move('all', -(alvo - feito[0]), 0)
                feito[0] = alvo
        except tk.TclError:
            return
        if f < 1.0:
            canvas._root().after(QUADRO, passo)
    canvas._root().after_idle(passo)


def animar_entrada(janela, duracao=180):
    """A janela aparece com um esmaecer rápido (some com "Reduzir animações")."""
    if temas.menos_animacoes():
        return
    try:
        janela.attributes('-alpha', 0.0)
    except tk.TclError:
        return
    inicio = time.perf_counter()

    def passo():
        try:
            if not janela.winfo_exists():
                return
            f = min(1.0, (time.perf_counter() - inicio) * 1000 / duracao)
            janela.attributes('-alpha', 1 - (1 - f) ** 2)
        except tk.TclError:
            return
        if f < 1.0:
            janela._root().after(QUADRO, passo)
    # Os passos ficam na janela principal: se fossem desta janela e ela fechasse no meio, o Tkinter
    # apagaria o comando ainda agendado e o nome podia ser reaproveitado por outro clique.
    passo()


def _circulo_cheio(tam, cor, fundo):
    p = comp.Pintura(tam, tam, fundo)
    p.circulo(tam / 2, tam / 2, tam / 2 - 0.5, cor)
    return p


def _modal(janela):
    """Prende o foco nesta janela (se outra janela já tiver o foco preso, segue sem prender)."""
    try:
        janela.grab_set()
    except tk.TclError:
        pass


def _area_de_trabalho():
    """(x, y, largura, altura) da tela sem a barra de tarefas (monitor principal)."""
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):   # SPI_GETWORKAREA
            return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception:
        pass
    return None


def _no_centro_da_tela(janela, larg, alt):
    """Geometria 'LxA+X+Y' que põe a janela no meio da tela (fora da barra de tarefas)."""
    area = _area_de_trabalho()
    if area is None:
        area = (0, 0, janela.winfo_screenwidth(), janela.winfo_screenheight())
    ax, ay, aw, ah = area
    larg, alt = int(min(larg, aw)), int(min(alt, ah))
    # a barra de título fica fora da altura pedida (~31 px a 100%): desconta para centralizar de verdade
    titulo = px(31)
    borda = px(7)        # borda invisível do Windows 11 (a posição pedida é a da moldura de fora)
    x = ax + max(0, (aw - larg) // 2) - borda
    y = ay + max(0, (ah - alt - titulo) // 2)
    return f'{larg}x{alt}+{x}+{y}'


def _bordas(janela):
    """(esquerda, topo) da moldura do Windows: distância entre o canto da janela e o conteúdo."""
    try:
        dx = janela.winfo_rootx() - janela.winfo_x()
        dy = janela.winfo_rooty() - janela.winfo_y()
        if 0 <= dx <= px(20) and px(10) <= dy <= px(60):
            return dx, dy
    except tk.TclError:
        pass
    return px(8), px(31)


def _centralizar(janela, pai):
    """Põe a janela bem no meio da janela de trás (contando a barra de título das duas)."""
    try:
        janela.update_idletasks()
        # escondida, o Tk responde um tamanho falso (200x200): usa o tamanho pedido ou o do conteúdo
        if janela.winfo_ismapped():
            w, h = janela.winfo_width(), janela.winfo_height()
        elif getattr(janela, '_tamanho_pedido', None):
            w, h = janela._tamanho_pedido
        else:
            w, h = janela.winfo_reqwidth(), janela.winfo_reqheight()
        topo = pai.winfo_toplevel()
        bx, by = _bordas(topo)                 # a moldura desta janela é igual à da principal
        # centro VISUAL da janela de trás (barra de título + conteúdo)
        cx = topo.winfo_rootx() + topo.winfo_width() // 2
        cy = topo.winfo_rooty() + (topo.winfo_height() - by) // 2
        # a janela nova (barra de título + conteúdo) fica com o meio nesse centro
        x = cx - w // 2 - bx
        y = cy - (h + by) // 2
        area = _area_de_trabalho()
        if area is not None:                   # nunca para fora da tela
            ax, ay, aw, ah = area
            x = min(max(x, ax), ax + aw - w - 2 * bx)
            y = min(max(y, ay), ay + ah - h - by - bx)
        janela.geometry(f'+{int(x)}+{int(y)}')
        janela._posicionada = True
    except tk.TclError:
        pass


def desenhar_xicara(widget, fundo):
    """Xícara de café com coração e fumacinha (imagem da janela "Apoiar")."""
    c = temas.CORES[temas.atual()]
    w, h = px(150), px(118)

    def fazer():
        p = comp.Pintura(w, h, fundo)
        s = temas.ESCALA
        # fumaça
        for dx in (-14, 0, 14):
            x = w / 2 + dx * s - 6 * s
            p.linha([(x, 30 * s), (x - 4 * s, 22 * s), (x + 1 * s, 14 * s), (x - 3 * s, 6 * s)], 2.4 * s,
                    c['quente_borda'])
        # pires
        p.elipse(w / 2 - 6 * s, 104 * s, 58 * s, 9 * s, c['quente_borda'])
        p.elipse(w / 2 - 6 * s, 102 * s, 50 * s, 6 * s, c['quente_suave'])
        # alça
        p.circulo(w / 2 + 38 * s, 62 * s, 15 * s, c['quente'])
        p.circulo(w / 2 + 38 * s, 62 * s, 8 * s, fundo)
        # corpo da xícara
        p.ret(w / 2 - 46 * s, 38 * s, w / 2 + 34 * s, 98 * s, 18 * s, c['quente'])
        p.ret(w / 2 - 46 * s, 38 * s, w / 2 + 34 * s, 50 * s, 4 * s, c['quente'])
        # coração
        p.coracao(w / 2 - 6 * s, 64 * s, 26 * s, '#ffffff')
        return p
    return comp.guardar_imagem(widget, ('xicara', fundo, w, h), fazer)


class JanelaSobre(Janela):
    """ⓘ Sobre: versão, links, créditos, aviso de projeto de fã e as pastas do programa."""

    def __init__(self, app, parent=None):
        if any(isinstance(w, JanelaSobre) for w in app.winfo_children()):
            return
        super().__init__(app, t('bt_sobre'), parent=parent)
        corpo = ttk.Frame(self, padding=(px(30), px(22), px(30), px(20)))
        corpo.pack(fill='both', expand=True)
        topo = ttk.Frame(corpo)
        topo.pack(fill='x')
        self.logo = app._imagem_do_icone(px(44))
        if self.logo is not None:
            tk.Label(topo, image=self.logo, bg=temas.cor('fundo'), bd=0).pack(side='left', padx=(0, px(14)))
        nomes = ttk.Frame(topo)
        nomes.pack(side='left', fill='x')
        rotulo(nomes, t('cabecalho'), negrito=True, tamanho=14).pack(anchor='w')
        rotulo(nomes, t('subtitulo'), 'fraco', 9, wraplength=px(340), justify='left').pack(anchor='w')
        rotulo(nomes, t('sobre_versao', versao=VERSAO), 'fraco', 9).pack(anchor='w')
        rotulo(corpo, t('sobre_desc'), 'texto', 10, wraplength=px(420), justify='left').pack(
            anchor='w', pady=(px(14), px(8)))
        links = ttk.Frame(corpo)
        links.pack(anchor='w')
        itens = []
        if LINK_GITHUB:
            itens += [('GitHub', lambda: abrir_link(LINK_GITHUB)),
                      (t('sobre_reportar'), lambda: (self.destroy(), JanelaSugestao(app)))]
        if LINK_YOUTUBE:
            itens.append((t('link_youtube'), lambda: abrir_link(LINK_YOUTUBE)))
        itens.append((t('pilula_apoiar'), lambda: (self.destroy(), JanelaApoio(app))))
        for i, (texto, cmd) in enumerate(itens):
            comp.Link(links, texto, cmd, forte=True, tamanho=9).pack(side='left', padx=(0 if i == 0 else px(14), 0))
        for titulo, texto in ((t('sobre_creditos'), t('sobre_creditos_txt')), (t('sobre_aviso'), t('sobre_aviso_txt'))):
            rotulo(corpo, titulo.upper(), 'fraco', 8, negrito=True).pack(anchor='w', pady=(px(14), px(2)))
            rotulo(corpo, texto, 'fraco', 9, wraplength=px(420), justify='left').pack(anchor='w')
        rotulo(corpo, t('sobre_pastas').upper(), 'fraco', 8, negrito=True).pack(anchor='w', pady=(px(14), px(4)))
        pastas = ttk.Frame(corpo)
        pastas.pack(anchor='w')
        for i, (texto, cmd) in enumerate(((t('bt_pasta_backups'), app.abrir_pasta_backups),
                                          (t('bt_pasta_config'), lambda: abrir_pasta(idiomas.pasta_config())),
                                          (t('bt_pasta_logs'), app.abrir_logs))):
            ttk.Button(pastas, text=texto, command=cmd).pack(side='left', padx=(0, px(8)))
        ttk.Button(corpo, text=t('bt_fechar'), style='Primario.TButton', command=self.destroy).pack(
            anchor='e', pady=(px(18), 0))
        self.bind('<Escape>', lambda e: self.destroy())


def limpar_cache():
    """Apaga o cache: nomes das missões lidos do jogo, pasta do jogo achada, última consulta de versão
    nova e as pastas de save achadas sozinhas (são achadas de novo). Não mexe em saves, backups,
    preferências, logs nem nas pastas escolhidas à mão."""
    try:
        os.remove(os.path.join(idiomas.pasta_config(), jogo.CACHE))
    except OSError:
        pass
    cfg = idiomas.ler_config()
    locais = cfg.get('locais_saves')
    manuais = [l for l in locais if isinstance(l, dict) and l.get('origem') == 'manual'] \
        if isinstance(locais, list) else []
    idiomas.apagar_config('pasta_jogo', 'atualizacao_consultada_em', 'atualizacao_tag', 'atualizacao_link',
                          *PRIMEIRA_VEZ)
    idiomas.salvar_config(locais_saves=manuais)


# O que faz o programa achar que é a primeira vez (apagado pelo Limpar cache): tutoriais vistos,
# backup de todos oferecido, contadores de aberturas/fechamentos e o baralho de mensagens.
# A coleção de achados raros, a zoeira ligada/desligada e o rascunho da sugestão ficam.
PRIMEIRA_VEZ = ('aberturas', 'backup_todos_oferecido', 'baralhos', 'canal_vezes', 'fechamentos',
                'ultima_abertura', 'ultima_versao', 'atualizacao_ignorada', 'aviso_visto', 'intro_vista',
                'visto_intro_1_0', 'visto_modos_1_0', 'visto_desfazer_1_0')


class JanelaLimparCache(Janela):
    """⚙ > Limpar cache: explica o que é apagado (e o que não é) antes de limpar."""

    def __init__(self, app):
        super().__init__(app, t('cache_titulo'))
        corpo = ttk.Frame(self, padding=(px(28), px(22), px(28), px(20)))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, '🧹  ' + t('cache_titulo').upper(), negrito=True, tamanho=13).pack(anchor='w')
        rotulo(corpo, t('cache_intro'), 'fraco', 10, wraplength=px(460), justify='left').pack(
            anchor='w', pady=(px(6), px(10)))
        for titulo, chave, icone, simbolo in ((t('cache_apaga'), 'cache_apaga_txt', 'espera', '–'),
                                              (t('cache_nao_apaga'), 'cache_nao_apaga_txt', 'feito', '!')):
            rotulo(corpo, titulo.upper(), 'fraco', 8, negrito=True).pack(anchor='w', pady=(px(8), px(4)))
            for linha in t(chave).split('\n'):
                _linha_com_icone(corpo, icone, linha, simbolo=simbolo)
        rotulo(corpo, t('cache_quando'), 'fraquinho', 9, wraplength=px(460), justify='left').pack(
            anchor='w', pady=(px(10), 0))
        if app.reiniciar_ao_limpar_cache:
            rotulo(corpo, t('cache_reinicia'), 'fraco', 9, negrito=True, wraplength=px(460), justify='left').pack(
                anchor='w', pady=(px(6), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(18), 0))
        self.bt_limpar = ttk.Button(bts, text=t('cache_bt_limpar'), style='Primario.TButton', command=self.limpar)
        self.bt_limpar.pack(side='right')
        ttk.Button(bts, text=t('bt_cancelar'), command=self.destroy).pack(side='right', padx=(0, px(10)))
        self.bind('<Escape>', lambda e: self.destroy())
        _centralizar(self, app)

    def limpar(self):
        app = self.app
        self.destroy()
        if app.reiniciar_ao_limpar_cache:
            app.limpar_cache_e_reiniciar()
            return
        app.limpar_cache()
        messagebox.showinfo(TITULO, t('cache_pronto'), parent=app)


class JanelaHistorico(Janela):
    """🕘 Histórico: o que o programa já fez neste save (do mais novo para o mais antigo)."""

    ICONES = {'reset': '↻', 'voltar': '⏪', 'restaurar_missoes': '↩', 'backup_save': '💾', 'restaurar_save': '↩'}
    CORES = {'reset': 'destaque', 'voltar': 'voltar', 'restaurar_missoes': 'fraco', 'backup_save': 'destaque',
             'restaurar_save': 'fraco'}

    def __init__(self, app, save):
        super().__init__(app, t('hist_titulo'), redimensionar=True)
        self.geometry(f'{px(620)}x{px(540)}')
        self.minsize(px(480), px(360))
        self.itens, self.dos_backups = core.ler_historico(save, app.raiz)
        corpo = ttk.Frame(self, padding=(px(26), px(20), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, t('hist_titulo').upper(), negrito=True, tamanho=13).pack(anchor='w')
        rotulo(corpo, app.zoeira.texto('K08') or '', 'fraco', 9).pack(anchor='w')
        plat = save.plataforma if save.plataforma in ('Steam', 'Epic') else t('plat_outra')
        rotulo(corpo, f"{plat}  ·  {t('cartao_conta', id=id_curto(save.id))}", 'fraco', 9).pack(
            anchor='w', pady=(px(2), px(10)))
        rodape = ttk.Frame(corpo)
        rodape.pack(side='bottom', fill='x', pady=(px(12), 0))
        ttk.Button(rodape, text=t('bt_fechar'), style='Primario.TButton', command=self.destroy).pack(side='right')
        if self.dos_backups:
            rotulo(rodape, t('hist_dos_backups'), 'fraquinho', 8, wraplength=px(400), justify='left').pack(
                side='left', fill='x')
        sup = temas.cor('sup')
        area = comp.AreaRolavel(corpo, largura=None, fundo=sup, margem=0)
        area.pack(fill='both', expand=True)
        self.linhas = []
        if not self.itens:
            rotulo(area.dentro, t('hist_vazio'), 'fraco', 10, fundo=sup, wraplength=px(500), justify='left').pack(
                anchor='w', padx=px(14), pady=px(14))
        dia_anterior = None
        for item in self.itens:
            try:
                quando = datetime.datetime.fromisoformat(item['quando'])
            except ValueError:
                continue
            if quando.date() != dia_anterior:
                dia_anterior = quando.date()
                rotulo(area.dentro, idiomas.data(quando).upper(), 'fraco', 8, negrito=True, fundo=sup).pack(
                    anchor='w', padx=px(14), pady=(px(12), px(2)))
            linha = tk.Frame(area.dentro, bg=sup)
            linha.pack(fill='x', padx=px(14), pady=px(3))
            rotulo(linha, f'{quando:%H:%M}', 'fraquinho', 9, fundo=sup, width=6, anchor='w').pack(side='left')
            acao = item.get('acao')
            rotulo(linha, self.ICONES.get(acao, '•'), self.CORES.get(acao, 'fraco'), 11, fundo=sup, width=2).pack(
                side='left', padx=(0, px(6)))
            texto = core.texto_do_historico(item)
            rotulo(linha, texto, 'texto', 10, fundo=sup, anchor='w', justify='left', wraplength=px(460)).pack(
                side='left', fill='x')
            self.linhas.append(texto)
        self.bind('<Escape>', lambda e: self.destroy())


def abrir_pasta(pasta):
    try:
        os.makedirs(pasta, exist_ok=True)
        os.startfile(pasta)
    except OSError:
        pass


# Hall da fama (♥ do rodapé): nome, mensagem (código em mensagens.py) e canal do YouTube
HALL = (('Senhora Valente', 'O03', 'https://www.youtube.com/@SenhoraValente'),
        ('Fagasoma', 'O04', ''),
        ('Zanella', 'O05', ''),
        ('FalaQuenga', 'O06', ''),
        ('Solo Sentado', 'O07', 'https://www.youtube.com/@SoloSentado'),
        ('Tilim', 'O08', 'https://www.youtube.com/@tilim061'))
HALL_CANAL = (('Criskse', 'O09', 'https://www.youtube.com/@CrisKSE'),)


def mensagem_fixa(codigo, **campos):
    """Texto de mensagens.py que aparece sempre (Hall da fama), mesmo com a zoeira desligada."""
    import mensagens
    return mensagens.texto(codigo, idiomas.atual(), True, **campos)


def _notas_legiveis(texto):
    """Notas da Release (Markdown do GitHub) em texto simples para a janela."""
    import re
    linhas = []
    for linha in (texto or '').replace('\r', '').split('\n'):
        linha = re.sub(r'^#{1,6}\s*', '', linha)
        linha = re.sub(r'^\s*[-*]\s+', '•  ', linha)
        linha = linha.replace('**', '').replace('__', '').replace('`', '')
        linha = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', linha)
        linhas.append(linha)
    return '\n'.join(linhas).strip()


class JanelaAtualizacao(Janela):
    """Versão nova: notas da Release e "Atualizar agora" / "Manter esta versão".
    Atualizar troca o .exe no mesmo lugar e abre de novo (veja atualizacao.py)."""

    def __init__(self, app, novidade):
        super().__init__(app, t('atu_titulo'))
        self.novidade = novidade
        self.trabalho = None
        self.protocol('WM_DELETE_WINDOW', self.manter)
        self.corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        self.corpo.pack(fill='both', expand=True)
        self._tela_notas()
        _centralizar(self, app)

    def _limpar(self):
        for w in self.corpo.winfo_children():
            w.destroy()

    def _tela_notas(self):
        c = temas.CORES[temas.atual()]
        corpo, nova, app = self.corpo, self.novidade, self.app
        rotulo(corpo, t('atu_titulo').upper(), 'destaque', 14, negrito=True).pack(anchor='w')
        self.frase = app.zoeira.texto('M01', versao=nova.tag)
        rotulo(corpo, self.frase, negrito=True, tamanho=11, wraplength=px(500), justify='left').pack(
            anchor='w', pady=(px(8), px(10)))
        rotulo(corpo, t('atu_o_que_mudou').upper(), 'fraco', 8, negrito=True).pack(anchor='w', pady=(0, px(4)))
        notas = _notas_legiveis(nova.notas) or t('atu_sem_notas')
        self.notas = notas
        caixa = tk.Text(corpo, wrap='word', height=min(12, max(4, notas.count('\n') + 2)), width=62,
                        relief='flat', borderwidth=0, padx=px(12), pady=px(10), font=temas.fonte(10),
                        bg=c['sup'], fg=c['texto'], highlightthickness=1, highlightbackground=c['borda'])
        caixa.insert('1.0', notas)
        caixa.config(state='disabled')
        caixa.pack(fill='both', expand=True)
        rotulo(corpo, app.zoeira.texto('M02'), 'fraco', 10, wraplength=px(500), justify='left').pack(
            anchor='w', pady=(px(12), px(2)))
        self.sozinho = atualizacao.pode_atualizar_sozinho(nova)
        rotulo(corpo, t('atu_seguro') if self.sozinho else t('atu_manual'), 'fraquinho', 9,
               wraplength=px(500), justify='left').pack(anchor='w')
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(16), 0))
        comp.Link(bts, t('atu_ver_github'), lambda: abrir_link(nova.link), tamanho=9).pack(side='left')
        self.bt_atualizar = ttk.Button(bts, text=t('bt_atualizar_agora') if self.sozinho
                                       else t('bt_abrir_pagina_baixar'), style='Primario.TButton',
                                       command=self.atualizar)
        self.bt_atualizar.pack(side='right')
        self.bt_manter = ttk.Button(bts, text=t('bt_manter_versao'), command=self.manter)
        self.bt_manter.pack(side='right', padx=(0, px(10)))
        self.bind('<Escape>', lambda e: self.manter())
        self.bt_atualizar.focus_set()

    def manter(self):
        if self.trabalho is not None and not self.trabalho.pronto:
            return            # baixando: espera terminar
        app = self.app
        self.destroy()
        if self.trabalho is None:
            app.falar(app.zoeira.fala('M03'), perto=app.faixa_update)

    def atualizar(self):
        if not self.sozinho:
            abrir_link(self.novidade.link)
            self.destroy()
            return
        registro.log(f'Atualizando para {self.novidade.tag}: {self.novidade.zip}')
        self._limpar()
        corpo = self.corpo
        rotulo(corpo, t('atu_titulo_baixando').upper(), 'destaque', 14, negrito=True).pack(anchor='w')
        rotulo(corpo, self.app.zoeira.texto('M04'), tamanho=11, wraplength=px(500), justify='left').pack(
            anchor='w', pady=(px(8), px(12)))
        self.barra = ttk.Progressbar(corpo, length=px(460), mode='determinate', maximum=1000)
        self.barra.pack(fill='x')
        self.situacao = rotulo(corpo, '', 'fraquinho', 9)
        self.situacao.pack(anchor='w', pady=(px(6), 0))
        self.trabalho = atualizacao.Atualizando(self.novidade)
        self._acompanhar()

    def _acompanhar(self):
        tr = self.trabalho
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        mb = lambda b: f'{b / 1048576:.1f}'.replace('.', ',' if idiomas.atual() != 'en' else '.')
        if not tr.pronto:
            if tr.total:
                self.barra.config(value=1000 * tr.feito / tr.total)
                texto = t('atu_baixando', feito=mb(tr.feito), total=mb(tr.total))
                if tr.feito >= tr.total:
                    texto = t('atu_conferindo')
            else:
                texto = t('atu_baixando_sem_total', feito=mb(tr.feito))
            self.situacao.config(text=texto)
            self._root().after(150, self._acompanhar)
            return
        if tr.erro is not None:
            registro.log_erro('Atualização automática falhou', tr.erro)
            self._falhou()
            return
        self.barra.config(value=1000)
        self.situacao.config(text=self.app.zoeira.texto('M06'))
        self._root().after(1500, self._reabrir)

    def _falhou(self):
        self._limpar()
        corpo = self.corpo
        rotulo(corpo, t('atu_titulo').upper(), 'aviso', 14, negrito=True).pack(anchor='w')
        self.texto_falha = self.app.zoeira.texto('M07')
        rotulo(corpo, self.texto_falha, tamanho=10, wraplength=px(500), justify='left').pack(
            anchor='w', pady=(px(8), px(14)))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x')
        ttk.Button(bts, text=t('bt_abrir_pagina_baixar'), style='Primario.TButton',
                   command=lambda: (abrir_link(self.novidade.link), self.destroy())).pack(side='right')
        ttk.Button(bts, text=t('bt_fechar'), command=self.destroy).pack(side='right', padx=(0, px(10)))

    def _reabrir(self):
        try:
            atualizacao.reabrir(self.trabalho.programa)
        except Exception as e:
            registro.log_erro('Não consegui abrir a versão nova', e)
            self._falhou()
            return
        registro.log('Versão nova aberta; fechando esta.')
        self.app.destroy()


class JanelaSugestao(Janela):
    """💬 Enviar sugestão (e "Enviar este erro", já com os detalhes do erro).
    Vai por um Formulário Google (envio.py). O log só vai com a caixinha marcada."""

    TIPOS = ('ideia', 'erro', 'elogio', 'outro')

    def __init__(self, app, tipo='ideia', detalhes=None, parent=None):
        super().__init__(app, t('sug_titulo'), parent=parent)
        c = temas.CORES[temas.atual()]
        self.detalhes = detalhes
        self.envio = None
        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, t('sug_titulo').upper(), 'destaque', 14, negrito=True).pack(anchor='w')
        rotulo(corpo, t('sug_sub'), 'fraco', 10, wraplength=px(480), justify='left').pack(anchor='w', pady=(px(4), px(12)))
        chips = ttk.Frame(corpo)
        chips.pack(anchor='w')
        self.chips = {}
        for k in self.TIPOS:
            ch = tk.Label(chips, text=t('sug_' + k), font=temas.fonte(10, 'bold'), bd=0, padx=px(12), pady=px(4),
                          cursor='hand2', highlightthickness=1)
            ch.pack(side='left', padx=(0, px(8)))
            ch.bind('<Button-1>', lambda e, k=k: self.escolher(k))
            self.chips[k] = ch
        self.escolher(tipo if tipo in self.TIPOS else 'ideia')
        rascunho = idiomas.ler_config().get('sugestao_rascunho') or {}
        self.texto = tk.Text(corpo, wrap='word', height=6, width=58, relief='flat', borderwidth=0, padx=px(10),
                             pady=px(8), font=temas.fonte(10), bg=c['sup'], fg=c['texto'], insertbackground=c['texto'],
                             highlightthickness=1, highlightbackground=c['borda'], highlightcolor=c['destaque'])
        self.texto.pack(fill='both', expand=True, pady=(px(12), 0))
        self._dica_vazia = True
        if rascunho.get('texto') and not detalhes:
            self.texto.insert('1.0', rascunho['texto'])
            self._dica_vazia = False
        else:
            self.texto.insert('1.0', t('sug_placeholder'))
            self.texto.config(fg=c['fraquinho'])
        self.texto.bind('<KeyPress>', self._tirar_dica, add='+')    # a dica some ao digitar ou clicar
        self.texto.bind('<Button-1>', self._tirar_dica, add='+')
        if self._dica_vazia:
            self.texto.mark_set('insert', '1.0')
        if detalhes:
            rotulo(corpo, t('sug_detalhes_erro'), 'fraco', 9).pack(anchor='w', pady=(px(10), px(3)))
            caixa = tk.Text(corpo, wrap='word', height=5, width=58, relief='flat', borderwidth=0, padx=px(10),
                            pady=px(6), font=temas.fonte(8), bg=c['fundo'], fg=c['fraco'],
                            highlightthickness=1, highlightbackground=c['borda'])
            caixa.insert('1.0', detalhes)
            caixa.config(state='disabled')
            caixa.pack(fill='x')
        rotulo(corpo, t('sug_contato'), 'fraco', 9, wraplength=px(480), justify='left').pack(
            anchor='w', pady=(px(10), px(3)))
        self.contato = ttk.Entry(corpo, width=50)
        self.contato.pack(fill='x')
        if rascunho.get('contato'):
            self.contato.insert(0, rascunho['contato'])
        self.com_log = tk.BooleanVar(value=False)
        ttk.Checkbutton(corpo, text=t('sug_log'), variable=self.com_log).pack(anchor='w', pady=(px(10), 0))
        self.aviso = rotulo(corpo, '', 'aviso', 9, wraplength=px(480), justify='left')
        self.aviso.pack(anchor='w', pady=(px(6), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(10), 0))
        self.bt_enviar = ttk.Button(bts, text=t('bt_enviar'), style='Primario.TButton', command=self.enviar)
        self.bt_enviar.pack(side='right')
        ttk.Button(bts, text=t('bt_cancelar'), command=self.destroy).pack(side='right', padx=(0, px(10)))
        self.bind('<Escape>', lambda e: self.destroy())
        _centralizar(self, parent or app)
        self.texto.focus_set()

    def escolher(self, tipo):
        c = temas.CORES[temas.atual()]
        self.tipo = tipo
        for k, ch in self.chips.items():
            ligado = k == tipo
            ch.config(bg=c['destaque_suave'] if ligado else c['fundo'], fg=c['destaque'] if ligado else c['texto'],
                      highlightbackground=c['destaque'] if ligado else c['borda'])

    def _tirar_dica(self, _=None):
        if self._dica_vazia:
            self.texto.delete('1.0', 'end')
            self.texto.config(fg=temas.cor('texto'))
            self._dica_vazia = False

    def escrito(self):
        return '' if self._dica_vazia else self.texto.get('1.0', 'end').strip()

    def _conteudo(self):
        texto = self.escrito()
        if self.detalhes:
            texto = (texto + '\n\n' if texto else '') + '----- erro -----\n' + self.detalhes
        return texto

    def enviar(self):
        if not self.escrito() and not self.detalhes:
            self.aviso.config(text=t('sug_vazio'))
            return
        tipo, texto, contato = self.tipo, self._conteudo(), self.contato.get().strip()
        log = registro.conteudo_atual(limite=envio.LIMITE_LOG) if self.com_log.get() else ''
        if not envio.ligado():
            self.clipboard_clear()
            self.clipboard_append(registro.mascarar(texto + ('\n\n----- log -----\n' + log if log else '')))
            messagebox.showinfo(TITULO, t('sug_github'), parent=self)
            abrir_link(LINK_GITHUB + '/issues/new')
            self.destroy()
            return
        self.bt_enviar.config(state='disabled')
        self.aviso.config(text=t('sug_enviando'))
        self.envio = envio.Envio(tipo, texto, contato, VERSAO, log)
        self._esperar(texto, contato)

    def _esperar(self, texto, contato, vezes=200):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        if not self.envio.pronto and vezes > 0:
            self._root().after(150, lambda: self._esperar(texto, contato, vezes - 1))
            return
        if self.envio.pronto and self.envio.erro is None:
            idiomas.apagar_config('sugestao_rascunho')
            app = self.app
            self.destroy()
            app.falar(app.zoeira.fala('S01'), perto=app.link_sugestao)
            return
        registro.log(f'Sugestão não enviada: {self.envio.erro!r}', 'AVISO')
        if not self.detalhes:
            idiomas.salvar_config(sugestao_rascunho={'texto': self.escrito(), 'contato': contato})
        self.bt_enviar.config(state='normal')
        self.aviso.config(text=self.app.zoeira.texto('S02'))


class JanelaDev(Janela):
    """Modo dev (escondido): avançar missões da história. Só para testes; textos só em português,
    de propósito (nada nos textos do app fala deste modo)."""

    def __init__(self, app):
        super().__init__(app, 'Modo dev')
        self.protocol('WM_DELETE_WINDOW', self.destroy)
        c = temas.CORES[temas.atual()]
        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        rotulo(corpo, 'MODO DEV · AVANÇAR MISSÕES', 'voltar' if 'voltar' in c else 'aviso', 14, negrito=True).pack(anchor='w')
        rotulo(corpo, 'Só para testes. Conclui as próximas missões da história do mapa, sem dar recompensas '
                      '(dinheiro, XP, itens). Antes faz backup das missões: dá para desfazer em "Restaurar missões". '
                      'Depois, abra o jogo e entre no mapa.', 'fraco', 9, wraplength=px(480),
               justify='left').pack(anchor='w', pady=(px(6), px(12)))
        linha = ttk.Frame(corpo)
        linha.pack(fill='x')
        rotulo(linha, 'Mapa', 'fraco', 9).pack(side='left')
        self.mapas = []
        for k in sorted(app.mapas):
            falta = avancar.maximo(app.dados_save, k) if app.dados_save is not None else 0
            if falta > 0:
                self.mapas.append((k, falta))
        nomes = [f'{core.nome_do_mapa(k)} (faltam {f})' for k, f in self.mapas]
        self.combo = ttk.Combobox(linha, values=nomes, state='readonly', width=40)
        self.combo.pack(side='left', padx=(px(8), px(16)))
        self.combo.bind('<<ComboboxSelected>>', lambda e: self.atualizar())
        rotulo(linha, 'Quantas', 'fraco', 9).pack(side='left')
        self.n = tk.IntVar(value=1)
        self.spin = ttk.Spinbox(linha, from_=1, to=1, textvariable=self.n, width=4, command=self.atualizar)
        self.spin.pack(side='left', padx=(px(8), 0))
        self.spin.bind('<KeyRelease>', lambda e: self.atualizar())
        rotulo(corpo, 'O QUE VAI SER CONCLUÍDO', 'fraco', 8, negrito=True).pack(anchor='w', pady=(px(14), px(4)))
        self.lista = rotulo(corpo, '', tamanho=10, wraplength=px(480), justify='left')
        self.lista.pack(anchor='w', fill='x')
        self.aviso = rotulo(corpo, '', 'fraquinho', 9, wraplength=px(480), justify='left')
        self.aviso.pack(anchor='w', pady=(px(8), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(16), 0))
        self.bt_avancar = ttk.Button(bts, text='Avançar', style='Primario.TButton', command=self.avancar)
        self.bt_avancar.pack(side='right')
        ttk.Button(bts, text=t('bt_fechar'), command=self.destroy).pack(side='right', padx=(0, px(10)))
        self.bind('<Escape>', lambda e: self.destroy())
        if self.mapas:
            ini = [i for i, (k, _) in enumerate(self.mapas) if k == app.foco]
            self.combo.current(ini[0] if ini else 0)
        self.atualizar()
        _centralizar(self, app)

    def escolhido(self):
        i = self.combo.current()
        return self.mapas[i] if 0 <= i < len(self.mapas) else (None, 0)

    def quantas(self):
        chave, falta = self.escolhido()
        try:
            n = int(self.n.get())
        except (tk.TclError, ValueError):
            n = 1
        return max(1, min(n, falta or 1))

    def atualizar(self):
        chave, falta = self.escolhido()
        if chave is None:
            self.lista.config(text='Nenhum mapa com história por fazer neste save.')
            self.bt_avancar.state(['disabled'])
            return
        self.spin.config(to=falta)
        n = self.quantas()
        save_obj = self.app.dados_save
        plano = voltar.planejar(save_obj, chave)
        historia = avancar.historia_que_avanca(save_obj, chave, n)
        ids = avancar.alvos(save_obj, chave, n)
        sem_modelo = [i for i in ids if str(i) not in avancar.modelos().get(str(chave), {})]
        linhas = [f'{plano.posicao(m)}. {self.app.nome_missao(plano, m)}' for m in historia]
        invisiveis = len(ids) - len([m for m in historia if m.id in ids])
        self.lista.config(text='\n'.join(linhas) or '-')
        extra = []
        if invisiveis > 0:
            extra.append(f'+ {invisiveis} gatilho(s) invisível(is) do jogo.')
        if sem_modelo:
            extra.append(f'{len(sem_modelo)} sem modelo de missão concluída: usa o padrão (menos testado).')
        self.aviso.config(text='  '.join(extra))
        self.bt_avancar.state(['!disabled'])

    def avancar(self):
        chave, _ = self.escolhido()
        if chave is None:
            return
        n = self.quantas()
        if not messagebox.askyesno(TITULO, f'Concluir {n} missão(ões) da história em {core.nome_do_mapa(chave)}?\n\n'
                                           'Antes eu faço backup das missões.', parent=self):
            return
        if self.app.avancar_missoes(chave, n, parent=self):
            self.destroy()
            messagebox.showinfo(TITULO, f'Pronto! {n} missão(ões) concluída(s) em {core.nome_do_mapa(chave)}.\n\n'
                                        + texto_abrir_jogo(self.app))


class JanelaHall(Janela):
    """♥ Hall da fama: quem ajudou a criar e testar, cada um com a sua fala embaixo do nome."""

    def __init__(self, app):
        super().__init__(app, mensagem_fixa('O01'))
        self.protocol('WM_DELETE_WINDOW', self.destroy)
        c = temas.CORES[temas.atual()]
        corpo = ttk.Frame(self, padding=(px(26), px(22), px(26), px(18)))
        corpo.pack(fill='both', expand=True)
        cab = ttk.Frame(corpo)
        cab.pack(fill='x')
        rotulo(cab, '♥', tamanho=18, cursor='heart').pack(side='left', padx=(0, px(10)))
        cab.winfo_children()[0].config(fg=CORACAO)
        textos = ttk.Frame(cab)
        textos.pack(side='left', fill='x')
        rotulo(textos, mensagem_fixa('O01').upper(), negrito=True, tamanho=14).pack(anchor='w')
        rotulo(textos, mensagem_fixa('O02'), 'fraco', 9, wraplength=px(640), justify='left').pack(anchor='w')
        self.falas = {}
        self.aberta = None
        self.linhas = {}
        for titulo, pessoas in ((t('hall_criacao'), HALL), (t('hall_canal'), HALL_CANAL)):
            rotulo(corpo, titulo.upper(), 'fraco', 8, negrito=True).pack(anchor='w', pady=(px(14), px(4)))
            grade = ttk.Frame(corpo)          # duas colunas: a janela não fica comprida demais
            grade.pack(fill='x')
            grade.columnconfigure((0, 1), weight=1, uniform='hall')
            for i, (nome, codigo, canal) in enumerate(pessoas):
                bloco = self._pessoa(grade, c, nome, codigo, canal)
                bloco.grid(row=i // 2, column=i % 2, sticky='new', padx=(0 if i % 2 == 0 else px(5),
                                                                        px(5) if i % 2 == 0 else 0))
        self._achados(corpo, c)
        rotulo(corpo, mensagem_fixa('O10'), 'fraquinho', 9, wraplength=px(700), justify='left').pack(
            anchor='w', pady=(px(14), 0))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(16), 0))
        ttk.Button(bts, text=t('hall_fechar'), style='Primario.TButton', command=self.destroy).pack(side='right')
        self.bind('<Escape>', lambda e: self.destroy())
        _centralizar(self, app)

    def _pessoa(self, pai, c, nome, codigo, canal):
        sup = c['sup']
        bloco = ttk.Frame(pai)
        linha = tk.Frame(bloco, bg=sup, highlightbackground=c['borda'], highlightthickness=1, cursor='hand2')
        linha.pack(fill='x')
        ini = tk.Label(linha, text=nome[:1], bg=c['destaque_suave'], fg=c['destaque'], width=2,
                       font=temas.fonte(10, 'bold'), bd=0)
        ini.pack(side='left', padx=(px(8), px(10)), pady=px(6), ipady=px(2))
        nm = rotulo(linha, nome, negrito=True, fundo=sup)
        nm.pack(side='left')
        if canal:
            comp.Link(linha, t('hall_ver_canal'), lambda: abrir_link(canal), fundo=sup, tamanho=8,
                      cor=CORACAO, sublinhado=False, negrito=True).pack(side='right', padx=px(10))
        fala = tk.Label(bloco, text=mensagem_fixa(codigo), bg=c['aviso_suave'], fg=c['texto'], bd=0,
                        font=temas.fonte(9), wraplength=px(330), justify='left', anchor='w', padx=px(10),
                        pady=px(7), highlightbackground=c['aviso_borda'], highlightthickness=1)
        fala.pack(fill='x', padx=(px(16), 0), pady=(px(3), px(7)))     # já aberta
        linha.config(cursor='')
        self.falas[nome] = fala
        self.linhas[nome] = linha
        return bloco

    def _achados(self, pai, c):
        """🥚 Achados raros: quantos são, os que a pessoa já achou (os outros ficam com 🔒)."""
        lista = zoeira.achados()
        total = len(zoeira.TODOS_RAROS)
        self.achados = lista
        cab = ttk.Frame(pai)
        cab.pack(fill='x', pady=(px(16), px(4)))
        rotulo(cab, t('hall_achados').upper(), 'fraco', 8, negrito=True).pack(side='left')
        self.contagem = rotulo(cab, t('hall_achados_n', n=len(lista), total=total), 'aviso', 9, negrito=True)
        self.contagem.pack(side='right')
        barra = tk.Frame(pai, bg=c['borda'], height=max(3, px(5)))
        barra.pack(fill='x')
        barra.pack_propagate(False)
        if lista:
            tk.Frame(barra, bg=c['aviso']).place(relx=0, rely=0, relwidth=len(lista) / total, relheight=1)
        self.texto_achados = mensagem_fixa('Q02') if zoeira.ligada() else mensagem_fixa('Q05')
        rotulo(pai, self.texto_achados, 'fraco', 9, wraplength=px(700), justify='left').pack(
            anchor='w', pady=(px(8), px(8)))
        grade = ttk.Frame(pai)
        grade.pack(anchor='w')
        self.ovos = {}
        for i, cod in enumerate(zoeira.TODOS_RAROS):
            achou = cod in lista
            ovo = tk.Label(grade, text='🥚' if achou else '🔒', width=3, pady=px(3), bd=0,
                           bg=c['aviso_suave'] if achou else c['fundo'],
                           fg=c['aviso'] if achou else c['fraquinho'], font=temas.fonte(11),
                           highlightthickness=1,
                           highlightbackground=c['aviso_borda'] if achou else c['borda'],
                           cursor='hand2' if achou else '')
            ovo.grid(row=i // 8, column=i % 8, padx=px(2), pady=px(2))
            if achou:
                ovo.bind('<Button-1>', lambda e, k=cod: self.abrir_achado(k))
            else:
                comp.Dica(ovo, mensagem_fixa('Q03'))
            self.ovos[cod] = ovo
        self._grade_achados = grade
        self.fala_achado = tk.Label(pai, text='', bg=c['aviso_suave'], fg=c['texto'], bd=0, font=temas.fonte(9),
                                    wraplength=px(440), justify='left', anchor='w', padx=px(10), pady=px(7),
                                    highlightbackground=c['aviso_borda'], highlightthickness=1)
        self.achado_aberto = None
        if lista and len(lista) == total:
            rotulo(pai, '🏆 ' + mensagem_fixa('Q04', total=total), 'aviso', 9, negrito=True, wraplength=px(700),
                   justify='left').pack(anchor='w', pady=(px(8), 0))
        elif lista:
            rotulo(pai, t('hall_achados_dica'), 'fraquinho', 9, wraplength=px(700), justify='left').pack(
                anchor='w', pady=(px(6), 0))

    def abrir_achado(self, codigo):
        """Mostra o texto do achado embaixo da grade (clicar de novo fecha)."""
        c = temas.CORES[temas.atual()]
        if self.achado_aberto in self.ovos:
            self.ovos[self.achado_aberto].config(highlightbackground=c['aviso_borda'])
        if self.achado_aberto == codigo:
            self.achado_aberto = None
            self.fala_achado.pack_forget()
            return
        self.achado_aberto = codigo
        self.ovos[codigo].config(highlightbackground=c['aviso'])
        self.fala_achado.config(text=mensagem_fixa(codigo))
        self.fala_achado.pack(fill='x', pady=(px(6), 0), after=self._grade_achados)

    def abrir(self, nome):
        """As falas já ficam abertas; isto só leva a fala da pessoa para a vista."""
        self.aberta = nome


class JanelaFechar(Janela):
    """Ao fechar o programa: despedida, lembrete (se mexeu em algo) e um recado do Sherpa.
    Enter fecha; "Continuar no app" volta. Aparece nas 3 primeiras vezes e depois 1 a cada 5."""

    def __init__(self, app):
        super().__init__(app, t('fechar_janela'))
        self.protocol('WM_DELETE_WINDOW', self.fechar_programa)
        zo = app.zoeira
        corpo = ttk.Frame(self, padding=(px(28), px(24), px(28), px(16)))
        corpo.pack(fill='both', expand=True)
        self.titulo = zo.texto_do_baralho('fechar_titulo', ('N01', 'N02', 'N03', 'N04', 'N05'))
        rotulo(corpo, self.titulo, negrito=True, tamanho=15, wraplength=px(440), justify='left').pack(anchor='w')
        self.textos = [zo.texto('N06')]
        if app.mexeu_nesta_abertura and app.save_atual is not None:
            plat = app.save_atual.plataforma if app.save_atual.plataforma in ('Steam', 'Epic') else 'Steam/Epic'
            self.textos.append(zo.texto('N07', plataforma=plat.upper()))
        for texto in self.textos:
            rotulo(corpo, texto, wraplength=px(440), justify='left').pack(anchor='w', pady=(px(10), 0))
        recado = zo.canal() if app.canal_no_fechar else None
        self.recado_canal = recado is not None
        if recado is not None:
            self.recado = recado.texto
        else:
            self.recado = zo.texto_do_baralho('fechar_recado', ('N08', 'N09', 'N10', 'N11'))
        if self.recado:
            c = temas.CORES[temas.atual()]
            caixa = tk.Label(corpo, text=self.recado, bg=c['sup'], fg=c['fraco'], font=temas.fonte(9), bd=0,
                             wraplength=px(420), justify='left', anchor='w', padx=px(12), pady=px(9),
                             highlightbackground=c['borda'], highlightthickness=1,
                             cursor='hand2' if self.recado_canal else '')
            caixa.pack(fill='x', pady=(px(14), 0))
            if self.recado_canal:
                caixa.bind('<Button-1>', lambda e: abrir_link(LINK_YOUTUBE))
        bts = ttk.Frame(corpo)
        bts.pack(fill='x', pady=(px(18), 0))
        self.bt_fechar = ttk.Button(bts, text=t('fechar_fechar'), style='Primario.TButton',
                                    command=self.fechar_programa)
        self.bt_fechar.pack(side='right')
        ttk.Button(bts, text=t('fechar_continuar'), command=self.continuar).pack(side='right', padx=(0, px(10)))
        # rodapé: versão, autor, GitHub, Apoiar e ♥
        pe = ttk.Frame(self, padding=(px(28), 0, px(28), px(14)))
        pe.pack(fill='x')
        fraquinho = temas.cor('fraquinho')
        rotulo(pe, t('fechar_rodape', versao=VERSAO, autor=AUTOR), 'fraquinho', 8).pack(side='left')
        if LINK_GITHUB:
            comp.Link(pe, 'GitHub', lambda: abrir_link(LINK_GITHUB), tamanho=8, cor=fraquinho).pack(
                side='left', padx=(px(10), 0))
        comp.Link(pe, t('bt_apoiar_curto'), lambda: JanelaApoio(app, parent=self), tamanho=8,
                  cor=temas.cor('quente'), sublinhado=False).pack(side='left', padx=(px(10), 0))
        coracao = rotulo(pe, '♥', 'fraquinho', 9, cursor='hand2')
        coracao.config(fg=CORACAO)
        coracao.pack(side='left', padx=(px(10), 0))
        coracao.bind('<Button-1>', lambda e: JanelaHall(app))
        self.bind('<Return>', lambda e: self.fechar_programa())
        self.bind('<Escape>', lambda e: self.continuar())
        _centralizar(self, app)
        self.bt_fechar.focus_set()

    def continuar(self):
        self.destroy()

    def fechar_programa(self):
        app = self.app
        self.destroy()
        try:
            app.destroy()
        except tk.TclError:
            pass


class JanelaApoio(Janela):
    """Janela "Apoiar o projeto"."""

    def __init__(self, app, parent=None):
        super().__init__(app, t('apoio_titulo'), parent=parent)
        c = temas.CORES[temas.atual()]
        corpo = ttk.Frame(self, padding=(px(30), px(22), px(30), px(20)))
        corpo.pack(fill='both', expand=True)
        arte = tk.Label(corpo, image=desenhar_xicara(self, c['fundo']), bg=c['fundo'], bd=0)
        arte.pack()
        rotulo(corpo, t('apoio_pergunta', programa=NOME_DO_PROGRAMA).upper(), negrito=True, tamanho=14).pack(
            pady=(px(10), px(6)))
        rotulo(corpo, t('apoio_texto'), 'fraco', 10, wraplength=px(400), justify='center').pack()

        self.opcoes = []
        lista = ttk.Frame(corpo)
        lista.pack(fill='x', pady=(px(18), px(6)))
        for icone, nome, sub, link in (('☕', 'Buy Me a Coffee', t('apoio_bmc_sub'), LINK_BUYMEACOFFEE),
                                       ('💠', 'LivePix (Pix)', t('apoio_livepix_sub'), LINK_LIVEPIX)):
            self.opcoes.append((f'{icone}  {nome}', link))
            self._opcao(lista, icone, nome, sub, link)

        mais = ttk.Frame(corpo)
        mais.pack(pady=(px(12), 0))
        rotulo(corpo, t('apoio_sem_dinheiro'), 'fraco', 9).pack(before=mais, pady=(px(10), px(4)))
        links = []
        if LINK_GITHUB:
            links += [(t('apoio_estrela'), lambda: abrir_link(LINK_GITHUB)),
                      (t('apoio_compartilhar'), self.compartilhar),
                      (t('apoio_erros'), lambda: abrir_link(LINK_GITHUB + '/issues'))]
        for i, (texto, cmd) in enumerate(links):
            if i:
                rotulo(mais, '·', 'fraquinho', 9).pack(side='left', padx=px(6))
            comp.Link(mais, texto, cmd, tamanho=9).pack(side='left')
        self.copiado = rotulo(corpo, '', 'destaque', 9)
        self.copiado.pack(pady=(px(4), 0))
        if LINK_YOUTUBE:
            comp.Link(corpo, mensagem_fixa('P08'), lambda: abrir_link(LINK_YOUTUBE), tamanho=9,
                      cor=CORACAO, sublinhado=False).pack(pady=(px(8), 0))
        rotulo(corpo, t('apoio_obrigado', autor=AUTOR), 'quente', 10, negrito=True).pack(pady=(px(8), 0))
        ttk.Button(corpo, text=t('bt_fechar'), command=self.destroy).pack(pady=(px(14), 0))
        _centralizar(self, parent or app)

    def _opcao(self, pai, icone, nome, sub, link):
        c = temas.CORES[temas.atual()]
        caixa = tk.Frame(pai, bg=c['sup'], highlightbackground=c['borda'], highlightthickness=1,
                         cursor='hand2' if link else '')
        caixa.pack(fill='x', pady=px(4))
        ic = tk.Label(caixa, text=icone, bg=c['quente_suave'], fg=c['quente'], font=temas.fonte(13), width=3,
                      height=1)
        ic.pack(side='left', padx=px(12), pady=px(10))
        textos = tk.Frame(caixa, bg=c['sup'])
        textos.pack(side='left', fill='x', expand=True)
        a = tk.Label(textos, text=nome if link else f'{nome}  {t("em_breve")}', bg=c['sup'], fg=c['texto'],
                     font=temas.fonte(10, 'bold'), anchor='w')
        a.pack(fill='x')
        b = tk.Label(textos, text=sub, bg=c['sup'], fg=c['fraco'], font=temas.fonte(9), anchor='w')
        b.pack(fill='x')
        seta = tk.Label(caixa, text='→', bg=c['sup'], fg=c['quente'], font=temas.fonte(12, 'bold'))
        seta.pack(side='right', padx=px(14))
        if link:
            def entrar(_=None, cor=c['quente']):
                caixa.configure(highlightbackground=cor)

            def sair(_=None, cor=c['borda']):
                caixa.configure(highlightbackground=cor)
            for w in (caixa, ic, textos, a, b, seta):
                w.bind('<Button-1>', lambda e, l=link: self.abrir(l))
                w.bind('<Enter>', entrar)
                w.bind('<Leave>', sair)

    def compartilhar(self):
        self.clipboard_clear()
        self.clipboard_append(LINK_GITHUB)
        self.copiado.config(text=t('apoio_link_copiado'))

    @staticmethod
    def abrir(link):
        import webbrowser
        webbrowser.open(link)


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # letras nítidas em telas com zoom
    except Exception:
        pass
    atualizacao.esperar_a_anterior()   # aberto pela atualização: espera a versão antiga fechar
    idiomas.migrar_pasta_config()      # %LOCALAPPDATA%\\ResetMissionsCOTW -> MissionRewind (1.0)
    import instancia
    if instancia.ja_aberto():   # uma janela só: a que já estava aberta vem para a frente
        return
    idiomas.iniciar()  # idioma salvo pelo usuário, ou o idioma do Windows
    temas.iniciar()    # tema salvo pelo usuário, ou o tema do Windows
    registro.iniciar(VERSAO)   # um log por abertura (guarda os 5 mais recentes)
    registro.log(f'Idioma: {idiomas.atual()} | Tema: {temas.atual()} | Programa: {caminho_do_programa()}')
    if getattr(sys, 'frozen', False):
        atualizacao.limpar_sobras()     # o "<programa>.exe.antigo" de uma atualização
    try:
        App().mainloop()
    except Exception as e:
        registro.log_erro('Erro inesperado', e)
        raise


if __name__ == '__main__':
    main()
