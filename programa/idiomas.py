"""Textos do programa em português (Brasil), inglês e espanhol.

Para mudar uma frase, edite aqui. Cada chave precisa existir nos três idiomas,
com os mesmos {campos} (o teste 'textos_completos_nos_tres_idiomas' confere).
"""
import ctypes
import json
import os

IDIOMAS = {'pt': 'Português (Brasil)', 'en': 'English', 'es': 'Español'}
PADRAO = 'en'  # para quem não usa Windows em português nem em espanhol

# A escolha de idioma fica fora de Documentos (que pode ser protegida pelo Windows).
LOCAL = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
PASTA_CONFIG = 'MissionRewind'               # desde a 1.0
PASTA_CONFIG_ANTIGA = 'ResetMissionsCOTW'    # até a 0.9.9 (e testes da 1.0)
ARQUIVO_PREF = os.path.join(LOCAL, PASTA_CONFIG, 'config.json')

_atual = 'pt'


def atual():
    return _atual


def definir(cod):
    global _atual
    _atual = cod if cod in IDIOMAS else PADRAO


def detectar_idioma_do_windows():
    """Idioma da interface do Windows: português -> pt, espanhol -> es, outros -> en."""
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except Exception:
        return PADRAO
    return idioma_do_langid(langid)


def idioma_do_langid(langid):
    """0x0416 = português (Brasil), 0x0816 = português (Portugal), 0x0C0A = espanhol (Espanha),
    0x080A = espanhol (México) etc. Só o idioma principal (10 bits de baixo) importa."""
    return {0x16: 'pt', 0x0A: 'es'}.get(langid & 0x3FF, PADRAO)


def pasta_config():
    """%LOCALAPPDATA%\\MissionRewind (preferências, cache e logs, fora de Documentos)."""
    return os.path.dirname(ARQUIVO_PREF)


def migrar_pasta_config(local=None):
    """%LOCALAPPDATA%\\ResetMissionsCOTW -> %LOCALAPPDATA%\\MissionRewind. Só a pasta nova existe
    depois. Se as duas existirem, traz o que falta (sem sobrescrever) e apaga a antiga se esvaziar.
    Qualquer erro: deixa como está (tenta de novo na próxima vez)."""
    import shutil
    local = local or LOCAL
    antiga, nova = os.path.join(local, PASTA_CONFIG_ANTIGA), os.path.join(local, PASTA_CONFIG)
    if not os.path.isdir(antiga):
        return False
    try:
        if not os.path.exists(nova):
            os.rename(antiga, nova)
            return True

        def juntar(o, d):
            os.makedirs(d, exist_ok=True)
            for item in os.listdir(o):
                a, b = os.path.join(o, item), os.path.join(d, item)
                if not os.path.exists(b):
                    shutil.move(a, b)
                elif os.path.isdir(a) and os.path.isdir(b):
                    juntar(a, b)
            try:
                os.rmdir(o)
            except OSError:
                pass
        juntar(antiga, nova)
        return True
    except OSError:
        return False


def ler_config():
    """Preferências do usuário (idioma, tema). Devolve {} se não houver."""
    try:
        with open(ARQUIVO_PREF, encoding='utf-8') as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar_config(**valores):
    """Grava só os valores passados, mantendo os outros."""
    cfg = ler_config()
    cfg.update(valores)
    try:
        os.makedirs(os.path.dirname(ARQUIVO_PREF), exist_ok=True)
        with open(ARQUIVO_PREF, 'w', encoding='utf-8') as f:
            json.dump(cfg, f)
    except OSError:
        pass  # sem preferência salva, o programa só detecta de novo na próxima vez


def apagar_config(*chaves):
    """Tira chaves do config.json (usado por "Limpar cache")."""
    cfg = ler_config()
    if not any(k in cfg for k in chaves):
        return
    for k in chaves:
        cfg.pop(k, None)
    try:
        with open(ARQUIVO_PREF, 'w', encoding='utf-8') as f:
            json.dump(cfg, f)
    except OSError:
        pass


def carregar_preferencia():
    cod = ler_config().get('idioma')
    return cod if cod in IDIOMAS else None


def salvar_preferencia(cod):
    salvar_config(idioma=cod)


def iniciar():
    definir(carregar_preferencia() or detectar_idioma_do_windows())


def t(id_texto, /, **campos):
    texto = TEXTOS[_atual].get(id_texto)
    if texto is None:
        texto = TEXTOS['pt'][id_texto]
    return texto.format(**campos) if campos else texto


def tamanho(n_bytes):
    """Ex.: 13,1 MB (vírgula em português/espanhol, ponto em inglês)."""
    texto = f'{n_bytes / 1048576:.1f} MB'
    return texto if _atual == 'en' else texto.replace('.', ',')


def sem_icone(texto):
    """'💾  Fazer backup' -> 'Fazer backup' (para citar um botão dentro de um texto)."""
    partes = texto.split('  ', 1)
    if len(partes) == 2 and not partes[0][:1].isalnum():
        return partes[1]
    return texto


def data(dt):
    return dt.strftime(t('formato_data'))


def data_hora(dt, segundos=False):
    return dt.strftime(t('formato_data') + ' ' + ('%H:%M:%S' if segundos else '%H:%M'))


TEXTOS = {
    # =====================================================================
    'pt': {
        'formato_data': '%d/%m/%Y',
        'titulo_janela': 'Mission Rewind  v{versao}',

        # faixa do Acesso Controlado a Pastas
        'faixa_erro': '⚠  Não consegui gravar na pasta Documentos ({erro}).\n'
                      'Enquanto isso não for resolvido, o programa não altera nada.',
        'bt_como_liberar': 'Como liberar (passo a passo)',
        'bt_copiar_caminho': 'Copiar caminho do programa',
        'bt_testar_de_novo': 'Já liberei, testar de novo',
        'dica_copiar': 'Dica: o botão "Copiar caminho do programa" copia o caminho acima; na janela de escolher '
                       'o aplicativo, cole na caixa "Nome" e clique em Abrir.',
        'nao_abriu_seguranca': 'Não consegui abrir sozinho. Procure "Segurança do Windows" no menu Iniciar.',
        'caminho_copiado': 'Caminho copiado:\n\n{caminho}',
        'tudo_certo': 'Tudo certo! O programa já consegue gravar. Pode usar normalmente.',
        'ainda_bloqueado': 'Ainda está bloqueado. Confira se adicionou o programa certo:\n\n{caminho}',
        'msg_acesso_controlado':
            'O Windows bloqueou a gravação na pasta Documentos.\n\n'
            'Isso costuma ser o "Acesso Controlado a Pastas" (proteção contra ransomware do Windows Defender). '
            'Para liberar este programa:\n\n'
            '1. Abra "Segurança do Windows" (procure no menu Iniciar).\n'
            '2. Clique em "Proteção contra vírus e ameaças".\n'
            '3. Em "Proteção contra ransomware", clique em "Gerenciar proteção contra ransomware".\n'
            '4. Clique em "Permitir um aplicativo pelo Acesso Controlado a Pastas" e depois em "Sim".\n'
            '5. Clique em "Adicionar um aplicativo permitido" > "Procurar todos os aplicativos" e escolha:\n'
            '{exe}\n\n'
            'Importante: a liberação vale para o programa NESSE local. Se você mover o programa para outra '
            'pasta, precisa liberar de novo. Não rode o programa de dentro de um arquivo .zip: extraia antes.',
        'nada_alterado': 'Nada foi alterado no seu save.',
        'detalhe_tecnico': 'Detalhe técnico: {erro}',
        'erro_ao_gravar': 'Erro ao gravar:\n\n{erro}',

        # topo
        'rotulo_plataforma': 'Plataforma:',
        'plat_outra': 'Outra',
        'rotulo_save': 'Save:',
        'bt_escolher_pasta': 'Escolher pasta...',
        'bt_procurar': 'Procurar de novo',
        'radio_nenhum': '{plat} (nenhum save encontrado)',
        'radio_um': '{plat} (1 save)',
        'radio_varios': '{plat} ({n} saves)',
        'aviso_varios_saves': '⚠  Há {n} saves da {plat} neste PC. O mais recente já vem escolhido; '
                              'confira na lista "Save" se é o seu antes de resetar.',
        'aviso_outra_plataforma': 'Este PC também tem save da {plat}. Para usar, troque em "Plataforma".',
        'titulo_escolher_pasta': 'Escolha a pasta "Avalanche Studios" (fica em Documentos)',
        'pasta_sem_arquivo': 'Essa pasta não tem o arquivo {arquivo}.',
        'pasta_slots': 'Essa é uma pasta "slots" (cópia de segurança do próprio jogo). Escolha a pasta '
                       'principal do save, uma acima de "slots".',
        'nao_li_save': 'Não consegui ler o save: {erro}',
        'steam_cloud_ativo': 'Steam Cloud ativo',
        'n_backups': '{n} backup(s) de missões',
        'nenhum_backup_ainda': 'Nenhum backup de missões ainda',
        'n_backups_save': '{n} backup(s) do save completo',
        'nenhum_backup_save': '⚠ Nenhum backup do save completo ainda',
        'data_desconhecida': 'data desconhecida',
        'jogado_em': 'jogado em {quando}',
        'save_descricao': 'Conta {id}  —  {quando}   ({pasta})',
        'save_nome_curto': '{plat} - conta {id} ({quando})',

        # lista de mapas
        'col_mapa': 'Mapa',
        'col_concluidas': 'Missões concluídas',
        'col_andamento': 'Em andamento',
        'col_total': 'Total',
        'sufixo_resetado': 'Missões resetadas',
        'mapa_desconhecido': 'Mapa desconhecido (chave {chave})',
        'dica_selecao': 'Selecione um mapa (ou vários, segurando Ctrl) e clique em "Resetar missões".',
        'bt_resetar': 'Resetar missões do(s) mapa(s) selecionado(s)',
        'bt_restaurar': 'Restaurar backup de missões...',
        'bt_abrir_pasta': 'Abrir pasta',
        'rotulo_linha_missoes': 'Missões:',
        'rotulo_linha_save': 'Save completo:',
        'bt_backup_save': '💾  Fazer backup do save completo',
        'bt_restaurar_save': 'Restaurar save completo...',
        'como_funciona': 'Como funciona: as missões do mapa escolhido são apagadas do save. Na próxima vez que '
                         'você entrar nesse mapa, o jogo cria as missões do zero. Os outros mapas não mudam. Um '
                         'backup é feito automaticamente antes de qualquer alteração.\n'
                         'Antes de usar: feche o jogo. Se usar Steam Cloud ou Epic Cloud e aparecer um aviso de '
                         'conflito ao abrir o jogo, escolha a versão LOCAL (deste computador).',
        'bt_apoiar': '☕  Apoiar o projeto',

        # reset
        'jogo_aberto': 'O theHunter: Call of the Wild está aberto.\n\nFeche o jogo completamente e tente de novo.',
        'nenhum_save_escolhido': 'Nenhum save escolhido.',
        'ja_resetados': 'As missões desse(s) mapa(s) já estão resetadas. O jogo cria as missões do zero quando '
                        'você entrar no mapa.',
        'linha_detalhe': '  • {nome}: {c} concluídas, {a} em andamento, {t} no total',
        'ignorados': '(Ignorado(s), já resetado(s): {nomes})',
        'nao_foi_possivel_resetar': 'Não foi possível resetar.\n\n{texto}\n\nO save não foi alterado.',
        'sem_backups': 'Ainda não existe nenhum backup deste save.',
        'sem_backups_explica': 'Ainda não existe nenhum backup deste save.\n\n'
                               'O programa cria um backup automaticamente antes de cada reset.',

        # restaurar
        'rest_titulo': 'Restaurar backup de missões',
        'rest_intro': 'Cada backup é uma cópia do seu save de missões, feita automaticamente antes de um reset ou '
                      'de uma restauração. Restaurar devolve o progresso de missões de TODOS os mapas para como '
                      'estava naquele momento.',
        'rest_passo1': '1. Escolha o backup (o mais recente está em cima):',
        'col_data': 'Data',
        'col_hora': 'Hora',
        'col_motivo': 'Motivo do backup',
        'rest_passo2': '2. Confira como cada mapa vai ficar (linhas amarelas são as que vão mudar):',
        'col_agora': 'Agora',
        'col_depois': 'Depois de restaurar',
        'bt_restaurar_este': '3. Restaurar este backup',
        'bt_abrir_pasta_backup': 'Abrir pasta deste backup',
        'bt_fechar': 'Fechar',
        'txt_sem_missoes': 'sem missões no save',
        'txt_resetado': 'resetado (0 de {t})',
        'txt_progresso': '{c} de {t} concluídas, {a} em and.',
        'backup_ilegivel': 'Este backup não pôde ser lido: {erro}',
        'nenhum_muda': 'Nenhum mapa muda: este backup é igual ao save atual.',
        'n_mudam': '{n} mapa(s) vão mudar se você restaurar este backup.',
        'confirmar_restaurar': 'Save: {save}\n\nRestaurar o backup de {quando}?\n({titulo})\n\n'
                               'As missões de todos os mapas voltam a ficar como na coluna "Depois de restaurar".\n'
                               'O save atual também é guardado num backup antes, então dá para voltar atrás.',
        'nao_foi_possivel_restaurar': 'Não foi possível restaurar.\n\n{texto}',
        'backup_restaurado': 'Backup restaurado.',
        'titulo_reset': 'Antes de resetar {nomes}',
        'titulo_restauracao': 'Antes de restaurar o backup de {quando}',
        'titulo_backup': 'Backup',

        # apoio
        'apoio_titulo': 'Apoiar o projeto',
        'em_breve': '(em breve)',

        # erros do arquivo
        'erro_jogo_aberto': 'O jogo está aberto. Feche o theHunter: Call of the Wild e tente de novo.',
        'erro_mapa_ausente': 'O mapa {mapa} não tem missões neste save.',
        'erro_incompleto': 'O arquivo de missões está incompleto.',
        'erro_tabela': 'A tabela de mapas do arquivo está corrompida ou num formato inesperado (código {codigo}).',
        'erro_nao_e_save': 'Este arquivo não parece um save de missões do COTW.',
        'erro_descompactar': 'Não consegui descompactar o arquivo de missões (ele pode estar corrompido).',
        'erro_tamanho': 'O tamanho registrado no arquivo não confere com o conteúdo.',
        'erro_formato': 'O conteúdo do arquivo não está no formato esperado.',
        'erro_conferencia': 'A conferência de segurança falhou: o arquivo gerado não ficou como esperado '
                            '(código {codigo}). Nada foi alterado.',
        'erro_backup_diferente': 'O backup não ficou igual ao original. Nada foi alterado.',

        # pasta do programa
        # backup do save completo
        'erro_copia_save': 'A cópia do save não ficou igual ao original. Nada foi alterado.',
        'erro_backup_save_invalido': 'Este backup do save completo está incompleto ou danificado.',
        'erro_pasta_em_uso': 'Não consegui trocar a pasta do save (talvez ela esteja aberta no Explorador de '
                             'Arquivos ou em outro programa). Feche e tente de novo. O save continua como estava.'
                             '\n\nDetalhe técnico: {erro}',
        'titulo_save_manual': 'Backup feito por você',
        'titulo_save_antes_restaurar': 'Antes de restaurar o save de {quando}',
        'titulo_save_sobra': 'Save anterior guardado de uma restauração interrompida',
        'erro_desfazer_falhou': 'A restauração falhou no meio e o programa não conseguiu desfazê-la sozinho.\n\n'
                                'O seu save anterior NÃO foi perdido: ele está guardado nesta pasta:\n{pasta}\n\n'
                                'Não apague essa pasta. Feche Steam, OneDrive e o Explorador de Arquivos e abra '
                                'o programa de novo: ele guarda essa pasta como backup automaticamente.\n\n'
                                'Detalhe técnico: {erro}',
        'backup_protegido': '🔒 o mais antigo, nunca é apagado',
        'limite_backups': 'São guardados até {n} backups. Passando disso, o mais antigo é apagado sozinho, menos '
                          'o primeiro (🔒), que é sempre mantido.',
        'backup_save_ok': 'Backup do save completo criado!\n\n{arquivos} arquivos ({tamanho}).\n\n{pasta}',
        'nao_foi_possivel_backup_save': 'Não foi possível fazer o backup do save completo.\n\n{texto}',
        'sugerir_backup_save': 'Este save ainda não tem nenhum backup completo.\n\n'
                               'Antes de alterar o save, recomendamos fazer um backup completo: ele guarda TODOS os '
                               'arquivos do save, não só as missões.\n\n'
                               'Sim: fazer o backup completo agora e continuar.\n'
                               'Não: continuar sem o backup completo.\n'
                               'Cancelar: voltar.',
        'sem_backups_save': 'Ainda não existe nenhum backup do save completo.\n\n'
                            'Use o botão "{bt}" para criar um.',
        'rest_save_titulo': 'Restaurar save completo',
        'rest_save_intro': 'Cada backup completo é uma cópia da pasta INTEIRA do save (missões, animais, armas, '
                           'dinheiro, troféus, tudo). Restaurar devolve o save inteiro para como estava naquele '
                           'momento: todo o progresso feito depois disso, em qualquer parte do jogo, será perdido.\n'
                           'Antes de restaurar, o save atual também é guardado num backup completo, então dá para '
                           'voltar atrás.',
        'col_tamanho': 'Tamanho',
        'bt_restaurar_save_este': 'Restaurar este backup',
        'confirmar_restaurar_save': 'Save: {save}\n\nRestaurar o save COMPLETO do backup de {quando}?\n({titulo})\n\n'
                                    'TODOS os arquivos do save voltam a ficar como naquele momento, não só as '
                                    'missões. O save atual é guardado num backup completo antes.',
        'save_restaurado': 'Save completo restaurado.',
        'nome_instrucoes_save': 'COMO RESTAURAR MANUALMENTE.txt',
        'instrucoes_save': 'COMO RESTAURAR O SAVE COMPLETO MANUALMENTE\n'
                           '==========================================\n\n'
                           'O jeito mais fácil é usar o botão "Restaurar save completo..." do programa.\n'
                           'Se preferir fazer à mão:\n\n'
                           '1. Feche o jogo (e, se possível, o Steam ou o Epic Games Launcher).\n'
                           '2. Escolha, nesta pasta, o backup que quer devolver. O nome de cada um tem a data e a hora.\n'
                           '3. Dentro dele, abra a pasta "{subpasta}". Ela é uma cópia da pasta inteira do seu save.\n'
                           '4. Por segurança, renomeie a pasta do save atual (por exemplo, acrescente "_antigo" no fim\n'
                           '   do nome). A pasta do save é:\n'
                           '   {pasta_jogo}\n'
                           '5. Copie a pasta "{subpasta}" do backup para o mesmo lugar e renomeie-a com o nome original\n'
                           '   da pasta do save (o número da conta).\n'
                           '6. Abra o jogo. Se aparecer um aviso de conflito na nuvem (Steam Cloud / Epic Cloud),\n'
                           '   escolha a versão LOCAL.\n'
                           '7. Se tudo estiver certo, pode apagar a pasta "_antigo".\n',

        # aviso da primeira vez
        'aviso_texto': 'Este programa foi criado por um jogador, de forma independente. Ele é gratuito e de código '
                       'aberto: {link}\n\n'
                       'Ele NÃO é oficial e pode ter falhas. Por isso, antes de qualquer alteração no save, '
                       'recomendamos fazer o backup completo do save usando a opção "{bt_backup}" do próprio '
                       'programa.\n\n'
                       'O programa altera SOMENTE o progresso das missões dos mapas que você escolher. Ele não altera '
                       'perfil, dinheiro, habilidades, vantagens, armas, animais, troféus nem nada além disso.',
        'link_em_breve': '(o link do GitHub será adicionado em breve)',
        'aviso_entendi': 'Entendi',

        # introdução
        'bt_ajuda': '❔  Como usar',
        'intro_titulo': 'Como usar',
        'intro_voltar': '←  Voltar',
        'intro_proximo': 'Próximo  →',
        'intro_comecar': 'Começar!',
        'intro_pagina': '{n} de {total}',

        # verificação antes de começar
        'verif_titulo': 'Verificação antes de começar',
        'verif_explicacao': 'Para evitar erros e perda de progresso, o programa confere se algum programa pode '
                            'atrapalhar a edição do save. Programas como Steam, Epic, OneDrive e Google Drive podem '
                            'estar usando ou sincronizando os arquivos ao mesmo tempo. Isso pode bloquear a alteração '
                            'ou sobrescrever o save com uma versão antiga da nuvem.\n'
                            'Esta verificação acontece só no seu computador: nada é enviado para a internet.',
        'verif_tudo_pronto': '✔  Tudo pronto: nada deve atrapalhar.',
        'verif_impede': '⛔  Precisa resolver',
        'verif_atencao': '⚠  Atenção',
        'bt_ver_verificacao': 'Ver verificação',
        'bt_verificar_de_novo': 'Verificar de novo',
        'bt_continuar': 'Continuar',
        'bt_continuar_mesmo_assim': 'Continuar mesmo assim',
        'bt_cancelar': 'Cancelar',
        'confirmar_continuar_risco': 'Continuar mesmo assim pode fazer a alteração falhar ou ser desfeita pela '
                                     'nuvem.\n\nO programa sempre faz backup antes e desfaz tudo se algo der errado '
                                     'no meio, mas o risco existe.\n\nContinuar?',
        'item_jogo': 'O jogo está aberto. Feche o jogo normalmente (pelo menu do jogo) e clique em "Verificar de '
                     'novo".',
        'item_em_uso': 'Arquivos do save estão sendo usados por: {programa}. Feche esse programa e clique em '
                       '"Verificar de novo".',
        'item_somente_leitura': '{n} arquivo(s)/pasta(s) do save ou dos backups estão marcados como "somente '
                                'leitura". Isso pode impedir a troca ou a limpeza dos arquivos.',
        'item_nuvem': 'A pasta do save fica dentro do {servico}. Ele pode bloquear arquivos enquanto sincroniza ou '
                      'trazer de volta uma versão antiga.',
        'item_steam': 'O Steam está aberto. Normalmente não atrapalha, mas o Steam Cloud pode sincronizar o save '
                      'quando o jogo abre ou fecha.',
        'item_epic': 'O Epic Games Launcher está aberto. A Epic Cloud pode sincronizar o save.',
        'item_onedrive': 'O OneDrive está aberto e pode estar sincronizando os arquivos.',
        'item_googledrive': 'O Google Drive está aberto e pode estar sincronizando os arquivos.',
        'item_dropbox': 'O Dropbox está aberto e pode estar sincronizando os arquivos.',
        'bt_fechar_steam': 'Fechar Steam',
        'bt_fechar_epic': 'Fechar Epic',
        'bt_fechar_onedrive': 'Fechar OneDrive',
        'bt_reabrir_onedrive': 'Reabrir OneDrive',
        'bt_fechar_googledrive': 'Fechar Google Drive',
        'bt_fechar_dropbox': 'Fechar Dropbox',
        'bt_corrigir': 'Corrigir',
        'fechando': 'Fechando {programa}… aguarde.',
        'nao_fechou': '{programa} não fechou sozinho. Clique no ícone dele perto do relógio do Windows (canto '
                      'inferior direito) e escolha "Sair".',
        'nao_achei_programa': 'Não encontrei o {programa} para fechá-lo. Feche-o pelo ícone perto do relógio do '
                              'Windows.',
        'corrigidos': 'Marcação "somente leitura" retirada de {n} item(ns). O conteúdo dos arquivos não mudou.',
        'perguntar_reabrir_onedrive': 'O OneDrive foi fechado pela verificação. Quer abri-lo de novo agora, para a '
                                      'sincronização continuar?',
        'aviso_limpeza_falhou': '⚠ {n} backup(s) antigo(s) não puderam ser apagados agora. Isso não atrapalha o '
                                'uso; o programa tenta de novo depois (detalhes no log).',
        'aviso_sobra_guardada': 'Foi encontrada uma pasta temporária de uma restauração anterior. Ela foi guardada '
                                'como backup completo ("{titulo}").',
        'aviso_sobra_falhou': '⚠ Uma pasta temporária de uma restauração anterior não pôde ser guardada agora '
                              '(detalhes no log). Isso não impede o uso.',

        # erros e log
        'erro_titulo': 'Algo deu errado',
        'erro_causa_encontrada': 'Causa encontrada:',
        'erro_causas_possiveis': 'Causas possíveis:',
        'bt_copiar_detalhes': 'Copiar detalhes',
        'detalhes_copiados': 'Detalhes copiados. Cole (Ctrl+V) no seu relato ou na "Issue" do GitHub.',
        'bt_logs': '📄  Logs',
        'bt_abrir_pasta_logs': 'Abrir pasta de logs',
        'sem_logs': 'Ainda não há logs.',
        'causa_somente_leitura': 'O arquivo ou pasta está marcado como "somente leitura": {caminho}',
        'causa_em_uso': 'O arquivo ou pasta está sendo usado por: {programas}',
        'causa_nuvem': 'A pasta fica dentro do {servico}, que pode estar sincronizando ou bloqueando os arquivos.',
        'causa_cfa_confirmado': 'O Windows Defender registrou um bloqueio deste programa ("Acesso Controlado a '
                                'Pastas").',
        'causa_cfa_possivel': 'O "Acesso Controlado a Pastas" do Windows Defender está ligado e pode ter bloqueado '
                              'a gravação.',
        'causa_desconhecida': 'Outro programa pode ter segurado os arquivos por alguns instantes (OneDrive, Steam, '
                              'antivírus ou o Explorador de Arquivos). Feche-os e tente de novo.',

        'nome_leia_me': 'LEIA-ME.txt',
        'leia_me_pasta': 'Pasta do programa "Mission Rewind".\n\n'
                         'Aqui ficam os backups automáticos do arquivo de missões (missions_missiondata_adf),\n'
                         'feitos antes de cada reset ou restauração, separados por save.\n\n'
                         'Para devolver um backup, use o botão "Restaurar backup de missões..." do programa.\n'
                         'Se preferir fazer à mão: feche o jogo e copie o arquivo missions_missiondata_adf\n'
                         'de dentro da pasta do backup para a pasta do save do jogo.\n\n'
                         'Esta pasta fica oculta para não atrapalhar sua pasta Documentos.\n'
                         'Pode apagar backups antigos, se quiser.\n',
        # ---- visual novo (0.9.7): janela em 4 passos
        'cabecalho': 'Mission Rewind',
        'link_como_usar': 'Como usar',
        'link_logs': 'Logs',
        'link_detalhes': 'detalhes',
        'bt_tema_escuro': '☾  Tema escuro',
        'bt_tema_claro': '☀  Tema claro',
        'status_ok': '●  Tudo pronto: nada está usando os arquivos do save',
        'status_avisos': '●  {n} aviso(s) antes de começar',
        'status_impede': '●  {n} problema(s) impede(m) alterações',
        'credito': 'Feito por {autor}  ·  v{versao}',
        'pilula_apoiar': 'Gostou? Apoie o projeto',
        'update_disponivel': 'Nova versão disponível: {versao}',
        'link_baixar': 'Baixar',
        'link_agora_nao': 'Agora não',
        'passo1_titulo': 'Escolha o save',
        'passo1_resumo': '{plat}  ·  conta {id}  ·  {quando}',
        'link_trocar': 'Trocar',
        'link_escolher_pasta': 'Escolher pasta',
        'link_procurar': 'Procurar de novo',
        'nao_encontrei_save': 'Clique em "Escolher pasta" e escolha a pasta "Avalanche Studios", que fica dentro de '
                              'Documentos. Eu procuro o save lá dentro e passo a lembrar dele.',
        'passo2_titulo': 'Faça um backup do save completo',
        'recomendado': '(recomendado)',
        'passo2_sub': 'Guarda uma cópia de TODOS os arquivos do save, não só as missões. Leva poucos segundos.',
        'passo2_feito': 'Backup feito {quando}  ·  {tamanho}',
        'hoje_as': 'hoje às {hora}',
        'ontem_as': 'ontem às {hora}',
        'dia_as': 'em {data} às {hora}',
        'link_fazer_outro': 'Fazer outro',
        'passo3_titulo': 'Escolha os mapas que quer recomeçar',
        'passo3_sub': 'Marque um ou mais. A barra mostra quanto você já avançou nas missões de cada mapa.',
        'passo3_sem_save': 'Escolha um save no passo 1 para ver os mapas.',
        'passo3_vazio': 'Este save ainda não tem missões em nenhum mapa.',
        'mapa_resetado_curto': '↺ resetado',
        'dica_mapa': '{c} concluídas  ·  {a} em andamento  ·  {t} no total',
        'dica_mapa_resetado': 'Missões resetadas ({t} no total). Elas começam do zero quando você entrar nesse mapa '
                              'no jogo.',
        'passo4_titulo': 'Resetar',
        'bt_resetar_nenhum': 'Resetar',
        'bt_resetar_um': 'Resetar 1 mapa',
        'bt_resetar_varios': 'Resetar {n} mapas',
        'passo4_resumo': '{nomes}. Os outros mapas não mudam.',
        'conjuncao_e': ' e ',
        'link_restaurar_missoes': 'Restaurar missões',
        'link_restaurar_save': 'Restaurar save completo',
        'link_pasta_backups': 'Pasta de backups',
        'selecione_mapa': 'Marque na lista (passo 3) o mapa que você quer resetar.',
        'aviso_usar_faixa': 'O Windows está bloqueando o programa. Use o aviso amarelo no topo da janela para '
                            'liberar.',
        'confirmar_reset': 'Save: {save}\n\nResetar TODAS as missões de:\n\n{detalhes}\n\n'
                           'O progresso das missões desse(s) mapa(s) será perdido. Os outros mapas não mudam.\n'
                           'Um backup será feito antes, e você pode desfazer em "Restaurar missões".\n\n'
                           'Continuar?',
        'reset_ok': 'Pronto! Missões resetadas:\n\n{nomes}\n\n'
                    'Agora abra o jogo. Se o Steam Cloud ou a Epic Cloud perguntar qual versão usar, escolha a '
                    'LOCAL (deste computador). Ao entrar nesse mapa, as missões começam do zero.\n\n'
                    'Foi feito um backup antes. Para desfazer, use "Restaurar missões".',
        'erro_pos_gravacao': 'Depois de gravar, o arquivo não está igual ao esperado. Use "Restaurar missões".',

        # faixa e guia do Windows Defender
        'faixa_titulo_cfa': 'O Windows está impedindo o programa de salvar arquivos',
        'faixa_bloqueio': 'A proteção "Acesso Controlado a Pastas" do Windows Defender está bloqueando a pasta '
                          'Documentos, onde fica o seu save. Nada foi alterado. Libere o programa uma vez e pronto: '
                          'leva cerca de 1 minuto.',
        'faixa_titulo_erro': 'Não consegui gravar na pasta Documentos',
        'faixa_erro_causa': '{causa}\nEnquanto isso não for resolvido, o programa não altera nada.',
        'bt_abrir_seguranca': '↗  Abrir a Segurança do Windows',
        'guia_titulo': 'Liberar o programa no Windows Defender',
        'guia_contador': 'PASSO {n} DE {total}',
        'guia_passo_1': 'Abrir a Segurança do Windows',
        'guia_passo_2': 'Proteção contra vírus e ameaças',
        'guia_passo_3': 'Proteção contra ransomware',
        'guia_passo_4': 'Permitir um aplicativo',
        'bt_copiar': 'Copiar',
        'copiado': '✓ Copiado! Agora é só colar (Ctrl+V).',
        'win_seguranca': 'Segurança do Windows',
        'win_melhor': 'MELHOR CORRESPONDÊNCIA',
        'win_inicio': 'Início',
        'win_virus': 'Proteção contra vírus e ameaças',
        'win_conta': 'Proteção da conta',
        'win_firewall': 'Firewall e proteção de rede',
        'win_aplicativos': 'Controle de aplicativos e do navegador',
        'win_seguranca_rapida': 'Segurança em um piscar de olhos',
        'win_ransomware_titulo': 'Proteção contra ransomware',
        'win_ransomware': 'Gerenciar a proteção contra ransomware',
        'win_cfa': 'Acesso controlado a pastas',
        'win_ligado': 'Ativado',
        'win_historico': 'Histórico de bloqueios  ·  Pastas protegidas',
        'win_permitir': 'Permitir um aplicativo pelo Acesso controlado a pastas',
        'win_adicionar': 'Adicionar um aplicativo permitido',
        'win_recentes': 'Aplicativos bloqueados recentemente',
        'win_procurar': 'Procurar todos os aplicativos',

        # "Antes de começar"
        'aviso_titulo': 'Antes de começar',
        'aviso_intro': 'Este programa foi criado por um jogador, de forma independente. Ele é gratuito, de código '
                       'aberto e NÃO é oficial.',
        'aviso_ponto_1': 'Altera SOMENTE as missões dos mapas que você escolher. Perfil, dinheiro, habilidades, '
                         'armas, animais e troféus não mudam.',
        'aviso_ponto_3': 'Pode ter falhas. Antes de alterar o save, recomendamos fazer o backup completo do save '
                         '("{bt_backup}") e fechar o jogo.',
        'aviso_apoio': 'O programa é gratuito e sempre vai ser. Se ele te ajudar, considere apoiar o projeto.',
        'bt_apoiar_curto': '☕  Apoiar',
        'aviso_github': 'Código aberto no GitHub',
        'bt_backup_agora': 'Fazer backup agora',

        # "Apoiar o projeto"
        'apoio_pergunta': 'Gostou do {programa}?',
        'apoio_texto': 'Ele é gratuito e feito por um jogador para a comunidade de theHunter: Call of the Wild. '
                       'Se ele te ajudou, qualquer valor ajuda a manter o projeto vivo.',
        'apoio_bmc_sub': 'Cartão ou PayPal  ·  do mundo todo',
        'apoio_livepix_sub': 'Pix  ·  Brasil',
        'apoio_sem_dinheiro': 'Sem dinheiro sobrando? Também ajuda:',
        'apoio_estrela': '⭐ estrela no GitHub',
        'apoio_compartilhar': 'compartilhar com amigos',
        'apoio_erros': 'avisar sobre erros',
        'apoio_obrigado': 'Obrigado! ♥  — {autor}',
        'apoio_link_copiado': 'Link copiado! Cole para os seus amigos.',

        # tutorial
        'intro_pular': 'Pular tutorial',
        'il_mantem': '✓ continua igual',
        'il_recomeca': '↺ recomeça',
        'il_clique_caixinha': 'Clique na caixinha para marcar o mapa',
        'il_abra_jogo': 'Abra o jogo normalmente',
        'il_local': 'A nuvem perguntou? Escolha a versão LOCAL',
        'il_entre_mapa': 'Entre no mapa: as missões começam do zero',
        # ---- 0.9.8: verificação como passo 1, desfazer, confirmação, "Pronto!", apelido, tutoriais
        'passo_verif_titulo': 'Verificação antes de começar',
        'link_verificar_de_novo': 'Verificar de novo',
        'status_bloqueado': '●  O Windows está bloqueando o programa: veja o aviso amarelo acima',
        'bt_novo_backup': '💾  Fazer novo backup',
        'link_marcar_todos': 'Marcar todos',
        'link_desmarcar_todos': 'Desmarcar todos',
        'desfazer': 'Precisa desfazer?',
        'link_como_desfazer': 'Como funciona?',
        'desfazer_sub': 'Mudou de ideia ou algo saiu errado? Dá para voltar atrás. Escolha o que você quer '
                        'devolver:',
        'bt_restaurar_missoes': '↺  Restaurar missões',
        'desc_restaurar_missoes': 'Volta SÓ as missões para como estavam num backup automático. Inclui o '
                                  'backup original 🔒, de antes do primeiro uso.',
        'bt_restaurar_save_curto': '↺  Restaurar save completo',
        'desc_restaurar_save': 'Volta o save INTEIRO (tudo do jogo) para como estava num backup completo '
                               'feito por você.',
        'espaco_backups': 'Backups ocupam {tamanho}',
        'agradecimento': 'Muito obrigado aos amigos que contribuíram com testes, feedbacks e sugestões',
        'backup_original': 'Backup original (antes do primeiro uso)',
        'rest_original_nota': '🔒 O backup original guarda as suas missões como estavam antes de usar o programa '
                              'pela primeira vez. Ele nunca é apagado.',
        'backup_protegido_save': '🔒 protegido (até {dias} dias)',
        'limite_backups_save': 'São guardados até {n} backups completos. O mais antigo fica protegido (🔒) por até '
                               '{dias} dias; depois disso, a proteção passa para o próximo. O backup mais recente '
                               'nunca é apagado.',
        'aviso_ponto_2': 'Faz um backup sozinho antes de cada alteração e guarda PARA SEMPRE o backup original das '
                         'suas missões, de antes do primeiro uso. Dá para desfazer quando quiser.',

        # confirmação do reset
        'conf_janela': 'Confirmar o reset',
        'conf_titulo_um': 'Resetar as missões de 1 mapa?',
        'conf_titulo_varios': 'Resetar as missões de {n} mapas?',
        'conf_save': 'Save: {save}',
        'conf_hoje': 'hoje: {c} de {t} concluídas',
        'conf_zero': 'começa do zero',
        'conf_mais': '+ {n} outro(s) mapa(s)',
        'conf_outros': 'Os outros {n} mapa(s) não mudam.',
        'conf_backup': 'Um backup das missões é feito antes, automaticamente.',
        'conf_desfazer': 'Mudou de ideia depois? Use "{restaurar}", no quadro "Precisa desfazer?".',
        'conf_sim_um': '↺  Sim, resetar 1 mapa',
        'conf_sim_varios': '↺  Sim, resetar {n} mapas',

        # "Pronto!"
        'pronto_janela': 'Pronto!',
        'pronto_titulo_um': 'Pronto! As missões de 1 mapa foram resetadas.',
        'pronto_titulo_varios': 'Pronto! As missões de {n} mapas foram resetadas.',
        'pronto_sub': 'Os outros mapas continuam como estavam, e um backup foi guardado.',
        'pronto_agora': 'O que fazer agora',
        'pronto_outros': 'Resetar outros mapas',
        'pronto_desfazer': 'Desfazer este reset',

        # apelido do backup completo
        'apelido_janela': 'Backup do save completo',
        'apelido_titulo': 'Dar um nome a este backup?',
        'apelido_texto': 'Opcional: um nome ajuda a reconhecer este backup depois, na hora de restaurar. Pode '
                         'deixar em branco.',
        'apelido_exemplo': 'Exemplo: antes de resetar Yukon, antes de comprar o DLC…',
        'apelido_fazer': '💾  Fazer backup',

        # tutorial geral (7 telas)
        'intro_ultimo_botao': 'Começar!',
        'il_verif_1': 'Jogo fechado',
        'il_verif_2': 'Nada está usando os arquivos do save',
        'il_verif_3': 'Steam aberto: normalmente não atrapalha',

        # tutorial "Como desfazer" (6 telas)
        'desfazer_janela': 'Como desfazer',
        'desfazer_ultimo_botao': 'Entendi',
        'desfazer_passo_1': 'COMO DESFAZER',
        'desfazer_passo_2': 'RESTAURAR MISSÕES · 1',
        'desfazer_passo_3': 'RESTAURAR MISSÕES · 2',
        'desfazer_passo_4': 'BACKUP ORIGINAL',
        'desfazer_passo_5': 'SAVE COMPLETO',
        'desfazer_passo_6': 'DEPOIS DE RESTAURAR',
        'il_amarelo': 'Amarelo = vai mudar',
        'il_original_sempre': '🔒 Sempre no topo, nunca é apagado',
        'il_apelido_exemplo': 'antes do DLC',
        'il_save_aviso': 'Tudo o que foi jogado depois desse backup volta atrás',
        'il_restaurado': 'Tudo volta como estava no backup',

        # ---- 0.9.9: passos em sequência, nível/XP/dinheiro, painel do mapa, "Voltar missões da história".
        # (algumas chaves abaixo substituem textos antigos de mesmo nome)
        'p1_titulo': 'Verificação',
        'p2_titulo': 'Seu save',
        'p3_titulo': 'Backup completo',
        'p4_titulo': 'Escolha o mapa',
        'p5_titulo_um': 'O que fazer neste mapa?',
        'p5_titulo_varios': 'O que fazer nestes mapas?',
        'p5_travado': 'Complete os passos de cima',
        'p5_travado_sub': 'Cada passo libera o próximo. Assim nada importante fica para trás.',
        'p5_travado_texto': 'Na faixa de cima, da esquerda para a direita: confira a verificação, confirme o seu '
                            'save e faça (ou confirme) o backup completo. Depois escolha um mapa na lista: este '
                            'painel mostra as opções para ele.',
        'p5_escolha': 'Escolha um mapa',
        'p5_escolha_sub_resetar': 'Marque um ou mais mapas na lista ao lado.',
        'p5_escolha_sub_voltar': 'Clique num mapa da lista ao lado.',
        'voltar_escolha_mapa': 'Clique num mapa da lista ao lado para ver em que missão da história você está e '
                               'quantas dá para voltar.',
        'bt_li_aviso': 'Li o aviso e quero continuar',
        'bt_ver_o_que_fazer': 'Ver o que fazer',
        'status_avisos_aceitos': '●  Avisos lidos: pode continuar',
        'selo_mais_recente': 'MAIS RECENTE',
        'selo_nao_recente': 'não é o mais recente',
        'bt_e_este_save': 'Sim, é este save',
        'save_confirmado': 'Save confirmado',
        'st_nivel': 'Nível',
        'st_xp': 'XP',
        'st_dinheiro': 'Dinheiro',
        'st_missoes': 'Missões',
        'p3_obrigatorio': 'Obrigatório antes de mexer nas missões: uma cópia de TODO o save, para você poder '
                          'voltar atrás se precisar.',
        'passo2_velho': 'Seu último backup completo tem {dias} dias  ·  {tamanho}. Recomendamos fazer um novo.',
        'p3_velho_aceito': 'Usando o backup de {dias} dias  ·  {tamanho}',
        'link_continuar_backup_velho': 'Continuar com o de {dias} dias',
        'link_fazer_novo': 'Fazer novo backup',
        'backup_obrigatorio': 'Antes de mexer nas missões é preciso ter um backup do save completo (passo 3).\n\n'
                              'Fazer o backup agora?',
        'passo4_nenhum': 'Marque pelo menos um mapa na lista (passo 4).',
        'hist_n': 'História {c}/{t}',
        'missoes_c_de_t': '{c} de {t} missões concluídas',
        'voce_esta_em': 'Você está em: {nome}  ·  missão {n} de {t} da história',
        'historia_concluida': 'História concluída ✓  ·  {t} missões',
        'historia_concluida_curto': 'História concluída',
        'mapa_zerado_banner': 'Missões já resetadas: o jogo recria tudo quando você entrar no mapa.',
        'mapas_marcados_resumo': '{n} mapas marcados  ·  {c} missões concluídas no total',
        'modo_resetar': 'Resetar tudo',
        'modo_resetar_sub': 'Zera todas as missões deste mapa (história e secundárias).',
        'modo_resetar_sub_varios': 'Zera todas as missões dos mapas marcados (história e secundárias).',
        'modo_voltar': 'Voltar missões da história',
        'modo_voltar_sub': 'Volta algumas missões e você refaz a partir dali.',
        'link_qual_escolher': 'Qual escolher? Veja a diferença',
        'quantas_voltar': 'Quantas missões voltar?',
        'de_no_maximo': 'de no máximo {n}',
        'recomecar_em': 'Você vai recomeçar em',
        'missao_n_de': 'missão {n} de {t} da história',
        'tambem_voltam': 'Também voltam {n} secundárias ligadas a essas missões:',
        'tambem_volta_uma': 'Também volta 1 secundária ligada a essas missões:',
        'nenhuma_secundaria': 'Nenhuma secundária volta junto.',
        'outras_nao_mudam': 'As outras secundárias e os outros mapas não mudam.',
        'historia_de': 'História de {mapa}',
        'n_de_t_concluidas': '{c} de {t} concluídas',
        'tag_recomeca': 'recomeça aqui',
        'tag_volta': 'volta',
        'tag_voce_esta': 'você está aqui',
        'missao_historia_n': 'Missão {n} da história',
        'missao_sem_nome': 'Missão secundária',
        'voltar_sem_dados': 'Este mapa ainda não tem as informações necessárias para voltar missões. Use '
                            '"Resetar tudo" se quiser recomeçar.',
        'voltar_comeco': 'Você ainda está na primeira missão da história deste mapa: não há missões para voltar.',
        'voltar_mudou': 'As missões deste mapa mudaram numa atualização do jogo depois que você as fez, por isso '
                        'não dá para voltar com segurança. Use "Resetar tudo" se quiser recomeçar.',
        'voltar_limite': 'Dá para voltar no máximo {n}: antes disso há missões que mudaram numa atualização do jogo.',
        'voltar_limite_primeira': 'Dá para voltar no máximo {n}: a primeira missão do mapa não volta (o jogo já '
                                  'mexe nela quando você entra no mapa).',
        'voltar_mudou_primeira': 'Aqui não dá para voltar: a primeira missão do mapa não volta (o jogo já mexe nela '
                                 'quando você entra no mapa). Use "Resetar tudo" se quiser recomeçar.',
        'voltar_zerado': 'As missões deste mapa já estão zeradas: não há o que voltar.',
        'nomes_sem_jogo': 'Os nomes das missões vêm do jogo instalado no seu PC, que não foi encontrado.',
        'link_escolher_jogo': 'Escolher a pasta do jogo',
        'titulo_escolher_jogo': 'Escolha a pasta do jogo (a que tem a pasta archives_win64)',
        'pasta_jogo_invalida': 'Esta pasta não parece ser a do jogo. Escolha a pasta "theHunterCotW", que tem '
                               'dentro a pasta "archives_win64".',
        'bt_voltar_nenhum': '⏪  Voltar missões',
        'bt_voltar_1': '⏪  Voltar 1 missão em {mapa}',
        'bt_voltar_n': '⏪  Voltar {n} missões em {mapa}',
        'bt_recomecar_atual': '↺  Recomeçar a missão atual em {mapa}',
        'nao_mostrar_mais': 'Não mostrar mais sozinho (continua no link da janela)',
        'zero_explica': '0 = recomeça só a missão em que você está, do começo (bom para missão travada).',
        'do_comeco': '  ·  do começo',
        'confv_titulo_0': 'Recomeçar a missão atual?',
        'titulo_recomecar': 'Antes de recomeçar a missão atual em {mapa}',
        'acao_voltar_aviso': 'Um backup é feito antes. Ao refazer as missões, o jogo pode dar XP e dinheiro de novo.',
        'acao_resetar_aviso': 'Um backup é feito antes. Os outros mapas não mudam.',
        'mapas_marcados': 'Mapas marcados',
        'chip_mapa': '{nome}  ·  {c}/{t} missões',
        'nenhum_mapa_marcado': 'Marque um ou mais mapas na lista ao lado (nas caixinhas).',
        'oque_acontece': 'O que acontece',
        'oque_acontece_txt': 'Todas as missões desses mapas voltam ao começo, como num personagem novo. Você '
                             'recomeça a história do zero quando entrar no mapa.',
        'oque_nao_muda': 'O que NÃO muda',
        'oque_nao_muda_txt': 'Os outros mapas, seu nível, XP, dinheiro, armas e troféus. Um backup das missões é '
                             'feito antes, e você pode desfazer quando quiser.',
        'dica_voltar': 'Quer só refazer algumas missões em vez de tudo? Escolha "Voltar missões da história".',
        'desfazer_sempre': 'Sempre liberado  ·  o backup original 🔒 nunca é apagado',
        'confv_titulo': 'Voltar {n} missões?',
        'confv_titulo_1': 'Voltar 1 missão?',
        'confv_de': 'Hoje você está em',
        'confv_para': 'Vai recomeçar em',
        'confv_sec': 'Também voltam (ligadas a essas missões): {nomes}.',
        'confv_outros': 'As outras missões e os outros mapas não mudam.',
        'confv_xp': 'Ao refazer as missões, o jogo pode dar XP e dinheiro de novo.',
        'confv_sim': 'Voltar missões',
        'prontov_titulo': 'Pronto! Missões voltadas',
        'prontov_sub': 'Em {mapa}, você recomeça em: {nome}.',
        'prontov_entre': 'Entre no mapa: a missão já estará ativa para você refazer.',
        'titulo_voltar': 'Antes de voltar missões em {mapa} ({n})',
        'erro_voltar_mudou': 'As missões deste mapa mudaram numa atualização do jogo. Por segurança, nada foi '
                             'alterado.',
        'erro_voltar_invalido': 'Não dá para voltar essa quantidade de missões neste mapa (o save pode ter mudado). '
                                'Nada foi alterado.',
        'nao_foi_possivel_voltar': 'Não foi possível voltar as missões. Nada foi alterado.\n\n{texto}',
        'confirmar_voltar': 'Voltar {n} missão(ões) da história em {mapa}?\n\nVocê vai recomeçar em: {nome}.\n\n'
                            'Um backup das missões é feito antes.',
        'voltar_ok': 'Pronto! Em {mapa}, você recomeça em: {nome}.',
        'il_backup_dias': 'Se o seu último backup tiver mais de {dias} dias, eu sugiro fazer um novo (mas deixo você seguir).',
        'il_dois_caminhos': 'Dois caminhos: recomeçar o mapa inteiro, ou voltar só algumas missões.',
        'il_exemplo_voltar': 'Estava na missão 5, voltou 2: recomeça na 3. As missões 3, 4 e 5 voltam.',
        'il_sec_ligada': 'Secundária ligada: volta junto',
        'il_sec_solta': 'Outra secundária: não muda',
        'il_seguro_backup': 'Um backup das missões é feito antes, sempre.',
        'il_seguro_desfazer': 'Mudou de ideia? "Restaurar missões" devolve como estava.',
        'il_seguro_xp': 'Ao refazer as missões, o jogo pode dar XP e dinheiro de novo.',
        'modos_janela': 'Resetar tudo ou voltar missões?',
        'modos_ultimo_botao': 'Entendi',
        'modos_passo_1': 'A DIFERENÇA',
        'modos_passo_3': 'SECUNDÁRIAS',
        'modos_passo_4': 'SEGURANÇA',

        # ---- visual Prancheta (1.0)
        'bt_ajuda': 'Ajuda',
        'bt_configuracoes': 'Configurações',
        'bt_sobre': 'Sobre',
        'cfg_idioma': 'Idioma',
        'cfg_tema': 'Tema',
        'cfg_logs': 'Abrir os logs',
        'cfg_pasta_backups': 'Abrir a pasta de backups',
        'chip_verif_ok': 'Tudo pronto',
        'chip_verif_avisos': '{n} aviso(s)',
        'chip_verif_lidos': 'Avisos lidos',
        'chip_verif_impede': 'Algo impede',
        'chip_verif_bloqueado': 'Windows bloqueando',
        'chip_verif_esperando': 'Verificando…',
        'chip_save_nenhum': 'Não encontrei',
        'chip_save_nivel': 'nível {n}',
        'chip_backup_nenhum': 'Nenhum ainda',
        'chip_backup_dias': 'há {dias} dias',
        'chip_travado': 'depois do anterior',
        'link_trocar_save': '⇄  Trocar save',
        'mapas_titulo': 'Mapas',
        'buscar_mapa': 'Buscar mapa…',
        'filtro_todos': 'Todos',
        'filtro_progresso': 'Com progresso',
        'busca_nada': 'Nenhum mapa encontrado.',
        'seg_resetar': 'Resetar tudo',
        'seg_voltar': 'Voltar missões',
        'arraste_para_tras': 'Arraste para trás',
        'voltam_varias': 'As missões {a} a {b} voltam ao começo',
        'volta_uma': 'A missão {a} volta ao começo',
        'recomeca_atual': 'A missão {a} recomeça do começo',
        'mais_secundarias': ', junto com {n} secundária(s) ligada(s) a elas.',
        'sem_secundarias': '.',
        'outros_nao_mudam': 'Os outros mapas, seu nível, dinheiro, armas e troféus não mudam. Antes eu faço um '
                            'backup das missões.',
        'o_que_volta': 'O que volta',
        'o_que_volta_nomes': 'O que volta (nomes lidos do seu jogo)',
        'estado_concluida': 'concluída',
        'estado_andamento': 'em andamento',
        'n_secundarias_ligadas': '{n} secundária(s) ligada(s)',
        'abrir_pela': 'Depois, abra o jogo pela {plat}.',
        'abrir_pelo_jogo': 'Depois, abra o jogo normalmente.',
        'legenda_restaurar_missoes': 'volta só as missões, de antes de uma mudança',
        'legenda_restaurar_save': 'volta o save inteiro e desfaz tudo o que veio depois',
        'link_youtube': '▶ YouTube',
        'sobre_desc': 'Reseta ou volta as missões de um mapa do theHunter: Call of the Wild, sem mexer nos outros.',
        'sobre_versao': 'Versão {versao}',
        'sobre_reportar': 'Relatar um problema',
        'sobre_creditos': 'Créditos',
        'sobre_creditos_txt': 'Feito com Python, Tkinter, Pillow e PyInstaller. Fontes Nunito, Manrope e Lato (SIL Open Font License). Fotos dos mapas: de autoria de Sheeerpha, tiradas no jogo. Brasões dos mapas: © Expansive Worlds / Avalanche Studios.',
        'sobre_aviso': 'Aviso',
        'sobre_aviso_txt': 'Projeto de fã, gratuito e de código aberto (licença MIT). Não é oficial nem tem '
                           'ligação com a Expansive Worlds ou a Avalanche Studios.',
        'sobre_pastas': 'Pastas do programa',
        'bt_pasta_backups': 'Backups',
        'bt_pasta_config': 'Configurações',
        'bt_pasta_logs': 'Logs',
        'cfg_acessibilidade': 'Acessibilidade',
        'cfg_tamanho_texto': 'Tamanho do texto',
        'cfg_daltonismo': 'Daltonismo',
        'dalt_nenhum': 'Nenhum',
        'dalt_protan': 'Protan (vermelho)',
        'dalt_deutan': 'Deutan (verde)',
        'dalt_tritan': 'Tritan (azul)',
        'dalt_acromato': 'Acromatopsia (cinza)',
        'dalt_desc_nenhum': 'Cores normais do programa.',
        'dalt_desc_protan': 'Protanopia ou protanomalia: o vermelho parece escuro e se confunde com verde e marrom. As cores viram azul, laranja e amarelo-oliva.',
        'dalt_desc_deutan': 'Deuteranopia ou deuteranomalia, o tipo mais comum: verde, vermelho e marrom se confundem. As cores viram azul, laranja e amarelo-oliva.',
        'dalt_desc_tritan': 'Tritanopia ou tritanomalia (raro): azul se confunde com verde, e amarelo com rosa. As cores viram verde-azulado, vermelho e magenta.',
        # ---- 1.0, etapa 4: saves, pastas, histórico e cache
        'link_historico': 'Histórico',
        'hist_titulo': 'Histórico deste save',
        'hist_reset': 'Resetou as missões de {mapas}',
        'hist_recomecar': 'Recomeçou a missão atual de {mapa}',
        'hist_voltar': 'Voltou {n} missão(ões) da história de {mapa}',
        'hist_restaurar_missoes': 'Restaurou as missões do backup de {quando}',
        'hist_backup_save': 'Fez um backup do save completo',
        'hist_restaurar_save': 'Restaurou o save completo do backup de {quando}',
        'hist_dos_backups': 'O que foi feito antes da versão 1.0 eu montei a partir dos backups que ainda existem, '
                            'então os itens mais antigos podem faltar.',
        'hist_vazio': 'Ainda não mexi em nada neste save. Tudo o que eu fizer aqui (resetar, voltar missões, '
                      'backups e restaurações) vai aparecer nesta lista.',
        'pasta_sumida': 'Não acho mais a pasta de um save que eu já conhecia: {pasta}. Ela pode ter sido apagada, '
                        'renomeada ou movida.',
        'link_esquecer': 'Esquecer esta pasta',
        'pasta_sem_save_dentro': 'Não achei nenhum save dentro dessa pasta. Procure a pasta "Avalanche Studios", que '
                                 'fica dentro de Documentos, e escolha ela (ou uma pasta dentro dela).',
        'pasta_varios_saves': 'Achei {n} saves dentro dessa pasta. Escolhi o jogado mais recentemente; para usar outro, '
                              'clique em "Trocar save".',
        'nao_encontrei_save_titulo': 'Não encontrei o save sozinho',
        'cartao_conta': 'Conta {id}',
        'origem_auto': 'achado automaticamente',
        'origem_manual': 'escolhido por você',
        'bt_trocar_save': 'Trocar save',
        'bt_fechar_trocar': 'Fechar a troca',
        'aviso_duas_plataformas': 'Este PC tem saves da Steam e da Epic. Você está mexendo no save da {plat}: depois, '
                                  'abra o jogo pela {plat}. Se você joga pela {outra}, troque o save antes.',
        'saves_comparar': 'Seus saves',
        'saves_comparar_mapa': 'Seus saves  ·  {mapa}',
        'saves_historia': 'história {c}/{t}',
        'saves_sem_mapa': 'sem este mapa',
        'saves_missoes': '{n} missões concluídas',
        'saves_este': 'este',
        'saves_usar': 'Usar este',
        'il_abra_jogo_pela': 'Abra o jogo pela {plat}',
        'cfg_limpar_cache': 'Limpar cache',
        'cache_titulo': 'Limpar cache',
        'cache_intro': 'Eu guardo algumas coisas só para abrir mais rápido. Limpar faz eu procurar tudo de novo; '
                       'não apaga nada importante.',
        'cache_apaga': 'O que é apagado',
        'cache_apaga_txt': 'Os nomes das missões que li do jogo instalado\nA pasta do jogo que eu tinha achado\n'
                           'A última consulta de versão nova\nAs pastas de save que eu achei sozinho (acho de novo '
                           'na hora)\nO que eu já te mostrei: na próxima vez que abrir, vai ser como a primeira vez '
                           '(boas-vindas, escolha do tema e tutoriais)',
        'cache_nao_apaga': 'O que NÃO é apagado',
        'cache_nao_apaga_txt': 'Seus saves e os backups\nIdioma, tema e acessibilidade\nAs pastas de save escolhidas '
                               'por você\nO histórico e os logs',
        'cache_quando': 'Use quando os nomes das missões estiverem errados, depois de mudar o jogo de lugar ou se a '
                        'lista de saves parecer estranha.',
        'cache_bt_limpar': 'Limpar cache',
        'cache_pronto': 'Cache limpo. Procurei os saves e o jogo de novo.',
        'cache_reinicia': 'Depois de limpar, eu fecho e abro de novo sozinho, como se fosse a primeira vez.',
        # ---- etapa 5 (1.0): verificação nova e aviso de atualização do jogo
        'dica_mapa_atualizado': 'Uma atualização do jogo mudou missões deste mapa depois que você as jogou.',
        'atualizacao_titulo': 'O jogo mudou as missões deste mapa',
        'atualizacao_texto': 'Uma atualização do jogo mudou {n} missão(ões) deste mapa depois que você as jogou (entraram etapas novas). O programa não mexe nessas missões, para não estragar o save.',
        'atualizacao_nada_volta': 'Por isso, aqui não dá para voltar missões. Se quiser recomeçar, use "Resetar tudo" neste mapa: o jogo cria as missões de novo, já na versão nova.',
        'atualizacao_algumas_voltam': 'Você ainda pode voltar as missões mais recentes. Para chegar antes dessas, use "Resetar tudo" neste mapa.',
        'atualizacao_usar_resetar': 'Usar "Resetar tudo" neste mapa',
        'reset_mapa_atualizado': 'Uma atualização do jogo mudou missões de {mapas}. Resetar é o jeito seguro: o jogo cria as missões de novo, já na versão nova.',
        'verif_estado_ok': 'Tudo pronto',
        'verif_estado_ok_texto': 'Nada está usando os arquivos do save. Pode seguir.',
        'verif_estado_impede': 'Precisa resolver antes',
        'verif_estado_impede_texto': 'Algo abaixo impede alterar o save agora. Resolva cada item (os botões ajudam); esta janela confere sozinha a cada 3 segundos e libera quando estiver tudo certo.',
        'verif_estado_atencao': 'Leia antes de seguir',
        'verif_estado_atencao_texto': 'Nada impede, mas os itens abaixo podem atrapalhar. Leia e, se estiver tudo bem, clique em "Li, pode seguir" (ou feche a janela) para continuar.',
        'verif_antes_impede_texto': 'Antes de alterar o save, resolva os itens abaixo.',
        'verif_antes_atencao_texto': 'Os itens abaixo podem atrapalhar. Leia antes de continuar.',
        'verif_ok_lista': 'Conferido: o jogo está fechado, nenhum programa está usando os arquivos do save, e nada está marcado como somente leitura.',
        'verif_sair_do_programa': 'Sair do programa',
        'verif_sair_confirmar': 'Fechar o programa agora? Nada foi alterado.',
        'bt_li_pode_seguir': 'Li, pode seguir',
        'verif_resolvido': 'Resolvido! Agora está tudo certo.',
        'verif_nao_fecha': 'Esta janela só fecha quando o problema for resolvido. Se preferir, use "Sair do programa".',
        'bt_ver_detalhes': 'Ver detalhes',
        'verif_dica_impede': 'Clique em "Ver detalhes" para ver o que fazer.',
        'verif_dica_atencao': 'Clique em "Ver detalhes" para ler os avisos, ou em "Li o aviso e quero continuar".',
        'item_titulo_jogo': 'O jogo está aberto',
        'item_titulo_em_uso': 'Arquivo do save em uso',
        'item_titulo_somente_leitura': 'Arquivos somente leitura',
        'item_titulo_nuvem': 'Save dentro de uma pasta na nuvem',
        'item_titulo_steam': 'Steam aberto',
        'item_titulo_epic': 'Epic Games Launcher aberto',
        'item_titulo_onedrive': 'OneDrive aberto',
        'item_titulo_googledrive': 'Google Drive aberto',
        'item_titulo_dropbox': 'Dropbox aberto',
        # ---- etapa 6 (1.0): tutoriais em 1ª pessoa, caixas no visual do app, guia do Defender
        'cx_sim': 'Sim',
        'cx_nao': 'Não',
        'cx_ok': 'OK',
        'intro_passo_1': 'BEM-VINDO',
        'intro_passo_2': 'PASSO 1',
        'intro_passo_3': 'PASSO 2',
        'intro_passo_4': 'PASSO 3',
        'intro_passo_5': 'MAPAS',
        'intro_passo_6': 'O QUE FAZER',
        'intro_passo_7': 'DEPOIS',
        'intro_titulo_1': 'Oi! Eu recomeço só o mapa que você quiser',
        'intro_texto_1': 'No jogo, resetar as missões apaga as de TODOS os mapas. Comigo você escolhe: eu recomeço só os mapas que você marcar (ou volto só algumas missões da história), e o resto continua como está.\n\nVou te mostrar a minha janela, de cima para baixo. Leva 1 minuto.',
        'intro_titulo_2': 'Primeiro, eu confiro tudo',
        'intro_texto_2': 'Antes de mexer no save, eu confiro se o jogo, o Steam ou outro programa está usando os arquivos. Com tudo certo, o passo 1 ganha um ✓ verde.\n\nSe algo atrapalhar, eu aviso na faixa de cima: clique em "{detalhes}" para ver o que é e como resolver.',
        'intro_titulo_3': 'Depois, confirme que é o seu save',
        'intro_texto_3': 'Eu acho o seu save sozinho (Steam ou Epic) e mostro o nível, o XP e o dinheiro do personagem. O selo "MAIS RECENTE" marca o save jogado por último.\n\nSe for ele, clique em "{e_este}". Se não, use "{trocar}" ou "{escolher_pasta}".',
        'intro_titulo_4': 'Um backup do save inteiro',
        'intro_texto_4': 'Antes da primeira mudança, eu guardo uma cópia de TODOS os arquivos do save. Você pode dar um apelido para reconhecer depois.\n\nSe o último backup tiver mais de {dias_velho} dias, eu sugiro fazer outro (mas deixo você seguir).',
        'intro_titulo_5': 'Escolha o mapa',
        'intro_texto_5': 'Clique no mapa na lista. A barrinha mostra quanto da história você já fez (ex.: "História 5/8"). Para achar rápido, use a busca ou o filtro "Com progresso".\n\nUm ⚠ ao lado do nome quer dizer que uma atualização do jogo mudou missões daquele mapa: eu explico tudo no painel.',
        'intro_titulo_6': 'Resetar tudo ou voltar missões',
        'intro_texto_6': 'No painel do mapa você escolhe: "Resetar tudo" (eu zero todas as missões do mapa) ou "Voltar missões da história" (eu volto só algumas, e você refaz a partir dali).\n\nNa dúvida, clique em "{qual_escolher}". Antes de eu mexer, feche o jogo.',
        'intro_titulo_7': 'Depois, é só jogar',
        'intro_texto_7': 'Abra o jogo pela plataforma do save (eu sempre lembro qual: STEAM ou EPIC). Se o Steam Cloud ou a Epic Cloud perguntar qual versão usar, escolha a LOCAL (deste computador).\n\nQuer ver isto de novo? É só clicar em "{ajuda}", no topo. Boa caçada!',
        'modos_passo_2': 'ATÉ ONDE VOLTAR',
        'modos_titulo_1': 'Recomeçar tudo ou só um pedaço',
        'modos_texto_1': '"Resetar tudo": eu zero TODAS as missões do mapa (história e secundárias), como num personagem novo.\n\n"Voltar missões da história": eu volto só algumas missões da história; as anteriores continuam feitas e você refaz a partir dali. Bom para uma missão que travou ou para jogar de novo uma parte.',
        'modos_titulo_2': 'Escolha até onde voltar',
        'modos_texto_2': 'Use − e +, clique ou arraste na linha do tempo (as setas do teclado e a rodinha do mouse também funcionam). Eu paro em cada missão que dá para escolher, mostro onde você vai recomeçar e pinto de laranja tudo o que volta.\n\nO máximo é o que você já fez naquele mapa.',
        'modos_titulo_3': 'Secundárias ligadas voltam junto',
        'modos_texto_3': 'Algumas secundárias só existem depois de certas missões da história. Se essas missões voltarem, eu volto as secundárias ligadas também, para o jogo não se perder.\n\nAs outras secundárias e os outros mapas não mudam. Eu mostro tudo antes de você confirmar.',
        'modos_titulo_4': 'Sempre com backup',
        'modos_texto_4': 'Antes de voltar ou resetar, eu faço um backup das missões sozinho. Se mudar de ideia, use "{restaurar}" no quadro "{desfazer}".\n\nAo refazer as missões, o jogo pode dar XP e dinheiro de novo.',
        'desfazer_titulo_1': 'Tem volta, sim',
        'desfazer_texto_1': 'No quadro "{desfazer}", lá embaixo, há dois botões:\n•  "{restaurar}": eu volto SÓ as missões, como estavam num backup. É o certo para desfazer um reset ou um "voltar missões".\n•  "{restaurar_save}": eu volto o save INTEIRO (dinheiro, armas, troféus, tudo). Use só se algo deu muito errado.\n\nEm "Histórico" você vê tudo o que eu já fiz neste save.',
        'desfazer_titulo_2': 'Escolha o backup',
        'desfazer_texto_2': 'Clique em "{restaurar}". Eu mostro os backups das missões: o 🔒 backup original sempre em cima e, abaixo, os outros, do mais novo para o mais antigo. Cada um diz por que foi feito (ex.: "Antes de resetar Te Awaroa").\n\nPara desfazer a última mudança, escolha o primeiro logo abaixo do 🔒.',
        'desfazer_titulo_3': 'Confira e confirme',
        'desfazer_texto_3': 'Embaixo, eu mostro cada mapa "Agora" e "Depois de restaurar". As linhas AMARELAS são as que vão mudar.\n\nSe estiver certo, clique em "Restaurar este backup" e confirme. Antes, eu guardo as missões de agora num backup, então dá para voltar atrás de novo.',
        'desfazer_titulo_4': 'O seu backup original 🔒',
        'desfazer_texto_4': 'Na primeira vez que você me usa, eu guardo as suas missões como estavam. Esse backup original fica PARA SEMPRE: a limpeza automática nunca apaga ele.\n\nPara deixar tudo como era: "{restaurar}" → a linha verde "🔒 Backup original", no topo → "Restaurar este backup".',
        'desfazer_titulo_5': 'Restaurar o save inteiro',
        'desfazer_texto_5': 'Clique em "{restaurar_save}" e escolha um backup completo (o apelido que você deu aparece na lista).\n\nAtenção: TUDO o que você jogou depois desse backup volta atrás, não só as missões. Antes, eu guardo o save de agora, por segurança.',
        'desfazer_titulo_6': 'Depois de restaurar',
        'desfazer_texto_6': 'Abra o jogo pela plataforma do save (STEAM ou EPIC). Se o Steam Cloud ou a Epic Cloud perguntar qual versão usar, escolha a LOCAL (deste computador); se escolher a da nuvem, a restauração é desfeita.\n\nPronto: tudo volta a ficar como estava no backup escolhido.',
        'guia_intro': 'Você só precisa fazer isto uma vez. Leva cerca de 1 minuto.',
        'guia_passo_5': 'Aplicativos bloqueados',
        'guia_passo_6': 'Se eu não estiver na lista',
        'guia_texto_1': 'Clique em "Abrir a Segurança do Windows", aqui embaixo: eu tento abrir direto na página certa (passo 4). Se não abrir, procure "Segurança do Windows" no menu Iniciar.',
        'guia_texto_2': 'Se abriu na tela inicial, clique em "Proteção contra vírus e ameaças" (o ícone de escudo).',
        'guia_texto_3': 'Role até "Proteção contra ransomware" e clique em "Gerenciar a proteção contra ransomware".',
        'guia_texto_4': 'Em "Acesso controlado a pastas", clique em "Permitir um aplicativo pelo Acesso controlado a pastas". Se o Windows perguntar se quer permitir alterações, clique em "Sim".',
        'guia_texto_5': 'Clique em "+ Adicionar um aplicativo permitido" e depois em "Aplicativos bloqueados recentemente". Procure {exe} na lista: ao lado aparecem o caminho, a data e a hora do bloqueio{quando}. Clique no + dessa linha e depois em "Já liberei, testar de novo".',
        'guia_quando': ' (o meu foi em {data}, às {hora})',
        'guia_texto_6': 'Não estou na lista? Clique em "+ Adicionar um aplicativo permitido" e em "Procurar todos os aplicativos". Copie a minha pasta (botão "Copiar", abaixo), cole na barra de endereço, lá em cima da janela que abriu, e aperte Enter. Clique em {exe} e em "Abrir".',
        'guia_caminho': 'A minha pasta (para colar na barra de endereço, no passo 6):',
        'guia_aviso_mover': '⚠  Se você me mudar de pasta depois, o Windows me bloqueia de novo e é preciso repetir isto.',
        'win_abrir': 'Abrir',
        'win_nome': 'Nome',
        # ---- etapa 6 (1.0): estilos (Aparência) e backup de todos os saves na primeira vez
        'cfg_aparencia': 'Aparência',
        'estilo_prancheta': 'Padrão',
        'estilo_lodge': 'Lodge',
        'estilo_rewind': 'Rewind',
        'estilo_diario': 'Diário',
        'estilo_desc_prancheta': 'Limpo e leve, como uma prancheta de missões. (Nunito / Manrope)',
        'estilo_minimalista': 'Minimalista',
        'estilo_desc_minimalista': 'Bem limpo: branco, cinza e preto, com letra fina. (Lato Light)',
        'estilo_desc_lodge': 'Cabana de caça: creme e latão no claro, quase preto no escuro. (Outfit)',
        'estilo_desc_rewind': 'Moderno, cinza frio e verde vivo, com cara de linha do tempo. (Space Grotesk)',
        'estilo_desc_diario': 'Diário de campo: papel, tinta e couro, com letra de livro. (Literata)',
        'todos_titulo': 'Primeira vez aqui? Comece com um backup',
        'todos_texto': 'Eu encontrei {n} save(s) neste computador. Antes de tudo, posso guardar uma cópia completa de cada um (todos os arquivos, de todas as plataformas). Não muda nada nos saves e leva poucos segundos.',
        'bt_backup_todos': 'Fazer backup de todos ({n})',
        'todos_fazendo': 'Fazendo os backups...',
        'todos_ok': 'Backup feito: {n} save(s), {tamanho}.',
        'todos_falhas': '{n} backup(s) feito(s), {f} falhou/falharam. Veja os logs.',
        'apelido_todos': 'Primeiro uso (backup de todos os saves)',
        'dalt_desc_acromato': 'Acromatopsia (vê em tons de cinza): as cores se separam pela claridade. O tema escuro costuma incomodar menos a vista.',
        'cfg_contraste': 'Alto contraste',
        'cfg_animacoes': 'Reduzir animações',
        'cfg_fonte_simples': 'Fonte simples (a do Windows)',
        'cfg_acess_dica': 'Os avisos sempre têm ícone e texto, nunca só a cor.',
        # etapa 7 (1.0): mensagens, balão, Hall da fama e janela ao fechar
        'balao_raro': 'Achado raro',
        'balao_dica': 'Dica',
        'hall_criacao': 'Ajuda com testes e sugestões',
        'hall_canal': 'Apoio ao canal',
        'hall_ver_canal': '▶ canal',
        'hall_fechar': 'Fechar',
        'fechar_janela': 'Até logo',
        'fechar_continuar': 'Continuar no app',
        'fechar_fechar': 'Fechar (Enter)',
        'fechar_rodape': 'versão {versao}  ·  feito por {autor}',
        'cfg_zoeira': 'Zoeira (mensagens engraçadas)',
        'cfg_zoeira_dica': 'Desligada, ficam só as mensagens que explicam.',
        'pronto_canal': '▶ Canal do Sherpa',
        # faixa com vários mapas (1.0)
        'banner_n_mapas': '{n} mapas',
        'banner_missoes_total': '{c} missões concluídas no total',
        # etapa 8 (1.0): atualização, sugestão, achados raros
        'atu_titulo': 'Versão nova',
        'atu_o_que_mudou': 'O que mudou',
        'atu_sem_notas': 'O Sherpa não escreveu notas para esta versão.',
        'atu_seguro': 'Eu baixo só do GitHub do projeto, confiro o arquivo e troco no mesmo lugar onde estou hoje. Seus saves, backups e configurações não mudam.',
        'atu_manual': 'Do jeito que estou rodando agora, não dá para eu me trocar sozinho: o botão abre a página para baixar.',
        'bt_atualizar_agora': 'Atualizar agora',
        'bt_abrir_pagina_baixar': 'Abrir a página para baixar',
        'bt_manter_versao': 'Manter esta versão',
        'atu_titulo_baixando': 'Atualizando',
        'atu_baixando': 'Baixando: {feito} de {total} MB',
        'atu_baixando_sem_total': 'Baixando: {feito} MB',
        'atu_conferindo': 'Conferindo e trocando o programa…',
        'atu_ver_github': 'Ver no GitHub',
        'link_ver_atualizar': 'Ver e atualizar',
        'sug_titulo': 'Enviar sugestão',
        'sug_sub': 'Ideia, erro, elogio ou reclamação: chega direto para o Sherpa. Ele lê tudo.',
        'sug_ideia': '💡 Ideia',
        'sug_erro': '🐞 Erro',
        'sug_elogio': '♥ Elogio',
        'sug_outro': 'Outro',
        'sug_placeholder': 'Conta aqui…',
        'sug_contato': 'Seu contato (opcional, só se quiser resposta): Discord, e-mail ou apelido',
        'sug_log': 'Mandar junto o registro do app (log), para ajudar a achar o problema. Ele não tem o seu nome, nem o nome do PC, nem a sua conta.',
        'bt_enviar': 'Enviar',
        'sug_enviando': 'Enviando…',
        'sug_vazio': 'Escreva alguma coisa antes de enviar.',
        'sug_github': 'O envio direto ainda não está ligado. Copiei o seu texto e vou abrir a página de problemas do GitHub: é só colar lá.',
        'sug_detalhes_erro': 'Detalhes do erro (vão junto):',
        'bt_enviar_erro': '📨 Enviar este erro',
        'link_sugestao': '💬 Enviar sugestão',
        'hall_achados': '🥚 Achados raros',
        'hall_achados_n': '{n} de {total}',
        'hall_achados_dica': 'Clique num ovinho dourado para ler de novo. Os com 🔒 ainda estão escondidos.',
        'balao_ver_colecao': 'Ver coleção ♥',
        'balao_novo': 'Novo',
        'balao_n_de': '{n} de {total}',
        'balao_psiu': 'Psiu',
        # 1.0: nome Mission Rewind e modo dev
        'subtitulo': 'Aplicativo que facilita para você, jogador, resetar e/ou voltar missões em mapas '
                     'específicos do jogo theHunter: Call of the Wild.',
        'titulo_avancar': 'Antes de avançar missões em {mapa} ({n})',
        'hist_avancar': 'Avançou {n} missão(ões) da história de {mapa} (modo dev)',
        # 1.0: escolher o tema na primeira vez
        'tema_escolha_titulo': 'Como você prefere ver?',
        'tema_claro': 'Claro',
        'tema_escuro': 'Escuro',
        'tema_escolha_texto': 'Clique na chave para trocar entre claro e escuro. Precisa de letras maiores, mais contraste ou cores para daltonismo? Fica em ⚙ Configurações, no canto de cima à direita.',
    },

    # =====================================================================
    'en': {
        'formato_data': '%m/%d/%Y',
        'titulo_janela': 'Mission Rewind  v{versao}',

        'faixa_erro': '⚠  Could not write to the Documents folder ({erro}).\n'
                      'Until this is solved, the program does not change anything.',
        'bt_como_liberar': 'How to allow it (step by step)',
        'bt_copiar_caminho': 'Copy program path',
        'bt_testar_de_novo': 'Done, test again',
        'dica_copiar': 'Tip: the "Copy program path" button copies the path above; in the window for choosing '
                       'the app, paste it into the "File name" box and click Open.',
        'nao_abriu_seguranca': 'Could not open it automatically. Search for "Windows Security" in the Start menu.',
        'caminho_copiado': 'Path copied:\n\n{caminho}',
        'tudo_certo': 'All set! The program can write now. You can use it normally.',
        'ainda_bloqueado': 'Still blocked. Check that you added the right program:\n\n{caminho}',
        'msg_acesso_controlado':
            'Windows blocked writing to the Documents folder.\n\n'
            'This is usually "Controlled folder access" (Windows Defender ransomware protection). '
            'To allow this program:\n\n'
            '1. Open "Windows Security" (search for it in the Start menu).\n'
            '2. Click "Virus & threat protection".\n'
            '3. Under "Ransomware protection", click "Manage ransomware protection".\n'
            '4. Click "Allow an app through Controlled folder access", then "Yes".\n'
            '5. Click "Add an allowed app" > "Browse all apps" and choose:\n'
            '{exe}\n\n'
            'Important: the permission is for the program in THIS location. If you move the program to another '
            'folder, you need to allow it again. Do not run the program from inside a .zip file: extract it first.',
        'nada_alterado': 'Nothing was changed in your save.',
        'detalhe_tecnico': 'Technical detail: {erro}',
        'erro_ao_gravar': 'Error while writing:\n\n{erro}',

        'rotulo_plataforma': 'Platform:',
        'plat_outra': 'Other',
        'rotulo_save': 'Save:',
        'bt_escolher_pasta': 'Choose folder...',
        'bt_procurar': 'Search again',
        'radio_nenhum': '{plat} (no save found)',
        'radio_um': '{plat} (1 save)',
        'radio_varios': '{plat} ({n} saves)',
        'aviso_varios_saves': '⚠  There are {n} {plat} saves on this PC. The most recent one is already selected; '
                              'check in the "Save" list that it is yours before resetting.',
        'aviso_outra_plataforma': 'This PC also has a save on {plat}. To use it, switch in "Platform".',
        'titulo_escolher_pasta': 'Choose the "Avalanche Studios" folder (inside Documents)',
        'pasta_sem_arquivo': 'This folder does not have the {arquivo} file.',
        'pasta_slots': 'This is a "slots" folder (the game\'s own backup copy). Choose the main save folder, one '
                       'level above "slots".',
        'nao_li_save': 'Could not read the save: {erro}',
        'steam_cloud_ativo': 'Steam Cloud on',
        'n_backups': '{n} missions backup(s)',
        'nenhum_backup_ainda': 'No missions backups yet',
        'n_backups_save': '{n} full save backup(s)',
        'nenhum_backup_save': '⚠ No full save backup yet',
        'data_desconhecida': 'unknown date',
        'jogado_em': 'played on {quando}',
        'save_descricao': 'Account {id}  —  {quando}   ({pasta})',
        'save_nome_curto': '{plat} - account {id} ({quando})',

        'col_mapa': 'Map',
        'col_concluidas': 'Completed missions',
        'col_andamento': 'In progress',
        'col_total': 'Total',
        'sufixo_resetado': 'Missions reset',
        'mapa_desconhecido': 'Unknown map (key {chave})',
        'dica_selecao': 'Select a map (or several, holding Ctrl) and click "Reset missions".',
        'bt_resetar': 'Reset missions of the selected map(s)',
        'bt_restaurar': 'Restore missions backup...',
        'bt_abrir_pasta': 'Open folder',
        'rotulo_linha_missoes': 'Missions:',
        'rotulo_linha_save': 'Full save:',
        'bt_backup_save': '💾  Back up the full save',
        'bt_restaurar_save': 'Restore full save...',
        'como_funciona': 'How it works: the missions of the chosen map are removed from the save. The next time '
                         'you enter that map, the game creates its missions from scratch. Other maps do not '
                         'change. A backup is made automatically before any change.\n'
                         'Before using: close the game. If you use Steam Cloud or Epic Cloud and a sync conflict '
                         'warning shows up when opening the game, choose the LOCAL version (this computer).',
        'bt_apoiar': '☕  Support the project',

        'jogo_aberto': 'theHunter: Call of the Wild is open.\n\nClose the game completely and try again.',
        'nenhum_save_escolhido': 'No save selected.',
        'ja_resetados': 'The missions of this map (these maps) are already reset. The game creates the missions '
                        'from scratch when you enter the map.',
        'linha_detalhe': '  • {nome}: {c} completed, {a} in progress, {t} in total',
        'ignorados': '(Skipped, already reset: {nomes})',
        'nao_foi_possivel_resetar': 'Could not reset.\n\n{texto}\n\nThe save was not changed.',
        'sem_backups': 'There are no backups of this save yet.',
        'sem_backups_explica': 'There are no backups of this save yet.\n\n'
                               'The program makes a backup automatically before each reset.',

        'rest_titulo': 'Restore missions backup',
        'rest_intro': 'Each backup is a copy of your missions save, made automatically before a reset or a '
                      'restore. Restoring brings the mission progress of ALL maps back to how it was at that '
                      'moment.',
        'rest_passo1': '1. Choose the backup (the most recent is at the top):',
        'col_data': 'Date',
        'col_hora': 'Time',
        'col_motivo': 'Backup reason',
        'rest_passo2': '2. Check how each map will look (yellow rows are the ones that will change):',
        'col_agora': 'Now',
        'col_depois': 'After restoring',
        'bt_restaurar_este': '3. Restore this backup',
        'bt_abrir_pasta_backup': 'Open this backup\'s folder',
        'bt_fechar': 'Close',
        'txt_sem_missoes': 'no missions in the save',
        'txt_resetado': 'reset (0 of {t})',
        'txt_progresso': '{c} of {t} completed, {a} in prog.',
        'backup_ilegivel': 'This backup could not be read: {erro}',
        'nenhum_muda': 'No map changes: this backup is the same as the current save.',
        'n_mudam': '{n} map(s) will change if you restore this backup.',
        'confirmar_restaurar': 'Save: {save}\n\nRestore the backup from {quando}?\n({titulo})\n\n'
                               'The missions of all maps go back to the "After restoring" column.\n'
                               'The current save is also backed up first, so you can go back.',
        'nao_foi_possivel_restaurar': 'Could not restore.\n\n{texto}',
        'backup_restaurado': 'Backup restored.',
        'titulo_reset': 'Before resetting {nomes}',
        'titulo_restauracao': 'Before restoring the backup from {quando}',
        'titulo_backup': 'Backup',

        'apoio_titulo': 'Support the project',
        'em_breve': '(coming soon)',

        'erro_jogo_aberto': 'The game is open. Close theHunter: Call of the Wild and try again.',
        'erro_mapa_ausente': 'The map {mapa} has no missions in this save.',
        'erro_incompleto': 'The missions file is incomplete.',
        'erro_tabela': 'The map table in the file is corrupted or in an unexpected format (code {codigo}).',
        'erro_nao_e_save': 'This file does not look like a COTW missions save.',
        'erro_descompactar': 'Could not decompress the missions file (it may be corrupted).',
        'erro_tamanho': 'The size recorded in the file does not match its content.',
        'erro_formato': 'The file content is not in the expected format.',
        'erro_conferencia': 'The safety check failed: the generated file is not as expected (code {codigo}). '
                            'Nothing was changed.',
        'erro_backup_diferente': 'The backup does not match the original. Nothing was changed.',

        'erro_copia_save': 'The save copy does not match the original. Nothing was changed.',
        'erro_backup_save_invalido': 'This full save backup is incomplete or damaged.',
        'erro_pasta_em_uso': 'Could not swap the save folder (it may be open in File Explorer or in another '
                             'program). Close it and try again. The save is unchanged.'
                             '\n\nTechnical detail: {erro}',
        'titulo_save_manual': 'Backup made by you',
        'titulo_save_antes_restaurar': 'Before restoring the save from {quando}',
        'titulo_save_sobra': 'Previous save kept from an interrupted restore',
        'erro_desfazer_falhou': 'The restore failed halfway and the program could not undo it by itself.\n\n'
                                'Your previous save was NOT lost: it is kept in this folder:\n{pasta}\n\n'
                                'Do not delete that folder. Close Steam, OneDrive and File Explorer and open the '
                                'program again: it keeps that folder as a backup automatically.\n\n'
                                'Technical detail: {erro}',
        'backup_protegido': '🔒 the oldest, never deleted',
        'limite_backups': 'Up to {n} backups are kept. Beyond that, the oldest one is deleted automatically, except '
                          'the first one (🔒), which is always kept.',
        'backup_save_ok': 'Full save backup created!\n\n{arquivos} files ({tamanho}).\n\n{pasta}',
        'nao_foi_possivel_backup_save': 'Could not back up the full save.\n\n{texto}',
        'sugerir_backup_save': 'This save has no full backup yet.\n\n'
                               'Before changing the save, we recommend making a full backup: it keeps ALL the save '
                               'files, not just the missions.\n\n'
                               'Yes: make the full backup now and continue.\n'
                               'No: continue without the full backup.\n'
                               'Cancel: go back.',
        'sem_backups_save': 'There is no full save backup yet.\n\n'
                            'Use the "{bt}" button to create one.',
        'rest_save_titulo': 'Restore full save',
        'rest_save_intro': 'Each full backup is a copy of the ENTIRE save folder (missions, animals, weapons, money, '
                           'trophies, everything). Restoring brings the whole save back to how it was at that moment: '
                           'all progress made after that, in any part of the game, will be lost.\n'
                           'Before restoring, the current save is also kept in a full backup, so you can go back.',
        'col_tamanho': 'Size',
        'bt_restaurar_save_este': 'Restore this backup',
        'confirmar_restaurar_save': 'Save: {save}\n\nRestore the FULL save from the backup of {quando}?\n({titulo})\n\n'
                                    'ALL save files go back to how they were at that moment, not just the missions. '
                                    'The current save is kept in a full backup first.',
        'save_restaurado': 'Full save restored.',
        'nome_instrucoes_save': 'HOW TO RESTORE MANUALLY.txt',
        'instrucoes_save': 'HOW TO RESTORE THE FULL SAVE MANUALLY\n'
                           '======================================\n\n'
                           'The easiest way is the program\'s "Restore full save..." button.\n'
                           'If you prefer to do it by hand:\n\n'
                           '1. Close the game (and, if possible, Steam or the Epic Games Launcher).\n'
                           '2. In this folder, choose the backup you want to bring back. Each name has the date and time.\n'
                           '3. Inside it, open the "{subpasta}" folder. It is a copy of your entire save folder.\n'
                           '4. To be safe, rename the current save folder (for example, add "_old" to the end of the\n'
                           '   name). The save folder is:\n'
                           '   {pasta_jogo}\n'
                           '5. Copy the "{subpasta}" folder from the backup to the same place and rename it to the\n'
                           '   original name of the save folder (the account number).\n'
                           '6. Open the game. If a cloud conflict warning shows up (Steam Cloud / Epic Cloud),\n'
                           '   choose the LOCAL version.\n'
                           '7. If everything is fine, you can delete the "_old" folder.\n',

        'aviso_texto': 'This program was made by a player, independently. It is free and open source: {link}\n\n'
                       'It is NOT official and it may have bugs. So, before any change to your save, we recommend '
                       'making a full backup of the save using the program\'s own "{bt_backup}" option.\n\n'
                       'The program changes ONLY the mission progress of the maps you choose. It does not change your '
                       'profile, money, skills, perks, weapons, animals, trophies or anything else.',
        'link_em_breve': '(the GitHub link will be added soon)',
        'aviso_entendi': 'Got it',

        'bt_ajuda': '❔  How to use',
        'intro_titulo': 'How to use',
        'intro_voltar': '←  Back',
        'intro_proximo': 'Next  →',
        'intro_comecar': 'Let\'s go!',
        'intro_pagina': '{n} of {total}',

        'verif_titulo': 'Check before you start',
        'verif_explicacao': 'To avoid errors and lost progress, the program checks whether another program could '
                            'interfere with editing the save. Programs such as Steam, Epic, OneDrive and Google Drive '
                            'may be using or syncing the files at the same time. This can block the change or '
                            'overwrite the save with an old version from the cloud.\n'
                            'This check happens only on your computer: nothing is sent to the internet.',
        'verif_tudo_pronto': '✔  All set: nothing should get in the way.',
        'verif_impede': '⛔  Needs fixing',
        'verif_atencao': '⚠  Heads-up',
        'bt_ver_verificacao': 'View check',
        'bt_verificar_de_novo': 'Check again',
        'bt_continuar': 'Continue',
        'bt_continuar_mesmo_assim': 'Continue anyway',
        'bt_cancelar': 'Cancel',
        'confirmar_continuar_risco': 'Continuing anyway may make the change fail or be undone by the cloud.\n\n'
                                     'The program always makes a backup first and undoes everything if something '
                                     'goes wrong halfway, but the risk exists.\n\nContinue?',
        'item_jogo': 'The game is open. Close the game normally (from the game menu) and click "Check again".',
        'item_em_uso': 'Save files are being used by: {programa}. Close that program and click "Check again".',
        'item_somente_leitura': '{n} file(s)/folder(s) of the save or of the backups are marked as "read-only". '
                                'This can prevent swapping or cleaning up the files.',
        'item_nuvem': 'The save folder is inside {servico}. It may lock files while syncing or bring back an old '
                      'version.',
        'item_steam': 'Steam is open. It usually does not interfere, but Steam Cloud may sync the save when the game '
                      'opens or closes.',
        'item_epic': 'Epic Games Launcher is open. Epic Cloud may sync the save.',
        'item_onedrive': 'OneDrive is open and may be syncing the files.',
        'item_googledrive': 'Google Drive is open and may be syncing the files.',
        'item_dropbox': 'Dropbox is open and may be syncing the files.',
        'bt_fechar_steam': 'Close Steam',
        'bt_fechar_epic': 'Close Epic',
        'bt_fechar_onedrive': 'Close OneDrive',
        'bt_reabrir_onedrive': 'Reopen OneDrive',
        'bt_fechar_googledrive': 'Close Google Drive',
        'bt_fechar_dropbox': 'Close Dropbox',
        'bt_corrigir': 'Fix',
        'fechando': 'Closing {programa}… please wait.',
        'nao_fechou': '{programa} did not close by itself. Click its icon near the Windows clock (bottom right '
                      'corner) and choose "Quit"/"Exit".',
        'nao_achei_programa': 'Could not find {programa} to close it. Close it from its icon near the Windows clock.',
        'corrigidos': '"Read-only" mark removed from {n} item(s). The file contents did not change.',
        'perguntar_reabrir_onedrive': 'OneDrive was closed by the check. Do you want to open it again now, so '
                                      'syncing continues?',
        'aviso_limpeza_falhou': '⚠ {n} old backup(s) could not be deleted right now. This does not affect use; the '
                                'program tries again later (details in the log).',
        'aviso_sobra_guardada': 'A temporary folder from a previous restore was found. It was kept as a full backup '
                                '("{titulo}").',
        'aviso_sobra_falhou': '⚠ A temporary folder from a previous restore could not be kept right now (details in '
                              'the log). This does not prevent use.',

        'erro_titulo': 'Something went wrong',
        'erro_causa_encontrada': 'Cause found:',
        'erro_causas_possiveis': 'Possible causes:',
        'bt_copiar_detalhes': 'Copy details',
        'detalhes_copiados': 'Details copied. Paste them (Ctrl+V) into your report or GitHub "Issue".',
        'bt_logs': '📄  Logs',
        'bt_abrir_pasta_logs': 'Open logs folder',
        'sem_logs': 'There are no logs yet.',
        'causa_somente_leitura': 'The file or folder is marked as "read-only": {caminho}',
        'causa_em_uso': 'The file or folder is being used by: {programas}',
        'causa_nuvem': 'The folder is inside {servico}, which may be syncing or locking the files.',
        'causa_cfa_confirmado': 'Windows Defender recorded a block of this program ("Controlled folder access").',
        'causa_cfa_possivel': 'Windows Defender "Controlled folder access" is on and may have blocked writing.',
        'causa_desconhecida': 'Another program may have held the files for a few moments (OneDrive, Steam, '
                              'antivirus or File Explorer). Close them and try again.',

        'nome_leia_me': 'README.txt',
        'leia_me_pasta': 'Folder of the program "Mission Rewind".\n\n'
                         'This is where the automatic backups of the missions file (missions_missiondata_adf)\n'
                         'are kept, made before each reset or restore, separated by save.\n\n'
                         'To bring a backup back, use the program\'s "Restore missions backup..." button.\n'
                         'If you prefer to do it by hand: close the game and copy the missions_missiondata_adf\n'
                         'file from inside the backup folder into the game\'s save folder.\n\n'
                         'This folder is hidden so it does not clutter your Documents folder.\n'
                         'You may delete old backups if you want.\n',
        # ---- new look (0.9.7): window in 4 steps
        'cabecalho': 'Mission Rewind',
        'link_como_usar': 'How to use',
        'link_logs': 'Logs',
        'link_detalhes': 'details',
        'bt_tema_escuro': '☾  Dark theme',
        'bt_tema_claro': '☀  Light theme',
        'status_ok': '●  All set: nothing is using the save files',
        'status_avisos': '●  {n} warning(s) before you start',
        'status_impede': '●  {n} problem(s) prevent changes',
        'credito': 'Made by {autor}  ·  v{versao}',
        'pilula_apoiar': 'Like it? Support the project',
        'update_disponivel': 'New version available: {versao}',
        'link_baixar': 'Download',
        'link_agora_nao': 'Not now',
        'passo1_titulo': 'Choose the save',
        'passo1_resumo': '{plat}  ·  account {id}  ·  {quando}',
        'link_trocar': 'Change',
        'link_escolher_pasta': 'Choose folder',
        'link_procurar': 'Search again',
        'nao_encontrei_save': 'Click "Choose folder" and pick the "Avalanche Studios" folder, inside Documents. I '
                              'look for the save in there and remember it from then on.',
        'passo2_titulo': 'Back up the full save',
        'recomendado': '(recommended)',
        'passo2_sub': 'Keeps a copy of ALL the save files, not just the missions. It takes a few seconds.',
        'passo2_feito': 'Backup made {quando}  ·  {tamanho}',
        'hoje_as': 'today at {hora}',
        'ontem_as': 'yesterday at {hora}',
        'dia_as': 'on {data} at {hora}',
        'link_fazer_outro': 'Make another',
        'passo3_titulo': 'Choose the maps you want to start over',
        'passo3_sub': 'Tick one or more. The bar shows how far you have got in the missions of each map.',
        'passo3_sem_save': 'Choose a save in step 1 to see the maps.',
        'passo3_vazio': 'This save has no missions in any map yet.',
        'mapa_resetado_curto': '↺ reset',
        'dica_mapa': '{c} completed  ·  {a} in progress  ·  {t} in total',
        'dica_mapa_resetado': 'Missions reset ({t} in total). They start from scratch when you enter this map in the '
                              'game.',
        'passo4_titulo': 'Reset',
        'bt_resetar_nenhum': 'Reset',
        'bt_resetar_um': 'Reset 1 map',
        'bt_resetar_varios': 'Reset {n} maps',
        'passo4_resumo': '{nomes}. Other maps do not change.',
        'conjuncao_e': ' and ',
        'link_restaurar_missoes': 'Restore missions',
        'link_restaurar_save': 'Restore full save',
        'link_pasta_backups': 'Backups folder',
        'selecione_mapa': 'Tick the map you want to reset in the list (step 3).',
        'aviso_usar_faixa': 'Windows is blocking the program. Use the yellow notice at the top of the window to '
                            'allow it.',
        'confirmar_reset': 'Save: {save}\n\nReset ALL missions of:\n\n{detalhes}\n\n'
                           'The mission progress of this map (these maps) will be lost. Other maps do not change.\n'
                           'A backup is made first, and you can undo it with "Restore missions".\n\n'
                           'Continue?',
        'reset_ok': 'Done! Missions reset:\n\n{nomes}\n\n'
                    'Now open the game. If Steam Cloud or Epic Cloud asks which version to use, choose the LOCAL one '
                    '(this computer). When you enter this map, its missions start from scratch.\n\n'
                    'A backup was made first. To undo, use "Restore missions".',
        'erro_pos_gravacao': 'After writing, the file is not as expected. Use "Restore missions".',

        'faixa_titulo_cfa': 'Windows is preventing the program from saving files',
        'faixa_bloqueio': 'The Windows Defender "Controlled folder access" protection is blocking the Documents '
                          'folder, where your save is. Nothing was changed. Allow the program once and you are done: '
                          'it takes about 1 minute.',
        'faixa_titulo_erro': 'Could not write to the Documents folder',
        'faixa_erro_causa': '{causa}\nUntil this is solved, the program does not change anything.',
        'bt_abrir_seguranca': '↗  Open Windows Security',
        'guia_titulo': 'Allow the program in Windows Defender',
        'guia_contador': 'STEP {n} OF {total}',
        'guia_passo_1': 'Open Windows Security',
        'guia_passo_2': 'Virus & threat protection',
        'guia_passo_3': 'Ransomware protection',
        'guia_passo_4': 'Allow an app',
        'bt_copiar': 'Copy',
        'copiado': '✓ Copied! Now just paste it (Ctrl+V).',
        'win_seguranca': 'Windows Security',
        'win_melhor': 'BEST MATCH',
        'win_inicio': 'Home',
        'win_virus': 'Virus & threat protection',
        'win_conta': 'Account protection',
        'win_firewall': 'Firewall & network protection',
        'win_aplicativos': 'App & browser control',
        'win_seguranca_rapida': 'Security at a glance',
        'win_ransomware_titulo': 'Ransomware protection',
        'win_ransomware': 'Manage ransomware protection',
        'win_cfa': 'Controlled folder access',
        'win_ligado': 'On',
        'win_historico': 'Block history  ·  Protected folders',
        'win_permitir': 'Allow an app through Controlled folder access',
        'win_adicionar': 'Add an allowed app',
        'win_recentes': 'Recently blocked apps',
        'win_procurar': 'Browse all apps',

        'aviso_titulo': 'Before you start',
        'aviso_intro': 'This program was created by a player, independently. It is free, open source and NOT '
                       'official.',
        'aviso_ponto_1': 'It changes ONLY the missions of the maps you choose. Profile, money, skills, weapons, '
                         'animals and trophies do not change.',
        'aviso_ponto_3': 'It may have bugs. Before changing the save, we recommend backing up the full save '
                         '("{bt_backup}") and closing the game.',
        'aviso_apoio': 'The program is free and always will be. If it helps you, please consider supporting the '
                       'project.',
        'bt_apoiar_curto': '☕  Support',
        'aviso_github': 'Open source on GitHub',
        'bt_backup_agora': 'Back up now',

        'apoio_pergunta': 'Do you like {programa}?',
        'apoio_texto': 'It is free and made by a player for the theHunter: Call of the Wild community. If it helped '
                       'you, any amount helps keep the project alive.',
        'apoio_bmc_sub': 'Card or PayPal  ·  worldwide',
        'apoio_livepix_sub': 'Pix  ·  Brazil',
        'apoio_sem_dinheiro': 'No money to spare? This helps too:',
        'apoio_estrela': '⭐ star on GitHub',
        'apoio_compartilhar': 'share with friends',
        'apoio_erros': 'report bugs',
        'apoio_obrigado': 'Thank you! ♥  — {autor}',
        'apoio_link_copiado': 'Link copied! Paste it to your friends.',

        'intro_pular': 'Skip tutorial',
        'il_mantem': '✓ stays the same',
        'il_recomeca': '↺ starts over',
        'il_clique_caixinha': 'Click the box to tick the map',
        'il_abra_jogo': 'Open the game normally',
        'il_local': 'Cloud asked? Choose the LOCAL version',
        'il_entre_mapa': 'Enter the map: missions start from scratch',
        # ---- 0.9.8
        'passo_verif_titulo': 'Check before you start',
        'link_verificar_de_novo': 'Check again',
        'status_bloqueado': '●  Windows is blocking the program: see the yellow notice above',
        'bt_novo_backup': '💾  Make a new backup',
        'link_marcar_todos': 'Tick all',
        'link_desmarcar_todos': 'Untick all',
        'desfazer': 'Need to undo?',
        'link_como_desfazer': 'How does it work?',
        'desfazer_sub': 'Changed your mind or something went wrong? You can go back. Choose what you want to bring '
                        'back:',
        'bt_restaurar_missoes': '↺  Restore missions',
        'desc_restaurar_missoes': 'Brings ONLY the missions back to how they were in an automatic backup. Includes '
                                  'the original backup 🔒, from before the first use.',
        'bt_restaurar_save_curto': '↺  Restore full save',
        'desc_restaurar_save': 'Brings the WHOLE save (everything in the game) back to how it was in a full backup '
                               'you made.',
        'espaco_backups': 'Backups use {tamanho}',
        'agradecimento': 'Many thanks to the friends who helped with tests, feedback and suggestions',
        'backup_original': 'Original backup (before the first use)',
        'rest_original_nota': '🔒 The original backup keeps your missions as they were before you used the program '
                              'for the first time. It is never deleted.',
        'backup_protegido_save': '🔒 protected (up to {dias} days)',
        'limite_backups_save': 'Up to {n} full backups are kept. The oldest one stays protected (🔒) for up to '
                               '{dias} days; after that, the protection moves to the next one. The most recent backup '
                               'is never deleted.',
        'aviso_ponto_2': 'It makes a backup on its own before every change and keeps the ORIGINAL backup of your '
                         'missions, from before the first use, FOREVER. You can undo whenever you want.',

        'conf_janela': 'Confirm the reset',
        'conf_titulo_um': 'Reset the missions of 1 map?',
        'conf_titulo_varios': 'Reset the missions of {n} maps?',
        'conf_save': 'Save: {save}',
        'conf_hoje': 'today: {c} of {t} completed',
        'conf_zero': 'starts from scratch',
        'conf_mais': '+ {n} more map(s)',
        'conf_outros': 'The other {n} map(s) do not change.',
        'conf_backup': 'A missions backup is made first, automatically.',
        'conf_desfazer': 'Changed your mind later? Use "{restaurar}" in the "Need to undo?" box.',
        'conf_sim_um': '↺  Yes, reset 1 map',
        'conf_sim_varios': '↺  Yes, reset {n} maps',

        'pronto_janela': 'Done!',
        'pronto_titulo_um': 'Done! The missions of 1 map were reset.',
        'pronto_titulo_varios': 'Done! The missions of {n} maps were reset.',
        'pronto_sub': 'The other maps stay as they were, and a backup was kept.',
        'pronto_agora': 'What to do now',
        'pronto_outros': 'Reset other maps',
        'pronto_desfazer': 'Undo this reset',

        'apelido_janela': 'Full save backup',
        'apelido_titulo': 'Give this backup a name?',
        'apelido_texto': 'Optional: a name helps you recognize this backup later, when restoring. You can leave it '
                         'blank.',
        'apelido_exemplo': 'Example: before resetting Yukon, before buying the DLC…',
        'apelido_fazer': '💾  Back up',

        'intro_ultimo_botao': 'Get started!',
        'il_verif_1': 'Game closed',
        'il_verif_2': 'Nothing is using the save files',
        'il_verif_3': 'Steam open: usually not a problem',

        'desfazer_janela': 'How to undo',
        'desfazer_ultimo_botao': 'Got it',
        'desfazer_passo_1': 'HOW TO UNDO',
        'desfazer_passo_2': 'RESTORE MISSIONS · 1',
        'desfazer_passo_3': 'RESTORE MISSIONS · 2',
        'desfazer_passo_4': 'ORIGINAL BACKUP',
        'desfazer_passo_5': 'FULL SAVE',
        'desfazer_passo_6': 'AFTER RESTORING',
        'il_amarelo': 'Yellow = will change',
        'il_original_sempre': '🔒 Always at the top, never deleted',
        'il_apelido_exemplo': 'before the DLC',
        'il_save_aviso': 'Everything played after this backup goes back',
        'il_restaurado': 'Everything is back as it was in the backup',

        # ---- 0.9.9
        'p1_titulo': 'Check',
        'p2_titulo': 'Your save',
        'p3_titulo': 'Full backup',
        'p4_titulo': 'Choose the map',
        'p5_titulo_um': 'What to do on this map?',
        'p5_titulo_varios': 'What to do on these maps?',
        'p5_travado': 'Complete the steps at the top',
        'p5_travado_sub': 'Each step unlocks the next one, so nothing important is skipped.',
        'p5_travado_texto': 'In the bar at the top, from left to right: check the verification, confirm your save '
                            'and make (or confirm) the full backup. Then choose a map in the list: this panel shows '
                            'the options for it.',
        'p5_escolha': 'Choose a map',
        'p5_escolha_sub_resetar': 'Tick one or more maps in the list on the left.',
        'p5_escolha_sub_voltar': 'Click a map in the list on the left.',
        'voltar_escolha_mapa': 'Click a map in the list on the left to see which story mission you are on and how '
                               'many you can go back.',
        'bt_li_aviso': 'I read the warning, continue',
        'bt_ver_o_que_fazer': 'See what to do',
        'status_avisos_aceitos': '●  Warnings read: you can continue',
        'selo_mais_recente': 'MOST RECENT',
        'selo_nao_recente': 'not the most recent',
        'bt_e_este_save': 'Yes, this is my save',
        'save_confirmado': 'Save confirmed',
        'st_nivel': 'Level',
        'st_xp': 'XP',
        'st_dinheiro': 'Money',
        'st_missoes': 'Missions',
        'p3_obrigatorio': 'Required before changing missions: a copy of the WHOLE save, so you can go back if '
                          'needed.',
        'passo2_velho': 'Your last full backup is {dias} days old  ·  {tamanho}. We recommend making a new one.',
        'p3_velho_aceito': 'Using the {dias}-day-old backup  ·  {tamanho}',
        'link_continuar_backup_velho': 'Continue with the {dias}-day-old one',
        'link_fazer_novo': 'Make a new backup',
        'backup_obrigatorio': 'Before changing missions you need a full save backup (step 3).\n\n'
                              'Make the backup now?',
        'passo4_nenhum': 'Tick at least one map in the list (step 4).',
        'hist_n': 'Story {c}/{t}',
        'missoes_c_de_t': '{c} of {t} missions completed',
        'voce_esta_em': 'You are on: {nome}  ·  story mission {n} of {t}',
        'historia_concluida': 'Story completed ✓  ·  {t} missions',
        'historia_concluida_curto': 'Story completed',
        'mapa_zerado_banner': 'Missions already reset: the game rebuilds them when you enter the map.',
        'mapas_marcados_resumo': '{n} maps ticked  ·  {c} missions completed in total',
        'modo_resetar': 'Reset everything',
        'modo_resetar_sub': 'Clears all missions on this map (story and side).',
        'modo_resetar_sub_varios': 'Clears all missions on the ticked maps (story and side).',
        'modo_voltar': 'Go back story missions',
        'modo_voltar_sub': 'Goes back a few missions and you replay from there.',
        'link_qual_escolher': 'Which one? See the difference',
        'quantas_voltar': 'How many missions back?',
        'de_no_maximo': 'up to {n}',
        'recomecar_em': 'You will restart at',
        'missao_n_de': 'story mission {n} of {t}',
        'tambem_voltam': '{n} side missions linked to these also go back:',
        'tambem_volta_uma': '1 side mission linked to these also goes back:',
        'nenhuma_secundaria': 'No side mission goes back with them.',
        'outras_nao_mudam': 'Other side missions and other maps do not change.',
        'historia_de': '{mapa} story',
        'n_de_t_concluidas': '{c} of {t} completed',
        'tag_recomeca': 'restart here',
        'tag_volta': 'goes back',
        'tag_voce_esta': 'you are here',
        'missao_historia_n': 'Story mission {n}',
        'missao_sem_nome': 'Side mission',
        'voltar_sem_dados': 'This map does not have the information needed to go back missions yet. Use "Reset '
                            'everything" if you want to start over.',
        'voltar_comeco': 'You are still on the first story mission of this map: there is nothing to go back.',
        'voltar_mudou': 'The missions on this map changed in a game update after you played them, so going back is '
                        'not safe. Use "Reset everything" if you want to start over.',
        'voltar_limite': 'You can go back at most {n}: before that there are missions that changed in a game update.',
        'voltar_limite_primeira': 'You can go back at most {n}: the first mission of the map cannot go back (the game '
                                  'already changes it when you enter the map).',
        'voltar_mudou_primeira': 'You cannot go back here: the first mission of the map cannot go back (the game '
                                 'already changes it when you enter the map). Use "Reset everything" to start over.',
        'voltar_zerado': 'The missions on this map are already reset: there is nothing to go back.',
        'nomes_sem_jogo': 'Mission names come from the game installed on your PC, which was not found.',
        'link_escolher_jogo': 'Choose the game folder',
        'titulo_escolher_jogo': 'Choose the game folder (the one with the archives_win64 folder)',
        'pasta_jogo_invalida': 'This does not look like the game folder. Choose the "theHunterCotW" folder, which '
                               'has the "archives_win64" folder inside.',
        'bt_voltar_nenhum': '⏪  Go back missions',
        'bt_voltar_1': '⏪  Go back 1 mission on {mapa}',
        'bt_voltar_n': '⏪  Go back {n} missions on {mapa}',
        'bt_recomecar_atual': '↺  Restart the current mission on {mapa}',
        'nao_mostrar_mais': 'Don\'t show automatically again (still available from the link in the window)',
        'zero_explica': '0 = restarts only the mission you are on, from the beginning (good for a stuck mission).',
        'do_comeco': '  ·  from the start',
        'confv_titulo_0': 'Restart the current mission?',
        'titulo_recomecar': 'Before restarting the current mission on {mapa}',
        'acao_voltar_aviso': 'A backup is made first. When you replay missions, the game may give XP and money again.',
        'acao_resetar_aviso': 'A backup is made first. Other maps do not change.',
        'mapas_marcados': 'Ticked maps',
        'chip_mapa': '{nome}  ·  {c}/{t} missions',
        'nenhum_mapa_marcado': 'Tick one or more maps in the list on the left (the boxes).',
        'oque_acontece': 'What happens',
        'oque_acontece_txt': 'All missions on these maps go back to the start, like a new character. You start the '
                             'story from scratch when you enter the map.',
        'oque_nao_muda': 'What does NOT change',
        'oque_nao_muda_txt': 'Other maps, your level, XP, money, weapons and trophies. A missions backup is made '
                             'first, and you can undo whenever you want.',
        'dica_voltar': 'Only want to replay some missions instead of everything? Choose "Go back story missions".',
        'desfazer_sempre': 'Always available  ·  the original backup 🔒 is never deleted',
        'confv_titulo': 'Go back {n} missions?',
        'confv_titulo_1': 'Go back 1 mission?',
        'confv_de': 'Today you are on',
        'confv_para': 'You will restart at',
        'confv_sec': 'Also going back (linked to these missions): {nomes}.',
        'confv_outros': 'Other missions and other maps do not change.',
        'confv_xp': 'When you replay missions, the game may give XP and money again.',
        'confv_sim': 'Go back missions',
        'prontov_titulo': 'Done! Missions went back',
        'prontov_sub': 'On {mapa}, you restart at: {nome}.',
        'prontov_entre': 'Enter the map: the mission will already be active for you to replay.',
        'titulo_voltar': 'Before going back missions on {mapa} ({n})',
        'erro_voltar_mudou': 'The missions on this map changed in a game update. To be safe, nothing was changed.',
        'erro_voltar_invalido': 'You cannot go back that many missions on this map (the save may have changed). '
                                'Nothing was changed.',
        'nao_foi_possivel_voltar': 'Could not go back the missions. Nothing was changed.\n\n{texto}',
        'confirmar_voltar': 'Go back {n} story mission(s) on {mapa}?\n\nYou will restart at: {nome}.\n\n'
                            'A missions backup is made first.',
        'voltar_ok': 'Done! On {mapa}, you restart at: {nome}.',
        'il_backup_dias': 'If your last backup is more than {dias} days old, I suggest making a new one (but you can keep going).',
        'il_dois_caminhos': 'Two paths: start the whole map over, or go back just a few missions.',
        'il_exemplo_voltar': 'You were on mission 5 and went back 2: you restart at 3. Missions 3, 4 and 5 go back.',
        'il_sec_ligada': 'Linked side mission: goes back too',
        'il_sec_solta': 'Other side mission: no change',
        'il_seguro_backup': 'A missions backup is always made first.',
        'il_seguro_desfazer': 'Changed your mind? "Restore missions" puts it back.',
        'il_seguro_xp': 'When you replay missions, the game may give XP and money again.',
        'modos_janela': 'Reset everything or go back missions?',
        'modos_ultimo_botao': 'Got it',
        'modos_passo_1': 'THE DIFFERENCE',
        'modos_passo_3': 'SIDE MISSIONS',
        'modos_passo_4': 'SAFETY',

        # ---- Prancheta look (1.0)
        'bt_ajuda': 'Help',
        'bt_configuracoes': 'Settings',
        'bt_sobre': 'About',
        'cfg_idioma': 'Language',
        'cfg_tema': 'Theme',
        'cfg_logs': 'Open the logs',
        'cfg_pasta_backups': 'Open the backups folder',
        'chip_verif_ok': 'All set',
        'chip_verif_avisos': '{n} warning(s)',
        'chip_verif_lidos': 'Warnings read',
        'chip_verif_impede': 'Something blocks it',
        'chip_verif_bloqueado': 'Windows is blocking',
        'chip_verif_esperando': 'Checking…',
        'chip_save_nenhum': 'Not found',
        'chip_save_nivel': 'level {n}',
        'chip_backup_nenhum': 'None yet',
        'chip_backup_dias': '{dias} days ago',
        'chip_travado': 'after the previous one',
        'link_trocar_save': '⇄  Switch save',
        'mapas_titulo': 'Maps',
        'buscar_mapa': 'Search map…',
        'filtro_todos': 'All',
        'filtro_progresso': 'With progress',
        'busca_nada': 'No map found.',
        'seg_resetar': 'Reset everything',
        'seg_voltar': 'Go back missions',
        'arraste_para_tras': 'Drag back',
        'voltam_varias': 'Missions {a} to {b} go back to the start',
        'volta_uma': 'Mission {a} goes back to the start',
        'recomeca_atual': 'Mission {a} restarts from the beginning',
        'mais_secundarias': ', together with {n} side mission(s) linked to them.',
        'sem_secundarias': '.',
        'outros_nao_mudam': 'Other maps, your level, money, weapons and trophies do not change. I make a backup of '
                            'the missions first.',
        'o_que_volta': 'What goes back',
        'o_que_volta_nomes': 'What goes back (names read from your game)',
        'estado_concluida': 'completed',
        'estado_andamento': 'in progress',
        'n_secundarias_ligadas': '{n} linked side mission(s)',
        'abrir_pela': 'Then open the game through {plat}.',
        'abrir_pelo_jogo': 'Then open the game as usual.',
        'legenda_restaurar_missoes': 'brings back only the missions, from before a change',
        'legenda_restaurar_save': 'brings back the whole save and undoes everything after it',
        'link_youtube': '▶ YouTube',
        'sobre_desc': 'Resets or rewinds the missions of one theHunter: Call of the Wild map, without touching the '
                      'others.',
        'sobre_versao': 'Version {versao}',
        'sobre_reportar': 'Report a problem',
        'sobre_creditos': 'Credits',
        'sobre_creditos_txt': 'Made with Python, Tkinter, Pillow and PyInstaller. Nunito, Manrope and Lato fonts (SIL Open Font License). Map photos: by Sheeerpha, taken in the game. Map badges: © Expansive Worlds / Avalanche Studios.',
        'sobre_aviso': 'Notice',
        'sobre_aviso_txt': 'Free, open-source fan project (MIT license). Not official and not affiliated with '
                           'Expansive Worlds or Avalanche Studios.',
        'sobre_pastas': 'Program folders',
        'bt_pasta_backups': 'Backups',
        'bt_pasta_config': 'Settings',
        'bt_pasta_logs': 'Logs',
        'cfg_acessibilidade': 'Accessibility',
        'cfg_tamanho_texto': 'Text size',
        'cfg_daltonismo': 'Color blindness',
        'dalt_nenhum': 'None',
        'dalt_protan': 'Protan (red)',
        'dalt_deutan': 'Deutan (green)',
        'dalt_tritan': 'Tritan (blue)',
        'dalt_acromato': 'Achromatopsia (gray)',
        'dalt_desc_nenhum': "The program's normal colors.",
        'dalt_desc_protan': 'Protanopia or protanomaly: red looks dark and gets mixed up with green and brown. Colors become blue, orange and olive yellow.',
        'dalt_desc_deutan': 'Deuteranopia or deuteranomaly, the most common type: green, red and brown get mixed up. Colors become blue, orange and olive yellow.',
        'dalt_desc_tritan': 'Tritanopia or tritanomaly (rare): blue gets mixed up with green, and yellow with pink. Colors become teal, red and magenta.',
        # ---- 1.0, stage 4: saves, folders, history and cache
        'link_historico': 'History',
        'hist_titulo': 'History of this save',
        'hist_reset': 'Reset the missions of {mapas}',
        'hist_recomecar': 'Restarted the current mission of {mapa}',
        'hist_voltar': 'Rewound {n} story mission(s) of {mapa}',
        'hist_restaurar_missoes': 'Restored the missions from the backup of {quando}',
        'hist_backup_save': 'Made a full save backup',
        'hist_restaurar_save': 'Restored the full save from the backup of {quando}',
        'hist_dos_backups': 'What was done before version 1.0 was rebuilt from the backups that still exist, so the '
                            'oldest items may be missing.',
        'hist_vazio': "I haven't changed anything in this save yet. Everything I do here (resets, rewinds, backups "
                      'and restores) will show up in this list.',
        'pasta_sumida': "I can't find the folder of a save I knew anymore: {pasta}. It may have been deleted, "
                        'renamed or moved.',
        'link_esquecer': 'Forget this folder',
        'pasta_sem_save_dentro': 'I found no save inside that folder. Look for the "Avalanche Studios" folder, inside '
                                 'Documents, and choose it (or a folder inside it).',
        'pasta_varios_saves': 'I found {n} saves inside that folder. I picked the most recently played one; to use '
                              'another, click "Switch save".',
        'nao_encontrei_save_titulo': "I couldn't find the save on my own",
        'cartao_conta': 'Account {id}',
        'origem_auto': 'found automatically',
        'origem_manual': 'chosen by you',
        'bt_trocar_save': 'Switch save',
        'bt_fechar_trocar': 'Close switching',
        'aviso_duas_plataformas': 'This PC has saves on both Steam and Epic. You are changing the {plat} save: '
                                  'afterwards, open the game through {plat}. If you play on {outra}, switch the save '
                                  'first.',
        'saves_comparar': 'Your saves',
        'saves_comparar_mapa': 'Your saves  ·  {mapa}',
        'saves_historia': 'story {c}/{t}',
        'saves_sem_mapa': 'no progress on this map',
        'saves_missoes': '{n} missions completed',
        'saves_este': 'this one',
        'saves_usar': 'Use this one',
        'il_abra_jogo_pela': 'Open the game through {plat}',
        'cfg_limpar_cache': 'Clear cache',
        'cache_titulo': 'Clear cache',
        'cache_intro': 'I keep a few things just to open faster. Clearing makes me look everything up again; '
                       'nothing important is deleted.',
        'cache_apaga': 'What gets deleted',
        'cache_apaga_txt': 'The mission names I read from the installed game\nThe game folder I had found\n'
                           'The last check for a new version\nThe save folders I found on my own (I find them again '
                           'right away)\nWhat I have already shown you: next time you open me, it will be like the '
                           'first time (welcome, theme choice and tutorials)',
        'cache_nao_apaga': 'What is NOT deleted',
        'cache_nao_apaga_txt': 'Your saves and backups\nLanguage, theme and accessibility\nThe save folders you chose\n'
                               'The history and the logs',
        'cache_quando': 'Use it when mission names look wrong, after moving the game to another folder or if the '
                        'list of saves looks odd.',
        'cache_bt_limpar': 'Clear cache',
        'cache_pronto': 'Cache cleared. I looked for the saves and the game again.',
        'cache_reinicia': 'After clearing, I close and open again by myself, as if it were the first time.',
        # ---- etapa 5 (1.0): verificação nova e aviso de atualização do jogo
        'dica_mapa_atualizado': 'A game update changed missions on this map after you played them.',
        'atualizacao_titulo': "The game changed this map's missions",
        'atualizacao_texto': "A game update changed {n} mission(s) on this map after you played them (new steps were added). The program does not touch those missions, so it won't break your save.",
        'atualizacao_nada_volta': 'Because of that, missions can\'t be rewound here. To start over, use "Reset everything" on this map: the game creates the missions again, in the new version.',
        'atualizacao_algumas_voltam': 'You can still rewind the most recent missions. To go back further, use "Reset everything" on this map.',
        'atualizacao_usar_resetar': 'Use "Reset everything" on this map',
        'reset_mapa_atualizado': 'A game update changed missions on {mapas}. Resetting is the safe way: the game creates the missions again, in the new version.',
        'verif_estado_ok': 'All set',
        'verif_estado_ok_texto': 'Nothing is using the save files. You can go ahead.',
        'verif_estado_impede': 'Needs fixing first',
        'verif_estado_impede_texto': 'Something below prevents changing the save right now. Fix each item (the buttons help); this window checks again every 3 seconds and unlocks when everything is ok.',
        'verif_estado_atencao': 'Read before going on',
        'verif_estado_atencao_texto': 'Nothing blocks you, but the items below could get in the way. Read them and, if all is fine, click "Got it, go ahead" (or close the window) to continue.',
        'verif_antes_impede_texto': 'Before changing the save, fix the items below.',
        'verif_antes_atencao_texto': 'The items below could get in the way. Read them before continuing.',
        'verif_ok_lista': 'Checked: the game is closed, no program is using the save files, and nothing is marked read-only.',
        'verif_sair_do_programa': 'Quit the program',
        'verif_sair_confirmar': 'Close the program now? Nothing was changed.',
        'bt_li_pode_seguir': 'Got it, go ahead',
        'verif_resolvido': 'Fixed! Everything is fine now.',
        'verif_nao_fecha': 'This window only closes once the problem is fixed. If you prefer, use "Quit the program".',
        'bt_ver_detalhes': 'See details',
        'verif_dica_impede': 'Click "See details" to see what to do.',
        'verif_dica_atencao': 'Click "See details" to read the warnings, or "I read the warning, continue".',
        'item_titulo_jogo': 'The game is open',
        'item_titulo_em_uso': 'Save file in use',
        'item_titulo_somente_leitura': 'Read-only files',
        'item_titulo_nuvem': 'Save inside a cloud folder',
        'item_titulo_steam': 'Steam is open',
        'item_titulo_epic': 'Epic Games Launcher is open',
        'item_titulo_onedrive': 'OneDrive is open',
        'item_titulo_googledrive': 'Google Drive is open',
        'item_titulo_dropbox': 'Dropbox is open',
        # ---- etapa 6 (1.0): tutoriais em 1ª pessoa, caixas no visual do app, guia do Defender
        'cx_sim': 'Yes',
        'cx_nao': 'No',
        'cx_ok': 'OK',
        'intro_passo_1': 'WELCOME',
        'intro_passo_2': 'STEP 1',
        'intro_passo_3': 'STEP 2',
        'intro_passo_4': 'STEP 3',
        'intro_passo_5': 'MAPS',
        'intro_passo_6': 'WHAT TO DO',
        'intro_passo_7': 'AFTERWARDS',
        'intro_titulo_1': 'Hi! I restart only the map you want',
        'intro_texto_1': 'In the game, resetting missions wipes them on ALL maps. With me you choose: I restart only the maps you tick (or rewind just a few story missions), and everything else stays as it is.\n\nLet me show you my window, top to bottom. It takes 1 minute.',
        'intro_titulo_2': 'First, I check everything',
        'intro_texto_2': 'Before touching the save, I check whether the game, Steam or another program is using the files. When all is fine, step 1 gets a green ✓.\n\nIf something gets in the way, I tell you in the top strip: click "{detalhes}" to see what it is and how to fix it.',
        'intro_titulo_3': 'Then, confirm it is your save',
        'intro_texto_3': 'I find your save by myself (Steam or Epic) and show the character\'s level, XP and money. The "MOST RECENT" badge marks the save played last.\n\nIf it\'s the one, click "{e_este}". If not, use "{trocar}" or "{escolher_pasta}".',
        'intro_titulo_4': 'A backup of the whole save',
        'intro_texto_4': 'Before the first change, I keep a copy of ALL the save files. You can give it a nickname to recognize it later.\n\nIf the last backup is more than {dias_velho} days old, I suggest making a new one (but I let you go on).',
        'intro_titulo_5': 'Pick the map',
        'intro_texto_5': 'Click the map in the list. The little bar shows how much of the story you have done (e.g. "Story 5/8"). To find it fast, use the search or the "With progress" filter.\n\nA ⚠ next to the name means a game update changed missions on that map: I explain it all in the panel.',
        'intro_titulo_6': 'Reset everything or rewind missions',
        'intro_texto_6': 'In the map panel you choose: "Reset everything" (I clear all missions on the map) or "Go back story missions" (I rewind only some, and you replay from there).\n\nNot sure? Click "{qual_escolher}". Close the game before I change anything.',
        'intro_titulo_7': 'Then, just play',
        'intro_texto_7': 'Open the game through the save\'s platform (I always remind you which: STEAM or EPIC). If Steam Cloud or Epic Cloud asks which version to use, choose the LOCAL one (this computer).\n\nWant to see this again? Just click "{ajuda}" at the top. Happy hunting!',
        'modos_passo_2': 'HOW FAR BACK',
        'modos_titulo_1': 'Start over completely or just a part',
        'modos_texto_1': '"Reset everything": I clear ALL missions on the map (story and side), like a new character.\n\n"Go back story missions": I rewind only some story missions; the earlier ones stay done and you replay from there. Good for a stuck mission or to play a part again.',
        'modos_titulo_2': 'Choose how far back',
        'modos_texto_2': 'Use − and +, click or drag on the timeline (the keyboard arrows and the mouse wheel work too). I stop at each mission you can choose, show where you will restart and paint everything that goes back in orange.\n\nThe maximum is what you have already done on that map.',
        'modos_titulo_3': 'Linked side missions go back too',
        'modos_texto_3': "Some side missions only exist after certain story missions. If those missions go back, I rewind the linked side missions too, so the game doesn't get lost.\n\nOther side missions and other maps don't change. I show you everything before you confirm.",
        'modos_titulo_4': 'Always with a backup',
        'modos_texto_4': 'Before rewinding or resetting, I back up the missions by myself. If you change your mind, use "{restaurar}" in the "{desfazer}" box.\n\nWhen you replay missions, the game may give XP and money again.',
        'desfazer_titulo_1': 'Yes, you can undo it',
        'desfazer_texto_1': 'In the "{desfazer}" box, at the bottom, there are two buttons:\n•  "{restaurar}": I bring back ONLY the missions, as they were in a backup. It\'s the right one to undo a reset or a rewind.\n•  "{restaurar_save}": I bring back the WHOLE save (money, weapons, trophies, everything). Use it only if something went very wrong.\n\nIn "History" you can see everything I have done to this save.',
        'desfazer_titulo_2': 'Pick the backup',
        'desfazer_texto_2': 'Click "{restaurar}". I show the mission backups: the 🔒 original backup always on top and, below it, the others, newest first. Each one says why it was made (e.g. "Before resetting Te Awaroa").\n\nTo undo the last change, pick the first one right below the 🔒.',
        'desfazer_titulo_3': 'Check and confirm',
        'desfazer_texto_3': 'Below, I show each map "Now" and "After restoring". The YELLOW rows are the ones that will change.\n\nIf it looks right, click "Restore this backup" and confirm. First I save the current missions in a backup, so you can go back again.',
        'desfazer_titulo_4': 'Your original backup 🔒',
        'desfazer_texto_4': 'The first time you use me, I keep your missions as they were. This original backup stays FOREVER: the automatic cleanup never deletes it.\n\nTo get everything back as it was: "{restaurar}" → the green "🔒 Original backup" row, on top → "Restore this backup".',
        'desfazer_titulo_5': 'Restore the whole save',
        'desfazer_texto_5': 'Click "{restaurar_save}" and pick a full backup (the nickname you gave shows in the list).\n\nCareful: EVERYTHING you played after that backup goes back, not only the missions. First I keep the current save, to be safe.',
        'desfazer_titulo_6': 'After restoring',
        'desfazer_texto_6': "Open the game through the save's platform (STEAM or EPIC). If Steam Cloud or Epic Cloud asks which version to use, choose the LOCAL one (this computer); if you choose the cloud one, the restore is undone.\n\nDone: everything is back as it was in the chosen backup.",
        'guia_intro': 'You only need to do this once. It takes about 1 minute.',
        'guia_passo_5': 'Recently blocked apps',
        'guia_passo_6': "If I'm not on the list",
        'guia_texto_1': 'Click "Open Windows Security" below: I try to open the right page directly (step 4). If it doesn\'t open, search for "Windows Security" in the Start menu.',
        'guia_texto_2': 'If it opened on the home screen, click "Virus & threat protection" (the shield icon).',
        'guia_texto_3': 'Scroll to "Ransomware protection" and click "Manage ransomware protection".',
        'guia_texto_4': 'Under "Controlled folder access", click "Allow an app through Controlled folder access". If Windows asks whether to allow changes, click "Yes".',
        'guia_texto_5': 'Click "+ Add an allowed app" and then "Recently blocked apps". Look for {exe} in the list: next to it you see the path, the date and the time of the block{quando}. Click the + on that row and then "Done, test again".',
        'guia_quando': ' (mine was on {data}, at {hora})',
        'guia_texto_6': 'Not on the list? Click "+ Add an allowed app" and "Browse all apps". Copy my folder ("Copy" button below), paste it in the address bar at the top of the window that opened, and press Enter. Click {exe} and "Open".',
        'guia_caminho': 'My folder (to paste in the address bar, in step 6):',
        'guia_aviso_mover': '⚠  If you move me to another folder later, Windows blocks me again and you need to repeat this.',
        'win_abrir': 'Open',
        'win_nome': 'Name',
        # ---- etapa 6 (1.0): estilos (Aparência) e backup de todos os saves na primeira vez
        'cfg_aparencia': 'Appearance',
        'estilo_prancheta': 'Default',
        'estilo_lodge': 'Lodge',
        'estilo_rewind': 'Rewind',
        'estilo_diario': 'Field journal',
        'estilo_desc_prancheta': 'Clean and light, like a mission clipboard. (Nunito / Manrope)',
        'estilo_minimalista': 'Minimalist',
        'estilo_desc_minimalista': 'Very clean: white, gray and black, with a thin font. (Lato Light)',
        'estilo_desc_lodge': 'Hunting lodge: cream and brass in light mode, near-black in dark mode. (Outfit)',
        'estilo_desc_rewind': 'Modern, cool gray and bright green, with a timeline feel. (Space Grotesk)',
        'estilo_desc_diario': 'Field journal: paper, ink and leather, with a book typeface. (Literata)',
        'todos_titulo': 'First time here? Start with a backup',
        'todos_texto': 'I found {n} save(s) on this computer. Before anything else, I can keep a full copy of each one (all files, from every platform). It changes nothing in the saves and takes a few seconds.',
        'bt_backup_todos': 'Back up all ({n})',
        'todos_fazendo': 'Making the backups...',
        'todos_ok': 'Backup done: {n} save(s), {tamanho}.',
        'todos_falhas': '{n} backup(s) done, {f} failed. See the logs.',
        'apelido_todos': 'First use (backup of all saves)',
        'dalt_desc_acromato': 'Achromatopsia (seeing in shades of gray): colors are told apart by lightness. The dark theme is usually easier on the eyes.',
        'cfg_contraste': 'High contrast',
        'cfg_animacoes': 'Reduce animations',
        'cfg_fonte_simples': 'Simple font (the Windows one)',
        'cfg_acess_dica': 'Warnings always have an icon and text, never just color.',
        # etapa 7 (1.0): mensagens, balão, Hall da fama e janela ao fechar
        'balao_raro': 'Rare find',
        'balao_dica': 'Tip',
        'hall_criacao': 'Help with testing and suggestions',
        'hall_canal': 'Channel support',
        'hall_ver_canal': '▶ channel',
        'hall_fechar': 'Close',
        'fechar_janela': 'See you',
        'fechar_continuar': 'Keep using the app',
        'fechar_fechar': 'Close (Enter)',
        'fechar_rodape': 'version {versao}  ·  made by {autor}',
        'cfg_zoeira': 'Jokes (funny messages)',
        'cfg_zoeira_dica': 'When off, only the messages that explain things are shown.',
        'pronto_canal': "▶ Sherpa's channel",
        # faixa com vários mapas (1.0)
        'banner_n_mapas': '{n} maps',
        'banner_missoes_total': '{c} missions completed in total',
        # etapa 8 (1.0): atualização, sugestão, achados raros
        'atu_titulo': 'New version',
        'atu_o_que_mudou': "What's new",
        'atu_sem_notas': "Sherpa didn't write notes for this version.",
        'atu_seguro': "I only download from the project's GitHub, check the file and swap it in the same place I am today. Your saves, backups and settings don't change.",
        'atu_manual': "The way I'm running right now, I can't swap myself: the button opens the download page.",
        'bt_atualizar_agora': 'Update now',
        'bt_abrir_pagina_baixar': 'Open the download page',
        'bt_manter_versao': 'Keep this version',
        'atu_titulo_baixando': 'Updating',
        'atu_baixando': 'Downloading: {feito} of {total} MB',
        'atu_baixando_sem_total': 'Downloading: {feito} MB',
        'atu_conferindo': 'Checking and swapping the program…',
        'atu_ver_github': 'See on GitHub',
        'link_ver_atualizar': 'See and update',
        'sug_titulo': 'Send a suggestion',
        'sug_sub': 'Idea, bug, praise or complaint: it goes straight to Sherpa. He reads everything.',
        'sug_ideia': '💡 Idea',
        'sug_erro': '🐞 Bug',
        'sug_elogio': '♥ Praise',
        'sug_outro': 'Other',
        'sug_placeholder': 'Tell me here…',
        'sug_contato': 'Your contact (optional, only if you want a reply): Discord, e-mail or nickname',
        'sug_log': "Send the app's log too, to help find the problem. It doesn't have your name, the PC name or your account.",
        'bt_enviar': 'Send',
        'sug_enviando': 'Sending…',
        'sug_vazio': 'Write something before sending.',
        'sug_github': "Direct sending isn't turned on yet. I copied your text and will open the GitHub issues page: just paste it there.",
        'sug_detalhes_erro': 'Error details (sent along):',
        'bt_enviar_erro': '📨 Send this error',
        'link_sugestao': '💬 Send a suggestion',
        'hall_achados': '🥚 Rare finds',
        'hall_achados_n': '{n} of {total}',
        'hall_achados_dica': 'Click a golden egg to read it again. The ones with 🔒 are still hidden.',
        'balao_ver_colecao': 'See collection ♥',
        'balao_novo': 'New',
        'balao_n_de': '{n} of {total}',
        'balao_psiu': 'Psst',
        # 1.0: nome Mission Rewind e modo dev
        'subtitulo': 'An app that makes it easy for you, the player, to reset and/or rewind missions on '
                     'specific maps of theHunter: Call of the Wild.',
        'titulo_avancar': 'Before advancing missions on {mapa} ({n})',
        'hist_avancar': 'Advanced {n} story mission(s) of {mapa} (dev mode)',
        # 1.0: escolher o tema na primeira vez
        'tema_escolha_titulo': 'How do you prefer to see it?',
        'tema_claro': 'Light',
        'tema_escuro': 'Dark',
        'tema_escolha_texto': 'Click the switch to change between light and dark. Need bigger text, more contrast or colorblind colors? It is in ⚙ Settings, at the top right corner.',
    },

    # =====================================================================
    'es': {
        'formato_data': '%d/%m/%Y',
        'titulo_janela': 'Mission Rewind  v{versao}',

        'faixa_erro': '⚠  No se pudo escribir en la carpeta Documentos ({erro}).\n'
                      'Hasta que se resuelva, el programa no cambia nada.',
        'bt_como_liberar': 'Cómo permitirlo (paso a paso)',
        'bt_copiar_caminho': 'Copiar ruta del programa',
        'bt_testar_de_novo': 'Ya lo permití, probar de nuevo',
        'dica_copiar': 'Consejo: el botón "Copiar ruta del programa" copia la ruta de arriba; en la ventana para '
                       'elegir la aplicación, pégala en el cuadro "Nombre" y haz clic en Abrir.',
        'nao_abriu_seguranca': 'No se pudo abrir automáticamente. Busca "Seguridad de Windows" en el menú Inicio.',
        'caminho_copiado': 'Ruta copiada:\n\n{caminho}',
        'tudo_certo': '¡Listo! El programa ya puede escribir. Puedes usarlo normalmente.',
        'ainda_bloqueado': 'Sigue bloqueado. Comprueba que agregaste el programa correcto:\n\n{caminho}',
        'msg_acesso_controlado':
            'Windows bloqueó la escritura en la carpeta Documentos.\n\n'
            'Suele ser el "Acceso controlado a carpetas" (protección contra ransomware de Windows Defender). '
            'Para permitir este programa:\n\n'
            '1. Abre "Seguridad de Windows" (búscalo en el menú Inicio).\n'
            '2. Haz clic en "Protección antivirus y contra amenazas".\n'
            '3. En "Protección contra ransomware", haz clic en "Administrar la protección contra ransomware".\n'
            '4. Haz clic en "Permitir una aplicación a través de Acceso controlado a carpetas" y luego en "Sí".\n'
            '5. Haz clic en "Agregar una aplicación permitida" > "Examinar todas las aplicaciones" y elige:\n'
            '{exe}\n\n'
            'Importante: el permiso vale para el programa en ESTA ubicación. Si mueves el programa a otra '
            'carpeta, tendrás que permitirlo de nuevo. No ejecutes el programa desde dentro de un archivo .zip: '
            'extráelo antes.',
        'nada_alterado': 'No se cambió nada en tu partida guardada.',
        'detalhe_tecnico': 'Detalle técnico: {erro}',
        'erro_ao_gravar': 'Error al escribir:\n\n{erro}',

        'rotulo_plataforma': 'Plataforma:',
        'plat_outra': 'Otra',
        'rotulo_save': 'Partida:',
        'bt_escolher_pasta': 'Elegir carpeta...',
        'bt_procurar': 'Buscar de nuevo',
        'radio_nenhum': '{plat} (no se encontró partida)',
        'radio_um': '{plat} (1 partida)',
        'radio_varios': '{plat} ({n} partidas)',
        'aviso_varios_saves': '⚠  Hay {n} partidas de {plat} en este PC. La más reciente ya está elegida; '
                              'comprueba en la lista "Partida" que es la tuya antes de reiniciar.',
        'aviso_outra_plataforma': 'Este PC también tiene una partida de {plat}. Para usarla, cambia en "Plataforma".',
        'titulo_escolher_pasta': 'Elige la carpeta "Avalanche Studios" (está en Documentos)',
        'pasta_sem_arquivo': 'Esta carpeta no tiene el archivo {arquivo}.',
        'pasta_slots': 'Esta es una carpeta "slots" (copia de seguridad del propio juego). Elige la carpeta '
                       'principal de la partida, un nivel por encima de "slots".',
        'nao_li_save': 'No se pudo leer la partida: {erro}',
        'steam_cloud_ativo': 'Steam Cloud activado',
        'n_backups': '{n} copia(s) de misiones',
        'nenhum_backup_ainda': 'Todavía no hay copias de misiones',
        'n_backups_save': '{n} copia(s) de la partida completa',
        'nenhum_backup_save': '⚠ Todavía no hay copia de la partida completa',
        'data_desconhecida': 'fecha desconocida',
        'jogado_em': 'jugada el {quando}',
        'save_descricao': 'Cuenta {id}  —  {quando}   ({pasta})',
        'save_nome_curto': '{plat} - cuenta {id} ({quando})',

        'col_mapa': 'Mapa',
        'col_concluidas': 'Misiones completadas',
        'col_andamento': 'En curso',
        'col_total': 'Total',
        'sufixo_resetado': 'Misiones reiniciadas',
        'mapa_desconhecido': 'Mapa desconocido (clave {chave})',
        'dica_selecao': 'Selecciona un mapa (o varios, manteniendo Ctrl) y haz clic en "Reiniciar misiones".',
        'bt_resetar': 'Reiniciar misiones de los mapas seleccionados',
        'bt_restaurar': 'Restaurar copia de misiones...',
        'bt_abrir_pasta': 'Abrir carpeta',
        'rotulo_linha_missoes': 'Misiones:',
        'rotulo_linha_save': 'Partida completa:',
        'bt_backup_save': '💾  Copia de seguridad de la partida completa',
        'bt_restaurar_save': 'Restaurar partida completa...',
        'como_funciona': 'Cómo funciona: las misiones del mapa elegido se borran de la partida. La próxima vez que '
                         'entres en ese mapa, el juego crea las misiones desde cero. Los demás mapas no cambian. '
                         'Se hace una copia de seguridad automáticamente antes de cualquier cambio.\n'
                         'Antes de usarlo: cierra el juego. Si usas Steam Cloud o Epic Cloud y aparece un aviso de '
                         'conflicto al abrir el juego, elige la versión LOCAL (de este equipo).',
        'bt_apoiar': '☕  Apoyar el proyecto',

        'jogo_aberto': 'theHunter: Call of the Wild está abierto.\n\nCierra el juego por completo e inténtalo de nuevo.',
        'nenhum_save_escolhido': 'No hay ninguna partida elegida.',
        'ja_resetados': 'Las misiones de este(s) mapa(s) ya están reiniciadas. El juego crea las misiones desde '
                        'cero cuando entres en el mapa.',
        'linha_detalhe': '  • {nome}: {c} completadas, {a} en curso, {t} en total',
        'ignorados': '(Omitido(s), ya reiniciado(s): {nomes})',
        'nao_foi_possivel_resetar': 'No se pudo reiniciar.\n\n{texto}\n\nLa partida no se modificó.',
        'sem_backups': 'Todavía no hay copias de seguridad de esta partida.',
        'sem_backups_explica': 'Todavía no hay copias de seguridad de esta partida.\n\n'
                               'El programa hace una copia automáticamente antes de cada reinicio.',

        'rest_titulo': 'Restaurar copia de misiones',
        'rest_intro': 'Cada copia de seguridad es una copia de tu archivo de misiones, hecha automáticamente antes '
                      'de un reinicio o de una restauración. Restaurar devuelve el progreso de misiones de TODOS '
                      'los mapas a como estaba en ese momento.',
        'rest_passo1': '1. Elige la copia de seguridad (la más reciente está arriba):',
        'col_data': 'Fecha',
        'col_hora': 'Hora',
        'col_motivo': 'Motivo de la copia',
        'rest_passo2': '2. Comprueba cómo quedará cada mapa (las filas amarillas son las que cambiarán):',
        'col_agora': 'Ahora',
        'col_depois': 'Después de restaurar',
        'bt_restaurar_este': '3. Restaurar esta copia',
        'bt_abrir_pasta_backup': 'Abrir carpeta de esta copia',
        'bt_fechar': 'Cerrar',
        'txt_sem_missoes': 'sin misiones en la partida',
        'txt_resetado': 'reiniciado (0 de {t})',
        'txt_progresso': '{c} de {t} completadas, {a} en curso',
        'backup_ilegivel': 'No se pudo leer esta copia: {erro}',
        'nenhum_muda': 'Ningún mapa cambia: esta copia es igual a la partida actual.',
        'n_mudam': '{n} mapa(s) cambiarán si restauras esta copia.',
        'confirmar_restaurar': 'Partida: {save}\n\n¿Restaurar la copia del {quando}?\n({titulo})\n\n'
                               'Las misiones de todos los mapas vuelven a quedar como en la columna "Después de '
                               'restaurar".\nAntes también se guarda una copia de la partida actual, así que '
                               'puedes volver atrás.',
        'nao_foi_possivel_restaurar': 'No se pudo restaurar.\n\n{texto}',
        'backup_restaurado': 'Copia de seguridad restaurada.',
        'titulo_reset': 'Antes de reiniciar {nomes}',
        'titulo_restauracao': 'Antes de restaurar la copia del {quando}',
        'titulo_backup': 'Copia de seguridad',

        'apoio_titulo': 'Apoyar el proyecto',
        'em_breve': '(próximamente)',

        'erro_jogo_aberto': 'El juego está abierto. Cierra theHunter: Call of the Wild e inténtalo de nuevo.',
        'erro_mapa_ausente': 'El mapa {mapa} no tiene misiones en esta partida.',
        'erro_incompleto': 'El archivo de misiones está incompleto.',
        'erro_tabela': 'La tabla de mapas del archivo está dañada o en un formato inesperado (código {codigo}).',
        'erro_nao_e_save': 'Este archivo no parece una partida de misiones de COTW.',
        'erro_descompactar': 'No se pudo descomprimir el archivo de misiones (puede estar dañado).',
        'erro_tamanho': 'El tamaño registrado en el archivo no coincide con su contenido.',
        'erro_formato': 'El contenido del archivo no tiene el formato esperado.',
        'erro_conferencia': 'La comprobación de seguridad falló: el archivo generado no quedó como se esperaba '
                            '(código {codigo}). No se cambió nada.',
        'erro_backup_diferente': 'La copia de seguridad no quedó igual al original. No se cambió nada.',

        'erro_copia_save': 'La copia de la partida no quedó igual al original. No se cambió nada.',
        'erro_backup_save_invalido': 'Esta copia de la partida completa está incompleta o dañada.',
        'erro_pasta_em_uso': 'No se pudo cambiar la carpeta de la partida (quizá esté abierta en el Explorador de '
                             'archivos o en otro programa). Ciérrala e inténtalo de nuevo. La partida sigue como '
                             'estaba.\n\nDetalle técnico: {erro}',
        'titulo_save_manual': 'Copia hecha por ti',
        'titulo_save_antes_restaurar': 'Antes de restaurar la partida del {quando}',
        'titulo_save_sobra': 'Partida anterior guardada de una restauración interrumpida',
        'erro_desfazer_falhou': 'La restauración falló a medias y el programa no pudo deshacerla solo.\n\n'
                                'Tu partida anterior NO se perdió: está guardada en esta carpeta:\n{pasta}\n\n'
                                'No borres esa carpeta. Cierra Steam, OneDrive y el Explorador de archivos y vuelve '
                                'a abrir el programa: guardará esa carpeta como copia de seguridad automáticamente.'
                                '\n\nDetalle técnico: {erro}',
        'backup_protegido': '🔒 la más antigua, nunca se borra',
        'limite_backups': 'Se guardan hasta {n} copias. A partir de ahí, la más antigua se borra sola, excepto la '
                          'primera (🔒), que siempre se conserva.',
        'backup_save_ok': '¡Copia de la partida completa creada!\n\n{arquivos} archivos ({tamanho}).\n\n{pasta}',
        'nao_foi_possivel_backup_save': 'No se pudo hacer la copia de la partida completa.\n\n{texto}',
        'sugerir_backup_save': 'Esta partida todavía no tiene ninguna copia completa.\n\n'
                               'Antes de modificar la partida, te recomendamos hacer una copia completa: guarda TODOS '
                               'los archivos de la partida, no solo las misiones.\n\n'
                               'Sí: hacer la copia completa ahora y continuar.\n'
                               'No: continuar sin la copia completa.\n'
                               'Cancelar: volver.',
        'sem_backups_save': 'Todavía no hay ninguna copia de la partida completa.\n\n'
                            'Usa el botón "{bt}" para crear una.',
        'rest_save_titulo': 'Restaurar partida completa',
        'rest_save_intro': 'Cada copia completa es una copia de la carpeta ENTERA de la partida (misiones, animales, '
                           'armas, dinero, trofeos, todo). Restaurar devuelve la partida entera a como estaba en ese '
                           'momento: se perderá todo el progreso hecho después, en cualquier parte del juego.\n'
                           'Antes de restaurar, la partida actual también se guarda en una copia completa, así que '
                           'puedes volver atrás.',
        'col_tamanho': 'Tamaño',
        'bt_restaurar_save_este': 'Restaurar esta copia',
        'confirmar_restaurar_save': 'Partida: {save}\n\n¿Restaurar la partida COMPLETA de la copia del {quando}?\n'
                                    '({titulo})\n\n'
                                    'TODOS los archivos de la partida vuelven a como estaban en ese momento, no solo '
                                    'las misiones. Antes se guarda una copia completa de la partida actual.',
        'save_restaurado': 'Partida completa restaurada.',
        'nome_instrucoes_save': 'CÓMO RESTAURAR MANUALMENTE.txt',
        'instrucoes_save': 'CÓMO RESTAURAR LA PARTIDA COMPLETA MANUALMENTE\n'
                           '===============================================\n\n'
                           'Lo más fácil es usar el botón "Restaurar partida completa..." del programa.\n'
                           'Si prefieres hacerlo a mano:\n\n'
                           '1. Cierra el juego (y, si puedes, Steam o Epic Games Launcher).\n'
                           '2. En esta carpeta, elige la copia que quieres devolver. Cada nombre tiene la fecha y la hora.\n'
                           '3. Dentro de ella, abre la carpeta "{subpasta}". Es una copia de la carpeta entera de tu partida.\n'
                           '4. Por seguridad, cambia el nombre de la carpeta de la partida actual (por ejemplo, añade\n'
                           '   "_antigua" al final del nombre). La carpeta de la partida es:\n'
                           '   {pasta_jogo}\n'
                           '5. Copia la carpeta "{subpasta}" de la copia al mismo lugar y ponle el nombre original de la\n'
                           '   carpeta de la partida (el número de la cuenta).\n'
                           '6. Abre el juego. Si aparece un aviso de conflicto en la nube (Steam Cloud / Epic Cloud),\n'
                           '   elige la versión LOCAL.\n'
                           '7. Si todo está bien, puedes borrar la carpeta "_antigua".\n',

        'aviso_texto': 'Este programa fue creado por un jugador, de forma independiente. Es gratuito y de código '
                       'abierto: {link}\n\n'
                       'NO es oficial y puede tener fallos. Por eso, antes de cualquier cambio en la partida, te '
                       'recomendamos hacer una copia de seguridad de la partida completa con la opción "{bt_backup}" '
                       'del propio programa.\n\n'
                       'El programa modifica SOLO el progreso de las misiones de los mapas que elijas. No modifica el '
                       'perfil, el dinero, las habilidades, las ventajas, las armas, los animales, los trofeos ni nada más.',
        'link_em_breve': '(el enlace de GitHub se añadirá pronto)',
        'aviso_entendi': 'Entendido',

        'bt_ajuda': '❔  Cómo usar',
        'intro_titulo': 'Cómo usar',
        'intro_voltar': '←  Atrás',
        'intro_proximo': 'Siguiente  →',
        'intro_comecar': '¡Empezar!',
        'intro_pagina': '{n} de {total}',

        'verif_titulo': 'Comprobación antes de empezar',
        'verif_explicacao': 'Para evitar errores y pérdida de progreso, el programa comprueba si algún programa puede '
                            'estorbar la edición de la partida. Programas como Steam, Epic, OneDrive y Google Drive '
                            'pueden estar usando o sincronizando los archivos al mismo tiempo. Eso puede bloquear el '
                            'cambio o sobrescribir la partida con una versión antigua de la nube.\n'
                            'Esta comprobación ocurre solo en tu equipo: no se envía nada a internet.',
        'verif_tudo_pronto': '✔  Todo listo: nada debería estorbar.',
        'verif_impede': '⛔  Hay que resolverlo',
        'verif_atencao': '⚠  Atención',
        'bt_ver_verificacao': 'Ver comprobación',
        'bt_verificar_de_novo': 'Comprobar de nuevo',
        'bt_continuar': 'Continuar',
        'bt_continuar_mesmo_assim': 'Continuar de todas formas',
        'bt_cancelar': 'Cancelar',
        'confirmar_continuar_risco': 'Continuar de todas formas puede hacer que el cambio falle o que la nube lo '
                                     'deshaga.\n\nEl programa siempre hace una copia antes y lo deshace todo si algo '
                                     'sale mal a medias, pero el riesgo existe.\n\n¿Continuar?',
        'item_jogo': 'El juego está abierto. Ciérralo normalmente (desde el menú del juego) y haz clic en "Comprobar '
                     'de nuevo".',
        'item_em_uso': 'Archivos de la partida están siendo usados por: {programa}. Cierra ese programa y haz clic '
                       'en "Comprobar de nuevo".',
        'item_somente_leitura': '{n} archivo(s)/carpeta(s) de la partida o de las copias están marcados como "solo '
                                'lectura". Eso puede impedir cambiar o limpiar los archivos.',
        'item_nuvem': 'La carpeta de la partida está dentro de {servico}. Puede bloquear archivos mientras sincroniza '
                      'o traer de vuelta una versión antigua.',
        'item_steam': 'Steam está abierto. Normalmente no estorba, pero Steam Cloud puede sincronizar la partida al '
                      'abrir o cerrar el juego.',
        'item_epic': 'Epic Games Launcher está abierto. Epic Cloud puede sincronizar la partida.',
        'item_onedrive': 'OneDrive está abierto y puede estar sincronizando los archivos.',
        'item_googledrive': 'Google Drive está abierto y puede estar sincronizando los archivos.',
        'item_dropbox': 'Dropbox está abierto y puede estar sincronizando los archivos.',
        'bt_fechar_steam': 'Cerrar Steam',
        'bt_fechar_epic': 'Cerrar Epic',
        'bt_fechar_onedrive': 'Cerrar OneDrive',
        'bt_reabrir_onedrive': 'Reabrir OneDrive',
        'bt_fechar_googledrive': 'Cerrar Google Drive',
        'bt_fechar_dropbox': 'Cerrar Dropbox',
        'bt_corrigir': 'Corregir',
        'fechando': 'Cerrando {programa}… espera.',
        'nao_fechou': '{programa} no se cerró solo. Haz clic en su icono cerca del reloj de Windows (esquina inferior '
                      'derecha) y elige "Salir".',
        'nao_achei_programa': 'No se encontró {programa} para cerrarlo. Ciérralo desde su icono cerca del reloj de '
                              'Windows.',
        'corrigidos': 'Se quitó la marca "solo lectura" de {n} elemento(s). El contenido de los archivos no cambió.',
        'perguntar_reabrir_onedrive': 'La comprobación cerró OneDrive. ¿Quieres abrirlo de nuevo ahora para que siga '
                                      'sincronizando?',
        'aviso_limpeza_falhou': '⚠ {n} copia(s) antigua(s) no se pudieron borrar ahora. No afecta el uso; el programa '
                                'lo intenta de nuevo después (detalles en el registro).',
        'aviso_sobra_guardada': 'Se encontró una carpeta temporal de una restauración anterior. Se guardó como copia '
                                'completa ("{titulo}").',
        'aviso_sobra_falhou': '⚠ Una carpeta temporal de una restauración anterior no se pudo guardar ahora (detalles '
                              'en el registro). No impide el uso.',

        'erro_titulo': 'Algo salió mal',
        'erro_causa_encontrada': 'Causa encontrada:',
        'erro_causas_possiveis': 'Causas posibles:',
        'bt_copiar_detalhes': 'Copiar detalles',
        'detalhes_copiados': 'Detalles copiados. Pégalos (Ctrl+V) en tu informe o en la "Issue" de GitHub.',
        'bt_logs': '📄  Registros',
        'bt_abrir_pasta_logs': 'Abrir carpeta de registros',
        'sem_logs': 'Todavía no hay registros.',
        'causa_somente_leitura': 'El archivo o la carpeta está marcado como "solo lectura": {caminho}',
        'causa_em_uso': 'El archivo o la carpeta está siendo usado por: {programas}',
        'causa_nuvem': 'La carpeta está dentro de {servico}, que puede estar sincronizando o bloqueando los archivos.',
        'causa_cfa_confirmado': 'Windows Defender registró un bloqueo de este programa ("Acceso controlado a '
                                'carpetas").',
        'causa_cfa_possivel': 'El "Acceso controlado a carpetas" de Windows Defender está activado y puede haber '
                              'bloqueado la escritura.',
        'causa_desconhecida': 'Otro programa puede haber retenido los archivos unos instantes (OneDrive, Steam, '
                              'antivirus o el Explorador de archivos). Ciérralos e inténtalo de nuevo.',

        'nome_leia_me': 'LEEME.txt',
        'leia_me_pasta': 'Carpeta del programa "Mission Rewind".\n\n'
                         'Aquí se guardan las copias de seguridad automáticas del archivo de misiones\n'
                         '(missions_missiondata_adf), hechas antes de cada reinicio o restauración, separadas '
                         'por partida.\n\n'
                         'Para devolver una copia, usa el botón "Restaurar copia de misiones..." del programa.\n'
                         'Si prefieres hacerlo a mano: cierra el juego y copia el archivo missions_missiondata_adf\n'
                         'de dentro de la carpeta de la copia a la carpeta de la partida del juego.\n\n'
                         'Esta carpeta está oculta para no desordenar tu carpeta Documentos.\n'
                         'Puedes borrar copias antiguas si quieres.\n',
        # ---- nuevo aspecto (0.9.7): ventana en 4 pasos
        'cabecalho': 'Mission Rewind',
        'link_como_usar': 'Cómo usar',
        'link_logs': 'Registros',
        'link_detalhes': 'detalles',
        'bt_tema_escuro': '☾  Tema oscuro',
        'bt_tema_claro': '☀  Tema claro',
        'status_ok': '●  Todo listo: nada está usando los archivos de la partida',
        'status_avisos': '●  {n} aviso(s) antes de empezar',
        'status_impede': '●  {n} problema(s) impide(n) cambios',
        'credito': 'Hecho por {autor}  ·  v{versao}',
        'pilula_apoiar': '¿Te gustó? Apoya el proyecto',
        'update_disponivel': 'Nueva versión disponible: {versao}',
        'link_baixar': 'Descargar',
        'link_agora_nao': 'Ahora no',
        'passo1_titulo': 'Elige la partida',
        'passo1_resumo': '{plat}  ·  cuenta {id}  ·  {quando}',
        'link_trocar': 'Cambiar',
        'link_escolher_pasta': 'Elegir carpeta',
        'link_procurar': 'Buscar de nuevo',
        'nao_encontrei_save': 'Haz clic en "Elegir carpeta" y elige la carpeta "Avalanche Studios", dentro de '
                              'Documentos. Busco la partida ahí dentro y la recuerdo desde entonces.',
        'passo2_titulo': 'Haz una copia de seguridad de la partida completa',
        'recomendado': '(recomendado)',
        'passo2_sub': 'Guarda una copia de TODOS los archivos de la partida, no solo las misiones. Tarda unos '
                      'segundos.',
        'passo2_feito': 'Copia hecha {quando}  ·  {tamanho}',
        'hoje_as': 'hoy a las {hora}',
        'ontem_as': 'ayer a las {hora}',
        'dia_as': 'el {data} a las {hora}',
        'link_fazer_outro': 'Hacer otra',
        'passo3_titulo': 'Elige los mapas que quieres empezar de nuevo',
        'passo3_sub': 'Marca uno o más. La barra muestra cuánto has avanzado en las misiones de cada mapa.',
        'passo3_sem_save': 'Elige una partida en el paso 1 para ver los mapas.',
        'passo3_vazio': 'Esta partida todavía no tiene misiones en ningún mapa.',
        'mapa_resetado_curto': '↺ reiniciado',
        'dica_mapa': '{c} completadas  ·  {a} en curso  ·  {t} en total',
        'dica_mapa_resetado': 'Misiones reiniciadas ({t} en total). Empiezan desde cero cuando entres en este mapa en '
                              'el juego.',
        'passo4_titulo': 'Reiniciar',
        'bt_resetar_nenhum': 'Reiniciar',
        'bt_resetar_um': 'Reiniciar 1 mapa',
        'bt_resetar_varios': 'Reiniciar {n} mapas',
        'passo4_resumo': '{nomes}. Los demás mapas no cambian.',
        'conjuncao_e': ' y ',
        'link_restaurar_missoes': 'Restaurar misiones',
        'link_restaurar_save': 'Restaurar partida completa',
        'link_pasta_backups': 'Carpeta de copias',
        'selecione_mapa': 'Marca en la lista (paso 3) el mapa que quieres reiniciar.',
        'aviso_usar_faixa': 'Windows está bloqueando el programa. Usa el aviso amarillo de la parte superior de la '
                            'ventana para permitirlo.',
        'confirmar_reset': 'Partida: {save}\n\n¿Reiniciar TODAS las misiones de estos mapas?\n\n{detalhes}\n\n'
                           'Se perderá el progreso de las misiones de este(s) mapa(s). Los demás mapas no cambian.\n'
                           'Antes se hace una copia de seguridad, y puedes deshacerlo en "Restaurar misiones".\n\n'
                           '¿Continuar?',
        'reset_ok': '¡Listo! Misiones reiniciadas:\n\n{nomes}\n\n'
                    'Ahora abre el juego. Si Steam Cloud o Epic Cloud pregunta qué versión usar, elige la LOCAL '
                    '(de este ordenador). Al entrar en ese mapa, las misiones empiezan desde cero.\n\n'
                    'Antes se hizo una copia de seguridad. Para deshacerlo, usa "Restaurar misiones".',
        'erro_pos_gravacao': 'Después de escribir, el archivo no quedó como se esperaba. Usa "Restaurar misiones".',

        'faixa_titulo_cfa': 'Windows está impidiendo que el programa guarde archivos',
        'faixa_bloqueio': 'La protección "Acceso controlado a carpetas" de Windows Defender está bloqueando la carpeta '
                          'Documentos, donde está tu partida. No se cambió nada. Permite el programa una vez y listo: '
                          'tarda cerca de 1 minuto.',
        'faixa_titulo_erro': 'No se pudo escribir en la carpeta Documentos',
        'faixa_erro_causa': '{causa}\nHasta que se resuelva, el programa no cambia nada.',
        'bt_abrir_seguranca': '↗  Abrir Seguridad de Windows',
        'guia_titulo': 'Permitir el programa en Windows Defender',
        'guia_contador': 'PASO {n} DE {total}',
        'guia_passo_1': 'Abrir Seguridad de Windows',
        'guia_passo_2': 'Protección antivirus y contra amenazas',
        'guia_passo_3': 'Protección contra ransomware',
        'guia_passo_4': 'Permitir una aplicación',
        'bt_copiar': 'Copiar',
        'copiado': '✓ ¡Copiado! Ahora solo pégalo (Ctrl+V).',
        'win_seguranca': 'Seguridad de Windows',
        'win_melhor': 'MEJOR COINCIDENCIA',
        'win_inicio': 'Inicio',
        'win_virus': 'Protección antivirus y contra amenazas',
        'win_conta': 'Protección de cuentas',
        'win_firewall': 'Firewall y protección de red',
        'win_aplicativos': 'Control de aplicaciones y navegador',
        'win_seguranca_rapida': 'Seguridad de un vistazo',
        'win_ransomware_titulo': 'Protección contra ransomware',
        'win_ransomware': 'Administrar la protección contra ransomware',
        'win_cfa': 'Acceso controlado a carpetas',
        'win_ligado': 'Activado',
        'win_historico': 'Historial de bloqueos  ·  Carpetas protegidas',
        'win_permitir': 'Permitir una aplicación a través del Acceso controlado a carpetas',
        'win_adicionar': 'Agregar una aplicación permitida',
        'win_recentes': 'Aplicaciones bloqueadas recientemente',
        'win_procurar': 'Examinar todas las aplicaciones',

        'aviso_titulo': 'Antes de empezar',
        'aviso_intro': 'Este programa fue creado por un jugador, de forma independiente. Es gratuito, de código '
                       'abierto y NO es oficial.',
        'aviso_ponto_1': 'Cambia SOLO las misiones de los mapas que elijas. Perfil, dinero, habilidades, armas, '
                         'animales y trofeos no cambian.',
        'aviso_ponto_3': 'Puede tener fallos. Antes de modificar la partida, te recomendamos hacer la copia de la '
                         'partida completa ("{bt_backup}") y cerrar el juego.',
        'aviso_apoio': 'El programa es gratuito y siempre lo será. Si te ayuda, considera apoyar el proyecto.',
        'bt_apoiar_curto': '☕  Apoyar',
        'aviso_github': 'Código abierto en GitHub',
        'bt_backup_agora': 'Hacer copia ahora',

        'apoio_pergunta': '¿Te gustó {programa}?',
        'apoio_texto': 'Es gratuito y lo hizo un jugador para la comunidad de theHunter: Call of the Wild. Si te '
                       'ayudó, cualquier cantidad ayuda a mantener vivo el proyecto.',
        'apoio_bmc_sub': 'Tarjeta o PayPal  ·  todo el mundo',
        'apoio_livepix_sub': 'Pix  ·  Brasil',
        'apoio_sem_dinheiro': '¿Sin dinero de sobra? También ayuda:',
        'apoio_estrela': '⭐ estrella en GitHub',
        'apoio_compartilhar': 'compartir con amigos',
        'apoio_erros': 'avisar de errores',
        'apoio_obrigado': '¡Gracias! ♥  — {autor}',
        'apoio_link_copiado': '¡Enlace copiado! Pégalo para tus amigos.',

        'intro_pular': 'Saltar tutorial',
        'il_mantem': '✓ sigue igual',
        'il_recomeca': '↺ empieza de nuevo',
        'il_clique_caixinha': 'Haz clic en la casilla para marcar el mapa',
        'il_abra_jogo': 'Abre el juego normalmente',
        'il_local': '¿Preguntó la nube? Elige la versión LOCAL',
        'il_entre_mapa': 'Entra en el mapa: las misiones empiezan de cero',
        # ---- 0.9.8
        'passo_verif_titulo': 'Comprobación antes de empezar',
        'link_verificar_de_novo': 'Comprobar de nuevo',
        'status_bloqueado': '●  Windows está bloqueando el programa: mira el aviso amarillo de arriba',
        'bt_novo_backup': '💾  Hacer una copia nueva',
        'link_marcar_todos': 'Marcar todos',
        'link_desmarcar_todos': 'Desmarcar todos',
        'desfazer': '¿Necesitas deshacer?',
        'link_como_desfazer': '¿Cómo funciona?',
        'desfazer_sub': '¿Cambiaste de idea o algo salió mal? Puedes volver atrás. Elige qué quieres recuperar:',
        'bt_restaurar_missoes': '↺  Restaurar misiones',
        'desc_restaurar_missoes': 'Devuelve SOLO las misiones a como estaban en una copia automática. Incluye la '
                                  'copia original 🔒, de antes del primer uso.',
        'bt_restaurar_save_curto': '↺  Restaurar partida completa',
        'desc_restaurar_save': 'Devuelve la partida ENTERA (todo el juego) a como estaba en una copia completa hecha '
                               'por ti.',
        'espaco_backups': 'Las copias ocupan {tamanho}',
        'agradecimento': 'Muchas gracias a los amigos que ayudaron con pruebas, comentarios y sugerencias',
        'backup_original': 'Copia original (antes del primer uso)',
        'rest_original_nota': '🔒 La copia original guarda tus misiones como estaban antes de usar el programa por '
                              'primera vez. Nunca se borra.',
        'backup_protegido_save': '🔒 protegida (hasta {dias} días)',
        'limite_backups_save': 'Se guardan hasta {n} copias completas. La más antigua queda protegida (🔒) hasta '
                               '{dias} días; después, la protección pasa a la siguiente. La copia más reciente nunca '
                               'se borra.',
        'aviso_ponto_2': 'Hace una copia sola antes de cada cambio y guarda PARA SIEMPRE la copia original de tus '
                         'misiones, de antes del primer uso. Puedes deshacer cuando quieras.',

        'conf_janela': 'Confirmar el reinicio',
        'conf_titulo_um': '¿Reiniciar las misiones de 1 mapa?',
        'conf_titulo_varios': '¿Reiniciar las misiones de {n} mapas?',
        'conf_save': 'Partida: {save}',
        'conf_hoje': 'hoy: {c} de {t} completadas',
        'conf_zero': 'empieza desde cero',
        'conf_mais': '+ {n} mapa(s) más',
        'conf_outros': 'Los otros {n} mapa(s) no cambian.',
        'conf_backup': 'Antes se hace una copia de las misiones, automáticamente.',
        'conf_desfazer': '¿Cambias de idea después? Usa "{restaurar}" en el cuadro "¿Necesitas deshacer?".',
        'conf_sim_um': '↺  Sí, reiniciar 1 mapa',
        'conf_sim_varios': '↺  Sí, reiniciar {n} mapas',

        'pronto_janela': '¡Listo!',
        'pronto_titulo_um': '¡Listo! Se reiniciaron las misiones de 1 mapa.',
        'pronto_titulo_varios': '¡Listo! Se reiniciaron las misiones de {n} mapas.',
        'pronto_sub': 'Los demás mapas siguen como estaban, y se guardó una copia de seguridad.',
        'pronto_agora': 'Qué hacer ahora',
        'pronto_outros': 'Reiniciar otros mapas',
        'pronto_desfazer': 'Deshacer este reinicio',

        'apelido_janela': 'Copia de la partida completa',
        'apelido_titulo': '¿Ponerle un nombre a esta copia?',
        'apelido_texto': 'Opcional: un nombre te ayuda a reconocer esta copia después, al restaurar. Puedes dejarlo '
                         'en blanco.',
        'apelido_exemplo': 'Ejemplo: antes de reiniciar Yukon, antes de comprar el DLC…',
        'apelido_fazer': '💾  Hacer copia',

        'intro_ultimo_botao': '¡Empezar!',
        'il_verif_1': 'Juego cerrado',
        'il_verif_2': 'Nada está usando los archivos de la partida',
        'il_verif_3': 'Steam abierto: normalmente no estorba',

        'desfazer_janela': 'Cómo deshacer',
        'desfazer_ultimo_botao': 'Entendido',
        'desfazer_passo_1': 'CÓMO DESHACER',
        'desfazer_passo_2': 'RESTAURAR MISIONES · 1',
        'desfazer_passo_3': 'RESTAURAR MISIONES · 2',
        'desfazer_passo_4': 'COPIA ORIGINAL',
        'desfazer_passo_5': 'PARTIDA COMPLETA',
        'desfazer_passo_6': 'DESPUÉS DE RESTAURAR',
        'il_amarelo': 'Amarillo = va a cambiar',
        'il_original_sempre': '🔒 Siempre arriba, nunca se borra',
        'il_apelido_exemplo': 'antes del DLC',
        'il_save_aviso': 'Todo lo jugado después de esa copia vuelve atrás',
        'il_restaurado': 'Todo vuelve como estaba en la copia',

        # ---- 0.9.9
        'p1_titulo': 'Verificación',
        'p2_titulo': 'Tu partida',
        'p3_titulo': 'Copia completa',
        'p4_titulo': 'Elige el mapa',
        'p5_titulo_um': '¿Qué hacer en este mapa?',
        'p5_titulo_varios': '¿Qué hacer en estos mapas?',
        'p5_travado': 'Completa los pasos de arriba',
        'p5_travado_sub': 'Cada paso desbloquea el siguiente. Así no se salta nada importante.',
        'p5_travado_texto': 'En la barra de arriba, de izquierda a derecha: revisa la verificación, confirma tu '
                            'partida y haz (o confirma) la copia completa. Después elige un mapa en la lista: este '
                            'panel muestra sus opciones.',
        'p5_escolha': 'Elige un mapa',
        'p5_escolha_sub_resetar': 'Marca uno o más mapas en la lista de la izquierda.',
        'p5_escolha_sub_voltar': 'Haz clic en un mapa de la lista de la izquierda.',
        'voltar_escolha_mapa': 'Haz clic en un mapa de la lista de la izquierda para ver en qué misión de la '
                               'historia estás y cuántas puedes retroceder.',
        'bt_li_aviso': 'Leí el aviso, quiero continuar',
        'bt_ver_o_que_fazer': 'Ver qué hacer',
        'status_avisos_aceitos': '●  Avisos leídos: puedes continuar',
        'selo_mais_recente': 'MÁS RECIENTE',
        'selo_nao_recente': 'no es la más reciente',
        'bt_e_este_save': 'Sí, es esta partida',
        'save_confirmado': 'Partida confirmada',
        'st_nivel': 'Nivel',
        'st_xp': 'XP',
        'st_dinheiro': 'Dinero',
        'st_missoes': 'Misiones',
        'p3_obrigatorio': 'Obligatorio antes de tocar las misiones: una copia de TODA la partida, para poder volver '
                          'atrás si hace falta.',
        'passo2_velho': 'Tu última copia completa tiene {dias} días  ·  {tamanho}. Recomendamos hacer una nueva.',
        'p3_velho_aceito': 'Usando la copia de {dias} días  ·  {tamanho}',
        'link_continuar_backup_velho': 'Seguir con la de {dias} días',
        'link_fazer_novo': 'Hacer una copia nueva',
        'backup_obrigatorio': 'Antes de tocar las misiones necesitas una copia de la partida completa (paso 3).\n\n'
                              '¿Hacer la copia ahora?',
        'passo4_nenhum': 'Marca al menos un mapa en la lista (paso 4).',
        'hist_n': 'Historia {c}/{t}',
        'missoes_c_de_t': '{c} de {t} misiones completadas',
        'voce_esta_em': 'Estás en: {nome}  ·  misión {n} de {t} de la historia',
        'historia_concluida': 'Historia completada ✓  ·  {t} misiones',
        'historia_concluida_curto': 'Historia completada',
        'mapa_zerado_banner': 'Misiones ya reiniciadas: el juego las recrea al entrar en el mapa.',
        'mapas_marcados_resumo': '{n} mapas marcados  ·  {c} misiones completadas en total',
        'modo_resetar': 'Reiniciar todo',
        'modo_resetar_sub': 'Borra todas las misiones de este mapa (historia y secundarias).',
        'modo_resetar_sub_varios': 'Borra todas las misiones de los mapas marcados (historia y secundarias).',
        'modo_voltar': 'Retroceder misiones de la historia',
        'modo_voltar_sub': 'Retrocede algunas misiones y las rehaces desde ahí.',
        'link_qual_escolher': '¿Cuál elegir? Mira la diferencia',
        'quantas_voltar': '¿Cuántas misiones retroceder?',
        'de_no_maximo': 'de máximo {n}',
        'recomecar_em': 'Vas a recomenzar en',
        'missao_n_de': 'misión {n} de {t} de la historia',
        'tambem_voltam': 'También retroceden {n} secundarias ligadas a esas misiones:',
        'tambem_volta_uma': 'También retrocede 1 secundaria ligada a esas misiones:',
        'nenhuma_secundaria': 'Ninguna secundaria retrocede con ellas.',
        'outras_nao_mudam': 'Las demás secundarias y los demás mapas no cambian.',
        'historia_de': 'Historia de {mapa}',
        'n_de_t_concluidas': '{c} de {t} completadas',
        'tag_recomeca': 'recomienza aquí',
        'tag_volta': 'retrocede',
        'tag_voce_esta': 'estás aquí',
        'missao_historia_n': 'Misión {n} de la historia',
        'missao_sem_nome': 'Misión secundaria',
        'voltar_sem_dados': 'Este mapa aún no tiene la información necesaria para retroceder misiones. Usa '
                            '"Reiniciar todo" si quieres empezar de nuevo.',
        'voltar_comeco': 'Todavía estás en la primera misión de la historia de este mapa: no hay nada que retroceder.',
        'voltar_mudou': 'Las misiones de este mapa cambiaron en una actualización del juego después de que las '
                        'jugaste, así que retroceder no es seguro. Usa "Reiniciar todo" si quieres empezar de nuevo.',
        'voltar_limite': 'Puedes retroceder como máximo {n}: antes hay misiones que cambiaron en una actualización '
                         'del juego.',
        'voltar_limite_primeira': 'Puedes retroceder como máximo {n}: la primera misión del mapa no se puede '
                                  'retroceder (el juego ya la cambia cuando entras al mapa).',
        'voltar_mudou_primeira': 'Aquí no se puede retroceder: la primera misión del mapa no se puede retroceder (el '
                                 'juego ya la cambia cuando entras al mapa). Usa "Reiniciar todo" para empezar de nuevo.',
        'voltar_zerado': 'Las misiones de este mapa ya están reiniciadas: no hay nada que retroceder.',
        'nomes_sem_jogo': 'Los nombres de las misiones vienen del juego instalado en tu PC, que no se encontró.',
        'link_escolher_jogo': 'Elegir la carpeta del juego',
        'titulo_escolher_jogo': 'Elige la carpeta del juego (la que tiene la carpeta archives_win64)',
        'pasta_jogo_invalida': 'Esta carpeta no parece ser la del juego. Elige la carpeta "theHunterCotW", que '
                               'tiene dentro la carpeta "archives_win64".',
        'bt_voltar_nenhum': '⏪  Retroceder misiones',
        'bt_voltar_1': '⏪  Retroceder 1 misión en {mapa}',
        'bt_voltar_n': '⏪  Retroceder {n} misiones en {mapa}',
        'bt_recomecar_atual': '↺  Recomenzar la misión actual en {mapa}',
        'nao_mostrar_mais': 'No mostrar más automáticamente (sigue en el enlace de la ventana)',
        'zero_explica': '0 = recomienza solo la misión en la que estás, desde el principio (útil si se trabó).',
        'do_comeco': '  ·  desde el principio',
        'confv_titulo_0': '¿Recomenzar la misión actual?',
        'titulo_recomecar': 'Antes de recomenzar la misión actual en {mapa}',
        'acao_voltar_aviso': 'Antes se hace una copia. Al rehacer las misiones, el juego puede dar XP y dinero otra '
                             'vez.',
        'acao_resetar_aviso': 'Antes se hace una copia. Los demás mapas no cambian.',
        'mapas_marcados': 'Mapas marcados',
        'chip_mapa': '{nome}  ·  {c}/{t} misiones',
        'nenhum_mapa_marcado': 'Marca uno o más mapas en la lista de la izquierda (en las casillas).',
        'oque_acontece': 'Qué pasa',
        'oque_acontece_txt': 'Todas las misiones de esos mapas vuelven al principio, como con un personaje nuevo. '
                             'Empiezas la historia desde cero al entrar en el mapa.',
        'oque_nao_muda': 'Qué NO cambia',
        'oque_nao_muda_txt': 'Los demás mapas, tu nivel, XP, dinero, armas y trofeos. Antes se hace una copia de las '
                             'misiones, y puedes deshacer cuando quieras.',
        'dica_voltar': '¿Solo quieres rehacer algunas misiones en vez de todo? Elige "Retroceder misiones de la '
                       'historia".',
        'desfazer_sempre': 'Siempre disponible  ·  la copia original 🔒 nunca se borra',
        'confv_titulo': '¿Retroceder {n} misiones?',
        'confv_titulo_1': '¿Retroceder 1 misión?',
        'confv_de': 'Hoy estás en',
        'confv_para': 'Vas a recomenzar en',
        'confv_sec': 'También retroceden (ligadas a esas misiones): {nomes}.',
        'confv_outros': 'Las demás misiones y los demás mapas no cambian.',
        'confv_xp': 'Al rehacer las misiones, el juego puede dar XP y dinero otra vez.',
        'confv_sim': 'Retroceder misiones',
        'prontov_titulo': '¡Listo! Misiones retrocedidas',
        'prontov_sub': 'En {mapa}, recomienzas en: {nome}.',
        'prontov_entre': 'Entra en el mapa: la misión ya estará activa para rehacerla.',
        'titulo_voltar': 'Antes de retroceder misiones en {mapa} ({n})',
        'erro_voltar_mudou': 'Las misiones de este mapa cambiaron en una actualización del juego. Por seguridad, no '
                             'se cambió nada.',
        'erro_voltar_invalido': 'No se puede retroceder esa cantidad de misiones en este mapa (la partida puede '
                                'haber cambiado). No se cambió nada.',
        'nao_foi_possivel_voltar': 'No se pudieron retroceder las misiones. No se cambió nada.\n\n{texto}',
        'confirmar_voltar': '¿Retroceder {n} misión(es) de la historia en {mapa}?\n\nVas a recomenzar en: {nome}.\n\n'
                            'Antes se hace una copia de las misiones.',
        'voltar_ok': '¡Listo! En {mapa}, recomienzas en: {nome}.',
        'il_backup_dias': 'Si tu última copia tiene más de {dias} días, te sugiero hacer una nueva (pero puedes seguir).',
        'il_dois_caminhos': 'Dos caminos: empezar todo el mapa de nuevo, o retroceder solo algunas misiones.',
        'il_exemplo_voltar': 'Estabas en la misión 5 y retrocediste 2: recomienzas en la 3. Las misiones 3, 4 y 5 '
                             'retroceden.',
        'il_sec_ligada': 'Secundaria ligada: retrocede también',
        'il_sec_solta': 'Otra secundaria: no cambia',
        'il_seguro_backup': 'Siempre se hace antes una copia de las misiones.',
        'il_seguro_desfazer': '¿Cambiaste de idea? "Restaurar misiones" lo devuelve como estaba.',
        'il_seguro_xp': 'Al rehacer las misiones, el juego puede dar XP y dinero otra vez.',
        'modos_janela': '¿Reiniciar todo o retroceder misiones?',
        'modos_ultimo_botao': 'Entendido',
        'modos_passo_1': 'LA DIFERENCIA',
        'modos_passo_3': 'SECUNDARIAS',
        'modos_passo_4': 'SEGURIDAD',

        # ---- aspecto Prancheta (1.0)
        'bt_ajuda': 'Ayuda',
        'bt_configuracoes': 'Configuración',
        'bt_sobre': 'Acerca de',
        'cfg_idioma': 'Idioma',
        'cfg_tema': 'Tema',
        'cfg_logs': 'Abrir los registros',
        'cfg_pasta_backups': 'Abrir la carpeta de copias',
        'chip_verif_ok': 'Todo listo',
        'chip_verif_avisos': '{n} aviso(s)',
        'chip_verif_lidos': 'Avisos leídos',
        'chip_verif_impede': 'Algo lo impide',
        'chip_verif_bloqueado': 'Windows está bloqueando',
        'chip_verif_esperando': 'Verificando…',
        'chip_save_nenhum': 'No la encontré',
        'chip_save_nivel': 'nivel {n}',
        'chip_backup_nenhum': 'Ninguna aún',
        'chip_backup_dias': 'hace {dias} días',
        'chip_travado': 'después del anterior',
        'link_trocar_save': '⇄  Cambiar partida',
        'mapas_titulo': 'Mapas',
        'buscar_mapa': 'Buscar mapa…',
        'filtro_todos': 'Todos',
        'filtro_progresso': 'Con progreso',
        'busca_nada': 'No encontré ningún mapa.',
        'seg_resetar': 'Reiniciar todo',
        'seg_voltar': 'Retroceder misiones',
        'arraste_para_tras': 'Arrastra hacia atrás',
        'voltam_varias': 'Las misiones {a} a {b} vuelven al principio',
        'volta_uma': 'La misión {a} vuelve al principio',
        'recomeca_atual': 'La misión {a} empieza de nuevo desde el principio',
        'mais_secundarias': ', junto con {n} misión(es) secundaria(s) ligada(s) a ellas.',
        'sem_secundarias': '.',
        'outros_nao_mudam': 'Los demás mapas, tu nivel, dinero, armas y trofeos no cambian. Antes hago una copia '
                            'de las misiones.',
        'o_que_volta': 'Lo que vuelve',
        'o_que_volta_nomes': 'Lo que vuelve (nombres leídos de tu juego)',
        'estado_concluida': 'completada',
        'estado_andamento': 'en curso',
        'n_secundarias_ligadas': '{n} secundaria(s) ligada(s)',
        'abrir_pela': 'Después, abre el juego desde {plat}.',
        'abrir_pelo_jogo': 'Después, abre el juego como siempre.',
        'legenda_restaurar_missoes': 'devuelve solo las misiones, de antes de un cambio',
        'legenda_restaurar_save': 'devuelve la partida entera y deshace todo lo que vino después',
        'link_youtube': '▶ YouTube',
        'sobre_desc': 'Reinicia o retrocede las misiones de un mapa de theHunter: Call of the Wild, sin tocar los '
                      'demás.',
        'sobre_versao': 'Versión {versao}',
        'sobre_reportar': 'Informar un problema',
        'sobre_creditos': 'Créditos',
        'sobre_creditos_txt': 'Hecho con Python, Tkinter, Pillow y PyInstaller. Fuentes Nunito, Manrope y Lato (SIL Open Font License). Fotos de los mapas: de autoría de Sheeerpha, tomadas en el juego. Emblemas de los mapas: © Expansive Worlds / Avalanche Studios.',
        'sobre_aviso': 'Aviso',
        'sobre_aviso_txt': 'Proyecto de fan, gratuito y de código abierto (licencia MIT). No es oficial ni tiene '
                           'relación con Expansive Worlds ni Avalanche Studios.',
        'sobre_pastas': 'Carpetas del programa',
        'bt_pasta_backups': 'Copias',
        'bt_pasta_config': 'Configuración',
        'bt_pasta_logs': 'Registros',
        'cfg_acessibilidade': 'Accesibilidad',
        'cfg_tamanho_texto': 'Tamaño del texto',
        'cfg_daltonismo': 'Daltonismo',
        'dalt_nenhum': 'Ninguno',
        'dalt_protan': 'Protan (rojo)',
        'dalt_deutan': 'Deutan (verde)',
        'dalt_tritan': 'Tritan (azul)',
        'dalt_acromato': 'Acromatopsia (gris)',
        'dalt_desc_nenhum': 'Colores normales del programa.',
        'dalt_desc_protan': 'Protanopía o protanomalía: el rojo se ve oscuro y se confunde con el verde y el marrón. Los colores pasan a azul, naranja y amarillo oliva.',
        'dalt_desc_deutan': 'Deuteranopía o deuteranomalía, el tipo más común: el verde, el rojo y el marrón se confunden. Los colores pasan a azul, naranja y amarillo oliva.',
        'dalt_desc_tritan': 'Tritanopía o tritanomalía (poco común): el azul se confunde con el verde y el amarillo con el rosa. Los colores pasan a verde azulado, rojo y magenta.',
        # ---- 1.0, etapa 4: partidas, carpetas, historial y caché
        'link_historico': 'Historial',
        'hist_titulo': 'Historial de esta partida',
        'hist_reset': 'Reinició las misiones de {mapas}',
        'hist_recomecar': 'Empezó de nuevo la misión actual de {mapa}',
        'hist_voltar': 'Retrocedió {n} misión(es) de la historia de {mapa}',
        'hist_restaurar_missoes': 'Restauró las misiones de la copia del {quando}',
        'hist_backup_save': 'Hizo una copia de seguridad de la partida completa',
        'hist_restaurar_save': 'Restauró la partida completa de la copia del {quando}',
        'hist_dos_backups': 'Lo hecho antes de la versión 1.0 lo armé con las copias que todavía existen, así que '
                            'pueden faltar los elementos más antiguos.',
        'hist_vazio': 'Todavía no cambié nada en esta partida. Todo lo que haga aquí (reiniciar, retroceder misiones, '
                      'copias y restauraciones) aparecerá en esta lista.',
        'pasta_sumida': 'Ya no encuentro la carpeta de una partida que conocía: {pasta}. Puede haber sido borrada, '
                        'renombrada o movida.',
        'link_esquecer': 'Olvidar esta carpeta',
        'pasta_sem_save_dentro': 'No encontré ninguna partida dentro de esa carpeta. Busca la carpeta "Avalanche '
                                 'Studios", dentro de Documentos, y elígela (o una carpeta dentro de ella).',
        'pasta_varios_saves': 'Encontré {n} partidas dentro de esa carpeta. Elegí la jugada más recientemente; para '
                              'usar otra, haz clic en "Cambiar partida".',
        'nao_encontrei_save_titulo': 'No encontré la partida por mi cuenta',
        'cartao_conta': 'Cuenta {id}',
        'origem_auto': 'encontrada automáticamente',
        'origem_manual': 'elegida por ti',
        'bt_trocar_save': 'Cambiar partida',
        'bt_fechar_trocar': 'Cerrar el cambio',
        'aviso_duas_plataformas': 'Este PC tiene partidas de Steam y de Epic. Estás cambiando la partida de {plat}: '
                                  'después, abre el juego desde {plat}. Si juegas en {outra}, cambia la partida antes.',
        'saves_comparar': 'Tus partidas',
        'saves_comparar_mapa': 'Tus partidas  ·  {mapa}',
        'saves_historia': 'historia {c}/{t}',
        'saves_sem_mapa': 'sin progreso en este mapa',
        'saves_missoes': '{n} misiones completadas',
        'saves_este': 'esta',
        'saves_usar': 'Usar esta',
        'il_abra_jogo_pela': 'Abre el juego desde {plat}',
        'cfg_limpar_cache': 'Borrar caché',
        'cache_titulo': 'Borrar caché',
        'cache_intro': 'Guardo algunas cosas solo para abrir más rápido. Borrar hace que vuelva a buscar todo; no '
                       'se borra nada importante.',
        'cache_apaga': 'Lo que se borra',
        'cache_apaga_txt': 'Los nombres de las misiones que leí del juego instalado\nLa carpeta del juego que había '
                           'encontrado\nLa última consulta de versión nueva\nLas carpetas de partidas que encontré '
                           'solo (las vuelvo a encontrar enseguida)\nLo que ya te mostré: la próxima vez que me '
                           'abras, será como la primera vez (bienvenida, elección del tema y tutoriales)',
        'cache_nao_apaga': 'Lo que NO se borra',
        'cache_nao_apaga_txt': 'Tus partidas y las copias de seguridad\nIdioma, tema y accesibilidad\nLas carpetas '
                               'de partidas que elegiste\nEl historial y los registros',
        'cache_quando': 'Úsalo cuando los nombres de las misiones estén mal, después de mover el juego de carpeta o si '
                        'la lista de partidas se ve rara.',
        'cache_bt_limpar': 'Borrar caché',
        'cache_pronto': 'Caché borrada. Volví a buscar las partidas y el juego.',
        'cache_reinicia': 'Después de borrar, me cierro y me abro de nuevo solo, como si fuera la primera vez.',
        # ---- etapa 5 (1.0): verificação nova e aviso de atualização do jogo
        'dica_mapa_atualizado': 'Una actualización del juego cambió misiones de este mapa después de que las jugaras.',
        'atualizacao_titulo': 'El juego cambió las misiones de este mapa',
        'atualizacao_texto': 'Una actualización del juego cambió {n} misión(es) de este mapa después de que las jugaras (se añadieron etapas nuevas). El programa no toca esas misiones, para no dañar la partida.',
        'atualizacao_nada_volta': 'Por eso, aquí no se pueden retroceder misiones. Si quieres empezar de nuevo, usa "Reiniciar todo" en este mapa: el juego crea las misiones otra vez, ya en la versión nueva.',
        'atualizacao_algumas_voltam': 'Aún puedes retroceder las misiones más recientes. Para llegar antes de esas, usa "Reiniciar todo" en este mapa.',
        'atualizacao_usar_resetar': 'Usar "Reiniciar todo" en este mapa',
        'reset_mapa_atualizado': 'Una actualización del juego cambió misiones de {mapas}. Reiniciar es lo seguro: el juego crea las misiones otra vez, ya en la versión nueva.',
        'verif_estado_ok': 'Todo listo',
        'verif_estado_ok_texto': 'Nada está usando los archivos de la partida. Puedes seguir.',
        'verif_estado_impede': 'Hay que resolverlo antes',
        'verif_estado_impede_texto': 'Algo de abajo impide cambiar la partida ahora. Resuelve cada punto (los botones ayudan); esta ventana comprueba sola cada 3 segundos y se libera cuando todo esté bien.',
        'verif_estado_atencao': 'Lee antes de seguir',
        'verif_estado_atencao_texto': 'Nada lo impide, pero los puntos de abajo pueden estorbar. Léelos y, si todo está bien, haz clic en "Leído, seguir" (o cierra la ventana) para continuar.',
        'verif_antes_impede_texto': 'Antes de cambiar la partida, resuelve los puntos de abajo.',
        'verif_antes_atencao_texto': 'Los puntos de abajo pueden estorbar. Léelos antes de continuar.',
        'verif_ok_lista': 'Comprobado: el juego está cerrado, ningún programa usa los archivos de la partida y nada está marcado como solo lectura.',
        'verif_sair_do_programa': 'Salir del programa',
        'verif_sair_confirmar': '¿Cerrar el programa ahora? No se cambió nada.',
        'bt_li_pode_seguir': 'Leído, seguir',
        'verif_resolvido': '¡Resuelto! Ahora todo está bien.',
        'verif_nao_fecha': 'Esta ventana solo se cierra cuando el problema esté resuelto. Si prefieres, usa "Salir del programa".',
        'bt_ver_detalhes': 'Ver detalles',
        'verif_dica_impede': 'Haz clic en "Ver detalles" para ver qué hacer.',
        'verif_dica_atencao': 'Haz clic en "Ver detalles" para leer los avisos, o en "Leí el aviso, quiero continuar".',
        'item_titulo_jogo': 'El juego está abierto',
        'item_titulo_em_uso': 'Archivo de la partida en uso',
        'item_titulo_somente_leitura': 'Archivos de solo lectura',
        'item_titulo_nuvem': 'Partida dentro de una carpeta en la nube',
        'item_titulo_steam': 'Steam abierto',
        'item_titulo_epic': 'Epic Games Launcher abierto',
        'item_titulo_onedrive': 'OneDrive abierto',
        'item_titulo_googledrive': 'Google Drive abierto',
        'item_titulo_dropbox': 'Dropbox abierto',
        # ---- etapa 6 (1.0): tutoriais em 1ª pessoa, caixas no visual do app, guia do Defender
        'cx_sim': 'Sí',
        'cx_nao': 'No',
        'cx_ok': 'OK',
        'intro_passo_1': 'BIENVENIDA',
        'intro_passo_2': 'PASO 1',
        'intro_passo_3': 'PASO 2',
        'intro_passo_4': 'PASO 3',
        'intro_passo_5': 'MAPAS',
        'intro_passo_6': 'QUÉ HACER',
        'intro_passo_7': 'DESPUÉS',
        'intro_titulo_1': '¡Hola! Reinicio solo el mapa que quieras',
        'intro_texto_1': 'En el juego, reiniciar las misiones borra las de TODOS los mapas. Conmigo tú eliges: reinicio solo los mapas que marques (o retrocedo solo algunas misiones de la historia), y el resto sigue igual.\n\nTe muestro mi ventana, de arriba abajo. Toma 1 minuto.',
        'intro_titulo_2': 'Primero, compruebo todo',
        'intro_texto_2': 'Antes de tocar la partida, compruebo si el juego, Steam u otro programa está usando los archivos. Si todo está bien, el paso 1 recibe un ✓ verde.\n\nSi algo estorba, te aviso en la franja de arriba: haz clic en "{detalhes}" para ver qué es y cómo resolverlo.',
        'intro_titulo_3': 'Después, confirma que es tu partida',
        'intro_texto_3': 'Encuentro tu partida solo (Steam o Epic) y muestro el nivel, la XP y el dinero del personaje. El sello "MÁS RECIENTE" marca la partida jugada por última vez.\n\nSi es esa, haz clic en "{e_este}". Si no, usa "{trocar}" o "{escolher_pasta}".',
        'intro_titulo_4': 'Una copia de seguridad de toda la partida',
        'intro_texto_4': 'Antes del primer cambio, guardo una copia de TODOS los archivos de la partida. Puedes darle un apodo para reconocerla después.\n\nSi la última copia tiene más de {dias_velho} días, te sugiero hacer otra (pero te dejo seguir).',
        'intro_titulo_5': 'Elige el mapa',
        'intro_texto_5': 'Haz clic en el mapa de la lista. La barrita muestra cuánto de la historia has hecho (ej.: "Historia 5/8"). Para encontrarlo rápido, usa la búsqueda o el filtro "Con progreso".\n\nUn ⚠ junto al nombre significa que una actualización del juego cambió misiones de ese mapa: lo explico todo en el panel.',
        'intro_titulo_6': 'Reiniciar todo o retroceder misiones',
        'intro_texto_6': 'En el panel del mapa eliges: "Reiniciar todo" (pongo a cero todas las misiones del mapa) o "Retroceder misiones de la historia" (retrocedo solo algunas, y las rehaces desde ahí).\n\n¿Dudas? Haz clic en "{qual_escolher}". Cierra el juego antes de que yo cambie algo.',
        'intro_titulo_7': 'Después, a jugar',
        'intro_texto_7': 'Abre el juego por la plataforma de la partida (siempre te recuerdo cuál: STEAM o EPIC). Si Steam Cloud o Epic Cloud pregunta qué versión usar, elige la LOCAL (de este ordenador).\n\n¿Quieres ver esto otra vez? Haz clic en "{ajuda}", arriba. ¡Buena caza!',
        'modos_passo_2': 'HASTA DÓNDE',
        'modos_titulo_1': 'Empezar todo de nuevo o solo una parte',
        'modos_texto_1': '"Reiniciar todo": pongo a cero TODAS las misiones del mapa (historia y secundarias), como un personaje nuevo.\n\n"Retroceder misiones de la historia": retrocedo solo algunas misiones de la historia; las anteriores siguen hechas y las rehaces desde ahí. Ideal para una misión atascada o para volver a jugar una parte.',
        'modos_titulo_2': 'Elige hasta dónde retroceder',
        'modos_texto_2': 'Usa − y +, haz clic o arrastra en la línea del tiempo (las flechas del teclado y la rueda del ratón también funcionan). Me detengo en cada misión que se puede elegir, muestro dónde vas a empezar y pinto de naranja todo lo que retrocede.\n\nEl máximo es lo que ya hiciste en ese mapa.',
        'modos_titulo_3': 'Las secundarias ligadas retroceden también',
        'modos_texto_3': 'Algunas secundarias solo existen después de ciertas misiones de la historia. Si esas misiones retroceden, retrocedo también las secundarias ligadas, para que el juego no se pierda.\n\nLas demás secundarias y los demás mapas no cambian. Te lo muestro todo antes de confirmar.',
        'modos_titulo_4': 'Siempre con copia de seguridad',
        'modos_texto_4': 'Antes de retroceder o reiniciar, hago solo una copia de las misiones. Si cambias de idea, usa "{restaurar}" en el cuadro "{desfazer}".\n\nAl rehacer las misiones, el juego puede dar XP y dinero otra vez.',
        'desfazer_titulo_1': 'Sí, tiene vuelta atrás',
        'desfazer_texto_1': 'En el cuadro "{desfazer}", abajo, hay dos botones:\n•  "{restaurar}": devuelvo SOLO las misiones, como estaban en una copia. Es lo correcto para deshacer un reinicio o un retroceso.\n•  "{restaurar_save}": devuelvo la partida ENTERA (dinero, armas, trofeos, todo). Úsalo solo si algo salió muy mal.\n\nEn "Historial" ves todo lo que ya hice en esta partida.',
        'desfazer_titulo_2': 'Elige la copia',
        'desfazer_texto_2': 'Haz clic en "{restaurar}". Muestro las copias de las misiones: la 🔒 copia original siempre arriba y, debajo, las demás, de la más nueva a la más antigua. Cada una dice por qué se hizo (ej.: "Antes de reiniciar Te Awaroa").\n\nPara deshacer el último cambio, elige la primera justo debajo del 🔒.',
        'desfazer_titulo_3': 'Revisa y confirma',
        'desfazer_texto_3': 'Abajo muestro cada mapa "Ahora" y "Después de restaurar". Las filas AMARILLAS son las que van a cambiar.\n\nSi está bien, haz clic en "Restaurar esta copia" y confirma. Antes guardo las misiones de ahora en una copia, así que puedes volver atrás otra vez.',
        'desfazer_titulo_4': 'Tu copia original 🔒',
        'desfazer_texto_4': 'La primera vez que me usas, guardo tus misiones como estaban. Esa copia original se queda PARA SIEMPRE: la limpieza automática nunca la borra.\n\nPara dejar todo como era: "{restaurar}" → la fila verde "🔒 Copia original", arriba → "Restaurar esta copia".',
        'desfazer_titulo_5': 'Restaurar la partida entera',
        'desfazer_texto_5': 'Haz clic en "{restaurar_save}" y elige una copia completa (el apodo que le diste aparece en la lista).\n\nAtención: TODO lo que jugaste después de esa copia retrocede, no solo las misiones. Antes guardo la partida de ahora, por seguridad.',
        'desfazer_titulo_6': 'Después de restaurar',
        'desfazer_texto_6': 'Abre el juego por la plataforma de la partida (STEAM o EPIC). Si Steam Cloud o Epic Cloud pregunta qué versión usar, elige la LOCAL (de este ordenador); si eliges la de la nube, la restauración se deshace.\n\nListo: todo vuelve a quedar como en la copia elegida.',
        'guia_intro': 'Solo tienes que hacerlo una vez. Toma más o menos 1 minuto.',
        'guia_passo_5': 'Aplicaciones bloqueadas',
        'guia_passo_6': 'Si no estoy en la lista',
        'guia_texto_1': 'Haz clic en "Abrir Seguridad de Windows", aquí abajo: intento abrir directamente la página correcta (paso 4). Si no se abre, busca "Seguridad de Windows" en el menú Inicio.',
        'guia_texto_2': 'Si se abrió en la pantalla de inicio, haz clic en "Protección antivirus y contra amenazas" (el icono del escudo).',
        'guia_texto_3': 'Baja hasta "Protección contra ransomware" y haz clic en "Administrar la protección contra ransomware".',
        'guia_texto_4': 'En "Acceso controlado a carpetas", haz clic en "Permitir una aplicación a través del Acceso controlado a carpetas". Si Windows pregunta si quieres permitir cambios, haz clic en "Sí".',
        'guia_texto_5': 'Haz clic en "+ Agregar una aplicación permitida" y luego en "Aplicaciones bloqueadas recientemente". Busca {exe} en la lista: al lado aparecen la ruta, la fecha y la hora del bloqueo{quando}. Haz clic en el + de esa fila y luego en "Ya lo permití, probar de nuevo".',
        'guia_quando': ' (el mío fue el {data}, a las {hora})',
        'guia_texto_6': '¿No estoy en la lista? Haz clic en "+ Agregar una aplicación permitida" y en "Examinar todas las aplicaciones". Copia mi carpeta (botón "Copiar", abajo), pégala en la barra de direcciones, arriba de la ventana que se abrió, y pulsa Enter. Haz clic en {exe} y en "Abrir".',
        'guia_caminho': 'Mi carpeta (para pegar en la barra de direcciones, en el paso 6):',
        'guia_aviso_mover': '⚠  Si me cambias de carpeta después, Windows me bloquea otra vez y hay que repetir esto.',
        'win_abrir': 'Abrir',
        'win_nome': 'Nombre',
        # ---- etapa 6 (1.0): estilos (Aparência) e backup de todos os saves na primeira vez
        'cfg_aparencia': 'Apariencia',
        'estilo_prancheta': 'Predeterminado',
        'estilo_lodge': 'Lodge',
        'estilo_rewind': 'Rewind',
        'estilo_diario': 'Diario de campo',
        'estilo_desc_prancheta': 'Limpio y ligero, como un portapapeles de misiones. (Nunito / Manrope)',
        'estilo_minimalista': 'Minimalista',
        'estilo_desc_minimalista': 'Muy limpio: blanco, gris y negro, con letra fina. (Lato Light)',
        'estilo_desc_lodge': 'Cabaña de caza: crema y latón en claro, casi negro en oscuro. (Outfit)',
        'estilo_desc_rewind': 'Moderno, gris frío y verde vivo, con aire de línea del tiempo. (Space Grotesk)',
        'estilo_desc_diario': 'Diario de campo: papel, tinta y cuero, con letra de libro. (Literata)',
        'todos_titulo': '¿Primera vez aquí? Empieza con una copia',
        'todos_texto': 'Encontré {n} partida(s) en este ordenador. Antes de nada, puedo guardar una copia completa de cada una (todos los archivos, de todas las plataformas). No cambia nada en las partidas y tarda unos segundos.',
        'bt_backup_todos': 'Copiar todas ({n})',
        'todos_fazendo': 'Haciendo las copias...',
        'todos_ok': 'Copia hecha: {n} partida(s), {tamanho}.',
        'todos_falhas': '{n} copia(s) hecha(s), {f} falló/fallaron. Mira los registros.',
        'apelido_todos': 'Primer uso (copia de todas las partidas)',
        'dalt_desc_acromato': 'Acromatopsia (ver en tonos de gris): los colores se distinguen por la claridad. El tema oscuro suele molestar menos a la vista.',
        'cfg_contraste': 'Alto contraste',
        'cfg_animacoes': 'Reducir animaciones',
        'cfg_fonte_simples': 'Fuente simple (la de Windows)',
        'cfg_acess_dica': 'Los avisos siempre tienen icono y texto, nunca solo color.',
        # etapa 7 (1.0): mensagens, balão, Hall da fama e janela ao fechar
        'balao_raro': 'Hallazgo raro',
        'balao_dica': 'Consejo',
        'hall_criacao': 'Ayuda con pruebas y sugerencias',
        'hall_canal': 'Apoyo al canal',
        'hall_ver_canal': '▶ canal',
        'hall_fechar': 'Cerrar',
        'fechar_janela': 'Hasta luego',
        'fechar_continuar': 'Seguir en la app',
        'fechar_fechar': 'Cerrar (Enter)',
        'fechar_rodape': 'versión {versao}  ·  hecho por {autor}',
        'cfg_zoeira': 'Bromas (mensajes graciosos)',
        'cfg_zoeira_dica': 'Si está desactivado, solo quedan los mensajes que explican.',
        'pronto_canal': '▶ Canal de Sherpa',
        # faixa com vários mapas (1.0)
        'banner_n_mapas': '{n} mapas',
        'banner_missoes_total': '{c} misiones completadas en total',
        # etapa 8 (1.0): atualização, sugestão, achados raros
        'atu_titulo': 'Versión nueva',
        'atu_o_que_mudou': 'Qué cambió',
        'atu_sem_notas': 'Sherpa no escribió notas para esta versión.',
        'atu_seguro': 'Solo descargo del GitHub del proyecto, reviso el archivo y lo cambio en el mismo lugar donde estoy hoy. Tus partidas, copias y ajustes no cambian.',
        'atu_manual': 'Tal como me estás ejecutando ahora, no puedo cambiarme solo: el botón abre la página de descarga.',
        'bt_atualizar_agora': 'Actualizar ahora',
        'bt_abrir_pagina_baixar': 'Abrir la página de descarga',
        'bt_manter_versao': 'Quedarme con esta versión',
        'atu_titulo_baixando': 'Actualizando',
        'atu_baixando': 'Descargando: {feito} de {total} MB',
        'atu_baixando_sem_total': 'Descargando: {feito} MB',
        'atu_conferindo': 'Revisando y cambiando el programa…',
        'atu_ver_github': 'Ver en GitHub',
        'link_ver_atualizar': 'Ver y actualizar',
        'sug_titulo': 'Enviar sugerencia',
        'sug_sub': 'Idea, error, elogio o queja: le llega directo a Sherpa. Él lo lee todo.',
        'sug_ideia': '💡 Idea',
        'sug_erro': '🐞 Error',
        'sug_elogio': '♥ Elogio',
        'sug_outro': 'Otro',
        'sug_placeholder': 'Cuéntalo aquí…',
        'sug_contato': 'Tu contacto (opcional, solo si quieres respuesta): Discord, e-mail o apodo',
        'sug_log': 'Enviar también el registro de la app (log), para ayudar a encontrar el problema. No tiene tu nombre, ni el nombre del PC, ni tu cuenta.',
        'bt_enviar': 'Enviar',
        'sug_enviando': 'Enviando…',
        'sug_vazio': 'Escribe algo antes de enviar.',
        'sug_github': 'El envío directo todavía no está activado. Copié tu texto y voy a abrir la página de problemas de GitHub: solo pégalo allí.',
        'sug_detalhes_erro': 'Detalles del error (se envían juntos):',
        'bt_enviar_erro': '📨 Enviar este error',
        'link_sugestao': '💬 Enviar sugerencia',
        'hall_achados': '🥚 Hallazgos raros',
        'hall_achados_n': '{n} de {total}',
        'hall_achados_dica': 'Haz clic en un huevito dorado para leerlo otra vez. Los que tienen 🔒 siguen escondidos.',
        'balao_ver_colecao': 'Ver colección ♥',
        'balao_novo': 'Nuevo',
        'balao_n_de': '{n} de {total}',
        'balao_psiu': 'Psst',
        # 1.0: nome Mission Rewind e modo dev
        'subtitulo': 'Aplicación que te facilita a ti, jugador, reiniciar y/o retroceder misiones en mapas '
                     'específicos del juego theHunter: Call of the Wild.',
        'titulo_avancar': 'Antes de avanzar misiones en {mapa} ({n})',
        'hist_avancar': 'Avanzó {n} misión(es) de la historia de {mapa} (modo dev)',
        # 1.0: escolher o tema na primeira vez
        'tema_escolha_titulo': '¿Cómo prefieres verlo?',
        'tema_claro': 'Claro',
        'tema_escuro': 'Oscuro',
        'tema_escolha_texto': 'Haz clic en el interruptor para cambiar entre claro y oscuro. ¿Necesitas letras más grandes, más contraste o colores para daltonismo? Está en ⚙ Configuración, en la esquina superior derecha.',
    },
}
