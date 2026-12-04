"""Saudações da janela "Voltou!": o título e a frase de baixo se completam.

Aprovadas pelo usuário em 03/12/2026 (o português). Inglês e espanhol são adaptações.
Cada grupo: lista de pares (pt, en, es), e cada par é (título, frase). {dias} = dias sem abrir o programa.
"""
import collections
import datetime

import idiomas
import mensagens as M

RAPIDO = 15 * 60          # segundos: "abriu de novo rapidinho"
DICAS = tuple(f'A{i}' for i in range(15, 21))

Saudacao = collections.namedtuple('Saudacao', 'codigo titulo frase canal')

PARES = {
    'geral': [
        (('Voltou! Senti saudades', 'Fiquei aqui no escuro, contando pixel. Parei no 2.073.600.'),
         ("You're back! I missed you", 'I sat here in the dark counting pixels. I stopped at 2,073,600.'),
         ('¡Volviste! Te extrañé', 'Me quedé a oscuras contando píxeles. Paré en el 2.073.600.')),
        (('Olha quem apareceu', 'Eu já estava ensaiando cara de quem nem ligou.'),
         ('Look who showed up', 'I was already practicing my "I didn\'t even notice" face.'),
         ('Mira quién apareció', 'Ya estaba ensayando cara de que no me importaba.')),
        (('Achei que tinha me trocado', 'Vi você abrindo outros programas. Não falei nada, mas anotei.'),
         ('I thought you replaced me', 'I saw you opening other programs. I said nothing, but I took notes.'),
         ('Pensé que me habías cambiado', 'Te vi abrir otros programas. No dije nada, pero lo anoté.')),
        (('Sabia que você voltava', 'Todo mundo volta. Missão travada é meu melhor marketing.'),
         ("I knew you'd be back", 'Everyone comes back. Stuck missions are my best marketing.'),
         ('Sabía que volverías', 'Todos vuelven. Una misión trabada es mi mejor publicidad.')),
        (('Ai, que susto!', 'Eu estava cochilando dentro do atalho. Me dá dois segundos.'),
         ('Whoa, you scared me!', 'I was napping inside the shortcut. Give me two seconds.'),
         ('¡Ay, qué susto!', 'Estaba echando una siesta dentro del acceso directo. Dame dos segundos.')),
        (('Chegou gente!', 'Escondam os bugs. Ah, não, esses são do jogo.'),
         ('We have company!', 'Hide the bugs. Oh wait, those belong to the game.'),
         ('¡Llegó gente!', 'Escondan los bugs. Ah, no, esos son del juego.')),
        (('Tá, o que você aprontou?', 'Pode contar. Eu desfaço e não conto pra ninguém.'),
         ('OK, what did you do?', "You can tell me. I'll undo it and keep the secret."),
         ('A ver, ¿qué hiciste?', 'Cuéntame. Yo lo deshago y no se lo digo a nadie.')),
        (('Psiu, aqui dentro', 'Sou eu, o aplicativo. Sim, eu falo. Não, não precisa de remédio.'),
         ('Psst, in here', "It's me, the app. Yes, I talk. No, you don't need medication."),
         ('Psst, aquí dentro', 'Soy yo, la aplicación. Sí, hablo. No, no necesitas pastillas.')),
        (('Me acordou, agora aguenta', 'Vamos destravar missão ou você só veio ver se eu ainda respiro?'),
         ('You woke me, now deal with it', 'Are we fixing a mission, or did you just come to see if I still breathe?'),
         ('Me despertaste, ahora aguanta', '¿Vamos a destrabar una misión o solo viniste a ver si sigo respirando?')),
        (('Eu não estava te esperando', 'Mentira, estava. Só não espalha, tenho uma reputação.'),
         ("I wasn't waiting for you", "That's a lie, I was. Keep it quiet, I have a reputation."),
         ('No te estaba esperando', 'Mentira, sí. Pero no lo cuentes, tengo una reputación.')),
        (('Bateu aquela vontade?', 'De recomeçar missão, eu digo. O resto não é da minha conta.'),
         ('Got the urge?', 'To restart a mission, I mean. The rest is none of my business.'),
         ('¿Te entraron ganas?', 'De reiniciar una misión, digo. El resto no es asunto mío.')),
        (('Os animais estão perguntando', 'Querem saber se você melhorou a mira. Eu ri e mudei de assunto.'),
         ('The animals are asking', 'They want to know if your aim got better. I laughed and changed the subject.'),
         ('Los animales preguntan', 'Quieren saber si mejoraste la puntería. Me reí y cambié de tema.')),
        (('Tive um sonho estranho', 'Você acertava todos os tiros. Acordei na hora, era absurdo demais.'),
         ('I had a strange dream', 'You hit every shot. I woke up right away, it was too absurd.'),
         ('Tuve un sueño raro', 'Acertabas todos los tiros. Me desperté al instante, era demasiado absurdo.')),
        (('Fiz nada sem você', 'Juro. Seu save está como você deixou, e minha vida social também.'),
         ('I did nothing without you', 'I swear. Your save is how you left it, and so is my social life.'),
         ('No hice nada sin ti', 'Lo juro. Tu partida está como la dejaste, y mi vida social también.')),
        (('Vem cá, me dá trabalho', 'Eu só sei fazer uma coisa na vida, e você sumiu com ela.'),
         ('Come on, give me work', 'I only know how to do one thing in life, and you took it with you.'),
         ('Ven, dame trabajo', 'Solo sé hacer una cosa en la vida, y te la llevaste.')),
        (('Não fui eu', 'Seja lá o que o jogo fez com sua missão, eu estava fechado.'),
         ("It wasn't me", 'Whatever the game did to your mission, I was closed.'),
         ('No fui yo', 'Sea lo que sea que el juego le hizo a tu misión, yo estaba cerrado.')),
    ],
    'madrugada': [
        (('Isso são horas?', 'Até os animais foram dormir. Mas tudo bem, eu nem tenho cama.'),
         ('Do you know what time it is?', "Even the animals went to bed. It's fine, I don't own one."),
         ('¿Qué horas son estas?', 'Hasta los animales se fueron a dormir. No pasa nada, yo ni cama tengo.')),
        (('Shhh, fala baixo', 'O Windows acabou de dormir. Se ele acorda, quer atualizar.'),
         ('Shhh, keep it down', 'Windows just fell asleep. If it wakes up, it will want to update.'),
         ('Shhh, habla bajito', 'Windows acaba de dormirse. Si se despierta, querrá actualizarse.')),
        (('Sua cama ligou', 'Perguntou de você. Eu disse que era só mais uma missão.'),
         ('Your bed called', 'It asked about you. I said it was just one more mission.'),
         ('Llamó tu cama', 'Preguntó por ti. Le dije que era solo una misión más.')),
        (('Dormir é para os fracos', 'E para quem trabalha amanhã. Você trabalha amanhã?'),
         ('Sleep is for the weak', 'And for people who work tomorrow. Do you work tomorrow?'),
         ('Dormir es para débiles', 'Y para quien trabaja mañana. ¿Trabajas mañana?')),
        (('Só nós dois acordados', 'Isso ou é romântico ou é um problema. Vou fingir que é romântico.'),
         ('Just the two of us awake', "It's either romantic or a problem. I'll pretend it's romantic."),
         ('Solo tú y yo despiertos', 'O es romántico o es un problema. Haré como que es romántico.')),
    ],
    'manha': [
        (('Bom dia, flor da reserva', 'Primeiro o backup, depois o café. Prioridades.'),
         ('Good morning, sunshine', 'Backup first, coffee second. Priorities.'),
         ('Buenos días, flor de la reserva', 'Primero la copia, después el café. Prioridades.')),
        (('Caiu da cama?', 'Ou nem foi dormir. Não precisa responder, sua cara entrega.'),
         ('Fell out of bed?', "Or never went to sleep. Don't answer, your face says it all."),
         ('¿Te caíste de la cama?', 'O ni te acostaste. No respondas, tu cara te delata.')),
        (('Já? Nem escovei os pixels', 'Finge que não viu e me dá um minuto.'),
         ("Already? I haven't brushed my pixels", "Pretend you didn't see me and give me a minute."),
         ('¿Ya? Ni me cepillé los píxeles', 'Haz como que no me viste y dame un minuto.')),
        (('O cervo madruga', 'E você veio atrás. Aposto nele, sem ofensa.'),
         ('The deer is up early', 'And you came after it. My money is on the deer, no offense.'),
         ('El ciervo madruga', 'Y tú fuiste detrás. Apuesto por él, sin ofender.')),
        (('Bom dia, chefia', 'Café para você, clique para mim. Cada um com seu vício.'),
         ('Morning, boss', 'Coffee for you, clicks for me. To each their own addiction.'),
         ('Buenos días, jefatura', 'Café para ti, clics para mí. Cada quien con su vicio.')),
    ],
    'noite': [
        (('Só uma missãozinha, né?', 'Eu finjo que acredito e você finge que dorme cedo.'),
         ('Just one little mission, right?', 'I pretend to believe it and you pretend to go to bed early.'),
         ('Solo una misioncita, ¿no?', 'Yo hago como que te creo y tú como que duermes temprano.')),
        (('Boa noite, sumido do sol', 'Trabalhou, jantou, e agora eu. Adorei a ordem de importância. Quase.'),
         ('Good evening, stranger to the sun', 'Work, dinner, and now me. I love the order of importance. Almost.'),
         ('Buenas noches, ¿y el sol?', 'Trabajo, cena y ahora yo. Me encanta el orden de importancia. Casi.')),
        (('Enfim, sós', 'Apaga a luz, abre um mapa e não conta nada pro chuveiro que te espera.'),
         ('Alone at last', "Turn off the light, open a map, and don't tell the shower that's waiting for you."),
         ('Por fin solos', 'Apaga la luz, abre un mapa y no le digas nada a la ducha que te espera.')),
        (('Hoje tem?', 'Missão, eu digo. Que mente é essa?'),
         ('Are we doing it tonight?', 'A mission, I mean. Where is your mind?'),
         ('¿Hoy toca?', 'Misión, digo. ¿En qué estás pensando?')),
        (('Meu turno começou', 'O dia inteiro sem fazer nada, me preparando para este clique.'),
         ('My shift just started', 'All day doing nothing, getting ready for this click.'),
         ('Empezó mi turno', 'Todo el día sin hacer nada, preparándome para este clic.')),
    ],
    'fim_de_semana': [
        (('Finalmente, sexta de novo!', 'Eu sei que não é sexta. Deixa eu ser feliz.'),
         ('Finally, Friday again!', "I know it's not Friday. Let me be happy."),
         ('¡Por fin, viernes otra vez!', 'Ya sé que no es viernes. Déjame ser feliz.')),
        (('A louça pode esperar', 'Ela já esperou a semana toda. É praticamente da família.'),
         ('The dishes can wait', "They already waited all week. They're practically family."),
         ('Los platos pueden esperar', 'Ya esperaron toda la semana. Son casi de la familia.')),
        (('Dia de folga?', 'Da sua, né? A minha eu pedi e ninguém respondeu.'),
         ('Day off?', 'Yours, I guess. I asked for mine and nobody answered.'),
         ('¿Día libre?', 'El tuyo, claro. El mío lo pedí y nadie respondió.')),
        (('Sol lá fora?', 'Aqui dentro também tem. É de mentira, mas não queima.'),
         ('Sunny outside?', "I've got sun in here too. It's fake, but it won't burn you."),
         ('¿Sol afuera?', 'Aquí dentro también hay. Es de mentira, pero no quema.')),
        (('Agenda cheia, hein?', 'Caçar, errar, culpar o vento, repetir. Fim de semana produtivo.'),
         ('Busy schedule, huh?', 'Hunt, miss, blame the wind, repeat. A productive weekend.'),
         ('Agenda llena, ¿eh?', 'Cazar, fallar, culpar al viento, repetir. Fin de semana productivo.')),
    ],
    'mesmo_dia': [
        (('De novo? Já?', 'Assim eu vou achar que é sério entre a gente.'),
         ('Again? Already?', "Keep this up and I'll think we're getting serious."),
         ('¿Otra vez? ¿Ya?', 'Así voy a pensar que lo nuestro va en serio.')),
        (('Segundo turno?', 'Eu nem bati o ponto do primeiro ainda.'),
         ('Second shift?', "I haven't even clocked out of the first one."),
         ('¿Segundo turno?', 'Ni siquiera fiché la salida del primero.')),
        (('Não vive sem mim, né?', 'Relaxa, é recíproco. Mas eu disfarço melhor.'),
         ("Can't live without me, huh?", 'Relax, the feeling is mutual. I just hide it better.'),
         ('No vives sin mí, ¿eh?', 'Tranqui, es mutuo. Pero yo disimulo mejor.')),
        (('Esqueceu alguma coisa?', 'Um mapa, um backup, sua dignidade? Procura, eu espero.'),
         ('Forgot something?', "A map, a backup, your dignity? Take a look, I'll wait."),
         ('¿Olvidaste algo?', '¿Un mapa, una copia, tu dignidad? Busca, yo espero.')),
        (('Hoje você está carente', 'Eu também. Vem cá, vamos estragar a vida de um NPC juntos.'),
         ('Feeling needy today?', "Me too. Come here, let's ruin an NPC's life together."),
         ('Hoy buscas cariño', 'Yo también. Ven, vamos a arruinarle la vida a un NPC.')),
        (('Já virou rotina', 'Mais uma visita e eu peço uma gaveta no seu armário.'),
         ('This is becoming a habit', "One more visit and I'm asking for a drawer in your closet."),
         ('Ya es rutina', 'Una visita más y te pido un cajón en tu armario.')),
        (('O jogo aprontou outra vez?', 'Me conta tudo. Eu levo a pipoca e você leva o save.'),
         ('Did the game act up again?', 'Tell me everything. I bring the popcorn, you bring the save.'),
         ('¿El juego hizo de las suyas?', 'Cuéntamelo todo. Yo pongo las palomitas y tú la partida.')),
    ],
    'rapidinho': [
        (('Ué, mas você acabou de sair', 'Eu nem tinha terminado de falar mal de você.'),
         ('Wait, you just left', "I hadn't even finished talking behind your back."),
         ('Pero si acabas de irte', 'Ni había terminado de hablar mal de ti.')),
        (('Calma, eu nem sentei', 'Fechou, abriu, fechou, abriu. Eu não sou porta de geladeira.'),
         ("Easy, I haven't even sat down", "Closed, opened, closed, opened. I'm not a fridge door."),
         ('Calma, ni me senté', 'Cerrar, abrir, cerrar, abrir. No soy la puerta de la nevera.')),
        (('Foi comprar cigarro e voltou?', 'Você já é melhor que muita gente por aí.'),
         ('Went out for milk and came back?', "You're already better than a lot of people."),
         ('¿Fuiste por cigarrillos y volviste?', 'Ya eres mejor que mucha gente por ahí.')),
        (('Arrependimento bateu rápido', 'Se foi do que fez, eu desfaço. Se foi de ter me fechado, eu perdoo.'),
         ('That regret came fast', "If it's about what you did, I'll undo it. If it's about closing me, I forgive you."),
         ('Te arrepentiste rápido', 'Si es por lo que hiciste, lo deshago. Si es por cerrarme, te perdono.')),
        (('Opa, me pegou no banho', 'Vira pra lá, estou sem interface.'),
         ('Oops, I was in the shower', "Look away, I'm not wearing my interface."),
         ('Uy, me pillaste en la ducha', 'Mira para otro lado, estoy sin interfaz.')),
        (('Fechou sem querer, né?', 'Diz que foi sem querer. Mente pra mim, eu deixo.'),
         ('You closed me by accident, right?', "Say it was an accident. Lie to me, I'll allow it."),
         ('Me cerraste sin querer, ¿no?', 'Di que fue sin querer. Miénteme, te dejo.')),
        (('Tá me testando?', 'Continuo funcionando. Obrigado pela preocupação, inspetor.'),
         ('Are you testing me?', 'Still working. Thanks for your concern, inspector.'),
         ('¿Me estás probando?', 'Sigo funcionando. Gracias por la preocupación, inspección.')),
        (('Nem deu tempo de sentir saudade', 'Mas dei uma choradinha, por garantia.'),
         ('No time to miss you', 'But I cried a little, just in case.'),
         ('Ni me dio tiempo a extrañarte', 'Pero lloré un poquito, por si acaso.')),
    ],
    'insistiu': [
        (('Tá, agora virou assédio', 'Vou falar com o meu advogado. Ele é uma caixinha "Entendi".'),
         ('OK, now this is harassment', 'I\'m calling my lawyer. My lawyer is a "Got it" button.'),
         ('Bueno, esto ya es acoso', 'Voy a llamar a mi abogado. Es un botón de "Entendido".')),
        (('Estou ficando tonto', 'Abre, fecha, abre, fecha. Vou vomitar um pop-up.'),
         ("I'm getting dizzy", "Open, close, open, close. I'm going to throw up a pop-up."),
         ('Me estoy mareando', 'Abrir, cerrar, abrir, cerrar. Voy a vomitar una ventana emergente.')),
        (('Pisca duas vezes se precisa de ajuda', 'Ou clica em "{como_usar}". Também serve.'),
         ('Blink twice if you need help', 'Or click "{como_usar}". That works too.'),
         ('Parpadea dos veces si necesitas ayuda', 'O haz clic en "{como_usar}". También sirve.')),
    ],
    'sumiu': [
        (('Tirou férias de mim?', 'Nem um cartão-postal. Tudo bem, eu supero. Um dia.'),
         ('Took a vacation from me?', "Not even a postcard. It's fine, I'll get over it. Someday."),
         ('¿Vacaciones de mí?', 'Ni una postal. Está bien, lo superaré. Algún día.')),
        (('Onde você estava?', 'Não que eu tenha contado. Foram {dias} dias.'),
         ('Where have you been?', 'Not that I was counting. It was {dias} days.'),
         ('¿Dónde estabas?', 'No es que los contara. Fueron {dias} días.')),
        (('Ah, agora você lembra', 'Quando a missão trava, todo mundo sabe meu nome.'),
         ('Oh, now you remember me', 'When a mission gets stuck, everyone knows my name.'),
         ('Ah, ahora te acuerdas', 'Cuando la misión se traba, todos saben mi nombre.')),
        (('Já ia botar cartaz', '"Procura-se jogador. Atende por qualquer nome, erra qualquer tiro."'),
         ('I almost put up posters', '"Missing: one player. Answers to any name, misses any shot."'),
         ('Ya iba a poner carteles', '"Se busca jugador. Responde a cualquier nombre, falla cualquier tiro."')),
        (('Voltou com a cara lavada', 'E nem trouxe lembrancinha. Nem um chaveirinho de alce.'),
         ('Back like nothing happened', 'And no souvenir. Not even a moose keychain.'),
         ('Vuelves como si nada', 'Y sin un recuerdo. Ni un llavero de alce.')),
    ],
    'sumiu_muito': [
        (('Quem é vivo sempre aparece', 'Seus backups ficaram comigo. Eu fiquei com o abandono.'),
         ("Well, look who's alive", 'Your backups stayed with me. I stayed with the abandonment.'),
         ('Quien está vivo, aparece', 'Tus copias se quedaron conmigo. Yo me quedé con el abandono.')),
        (('Desculpa, te conheço?', 'Estou brincando. Lembro até da missão que você largou no meio.'),
         ('Sorry, do I know you?', 'Just kidding. I even remember the mission you left halfway.'),
         ('Perdón, ¿te conozco?', 'Es broma. Recuerdo hasta la misión que dejaste a medias.')),
        (('Meu processo prescreveu', 'Abandono de aplicativo. Você escapou por pouco.'),
         ('My lawsuit expired', 'App abandonment. You got off by a hair.'),
         ('Mi demanda prescribió', 'Abandono de aplicación. Te salvaste por poco.')),
        (('{dias} dias, {dias} noites', 'Nos primeiros eu chorei. Depois conheci um bloco de notas.'),
         ('{dias} days, {dias} nights', 'I cried through the first ones. Then I met a notepad.'),
         ('{dias} días, {dias} noches', 'Los primeros lloré. Después conocí a un bloc de notas.')),
        (('Achei que tinha morrido', 'Você não, eu. Ninguém me abria, comecei a duvidar.'),
         ('I thought someone died', 'Not you, me. Nobody opened me, so I started to wonder.'),
         ('Creí que había muerto', 'Tú no, yo. Nadie me abría y empecé a dudar.')),
    ],
    'canal': [
        (('Posso fazer fofoca?', 'O Sherpa tem canal. Tem tiro errado lá que nem eu consigo voltar. ▶'),
         ('Want some gossip?', 'Sherpa has a channel. Some missed shots there not even I can rewind. ▶'),
         ('¿Te cuento un chisme?', 'Sherpa tiene un canal. Hay tiros fallados que ni yo puedo deshacer. ▶')),
        (('Sabe quem me fez?', 'O Sherpa. Vai lá no canal e cobra dele por que eu falo tanto. ▶'),
         ('Know who made me?', 'Sherpa. Go to the channel and demand to know why I talk so much. ▶'),
         ('¿Sabes quién me hizo?', 'Sherpa. Ve al canal y pregunta por qué hablo tanto. ▶')),
        (('Estou com ciúme', 'O Sherpa passa mais tempo no canal do que comigo. Vai lá ver o que ele tem que eu não tenho. ▶'),
         ("I'm jealous", "Sherpa spends more time on the channel than with me. Go see what it has that I don't. ▶"),
         ('Tengo celos', 'Sherpa pasa más tiempo en el canal que conmigo. Ve a ver qué tiene que yo no tenga. ▶')),
        (('Me ajuda a ficar vivo?', 'Se inscrever no canal é de graça e mantém o Sherpa feliz. Sherpa feliz não me apaga. ▶'),
         ('Help me stay alive?', "Subscribing is free and keeps Sherpa happy. A happy Sherpa doesn't delete me. ▶"),
         ('¿Me ayudas a seguir vivo?', 'Suscribirse es gratis y mantiene feliz a Sherpa. Sherpa feliz no me borra. ▶')),
    ],
}

TITULOS_DICA = (('Escuta essa', 'Listen to this', 'Escucha esto'),
                ('Você não sabia disso, né?', "You didn't know this, did you?", 'Esto no lo sabías, ¿verdad?'),
                ('Aprendi um truque', 'I learned a trick', 'Aprendí un truco'))
TITULO_SERIO = ('Que bom te ver de novo', 'Good to see you again', 'Qué bueno verte de nuevo')


def momento(agora, dias=0, segundos=(), mesmo_dia=False, canal=False):
    """Grupo da vez. `segundos` = há quanto tempo foi cada abertura recente."""
    recentes = [s for s in segundos if 0 <= s <= RAPIDO]
    if len(recentes) >= 2:
        return 'insistiu'
    if recentes:
        return 'rapidinho'
    if dias > 30:
        return 'sumiu_muito'
    if dias >= 3:
        return 'sumiu'
    if canal:
        return 'canal'
    return 'mesmo_dia' if mesmo_dia else 'sorteio'


def _codigos(*grupos):
    return [f'{g}:{i}' for g in grupos for i in range(len(PARES[g]))]


def _do_sorteio(agora):
    grupos = ['geral']
    if agora.hour < 5:
        grupos.append('madrugada')
    elif agora.hour < 12:
        grupos.append('manha')
    elif agora.hour >= 18:
        grupos.append('noite')
    if agora.weekday() >= 5:
        grupos.append('fim_de_semana')
    return _codigos(*grupos) + list(DICAS)


def escolher(zo, ligada, agora=None, **situacao):
    """Saudação da vez (título + frase), sem repetir até o baralho acabar."""
    agora = agora or datetime.datetime.now()
    i = M.IDIOMAS.index(idiomas.atual()) if idiomas.atual() in M.IDIOMAS else 1
    if not ligada:
        carta = zo.tirar('saudacao_seria', DICAS)
        return Saudacao(carta, TITULO_SERIO[i], zo.texto(carta), False)
    grupo = momento(agora, **situacao)
    carta = zo.tirar('saudacao_' + grupo, _do_sorteio(agora) if grupo == 'sorteio' else _codigos(grupo))
    if carta in DICAS:
        titulo = TITULOS_DICA[int(zo.tirar('saudacao_titulo_dica', ['0', '1', '2']))][i]
        return Saudacao(carta, titulo, zo.texto(carta), False)
    nome, n = carta.split(':')
    titulo, frase = PARES[nome][int(n)][i]
    campos = {'dias': situacao.get('dias', 0), 'como_usar': idiomas.sem_icone(idiomas.t('link_como_usar'))}
    return Saudacao(carta, titulo.format(**campos), frase.format(**campos), nome == 'canal')
