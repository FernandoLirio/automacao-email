"""Decide se um e-mail é retorno de candidatura a emprego.

Regras fixas, sem IA: o conteúdo dos e-mails não é enviado a nenhum serviço.
Para ajustar o filtro, edite as listas abaixo. Os padrões são escritos em
minúsculas e sem acento, porque o texto é normalizado antes da comparação.
"""

import re
import unicodedata

CONTINUA = "continua"
ENCERRADO = "encerrado"
CONFERIR = "conferir"

# Plataformas de recrutamento: quase tudo que vem delas é sobre uma candidatura.
PLATAFORMAS = (
    "gupy.io", "gupy.com.br", "kenoby.com", "greenhouse.io", "greenhouse-mail.io",
    "lever.co", "workday.com", "myworkday.com", "myworkdayjobs.com", "ashbyhq.com",
    "smartrecruiters.com", "solides.com.br", "solides.jobs", "abler.com.br",
    "recrutei.com.br", "inhire.app", "inhire.com.br", "quickin.io", "pandape.com",
    "taqe.com.br", "99jobs.com", "successfactors.com", "successfactors.eu",
    "icims.com", "teamtailor-mail.com", "teamtailor.com", "workablemail.com",
    "bamboohr.com", "recruitee.com", "jobvite.com", "breezy-mail.com",
)

# Remetentes que só mandam divulgação de vagas.
REMETENTES_DE_ALERTA = (
    "jobalerts-noreply@linkedin.com", "jobs-listings@linkedin.com",
    "alert@indeed.com", "jobalert.indeed.com", "noreply@glassdoor.com",
)

ASSUNTO_DE_ALERTA = [
    r"\b(novas?|\d+) (vagas?|oportunidades)\b",
    r"\bvagas? (para voce|recomendad|que combina|em destaque|abertas|perto|parecid|semelhante)",
    r"\balertas? de (vagas?|emprego)", r"\bvagas (da semana|do dia)\b",
    r"\b(new|recommended|similar|\d+) jobs?\b", r"\bjobs? (alert|for you|you may)",
    r"\bis hiring\b", r"\besta contratando\b", r"\bcandidate-se\b", r"\bapply now\b",
]

# Só vale como retorno se o texto também falar de emprego.
CONTEXTO = re.compile(
    r"\b(candidatura|candidat[oa]s?|vagas?|processo seletivo|recrutamento|recrutador[a]?"
    r"|recruiter|recruiting|recruitment|talent|talentos|hiring|your application"
    r"|application (for|to)|applying|curriculo|job|entrevista|interview)\b"
)
# "Processo seletivo" de faculdade não é emprego.
FORA_DE_CONTEXTO = re.compile(r"\b(vestibular|enem|matricule-se|bolsas? de estudo|prouni|sisu)\b")

ENCERRADO_PADROES = [
    r"\b(seguir|prosseguir|avancar|continuar|optamos|optou|decidimos|decidiu)\b.{0,60}\boutr[oa]s? (candidat|perfi|profission|pessoa)",
    r"\bnao (iremos|vamos|poderemos|sera possivel|foi possivel|conseguiremos|daremos|seguiremos|avancaremos|prosseguiremos)\b.{0,60}\b(candidatura|processo|perfil|avancar|seguir|prosseguir|continuidade|voce)",
    r"\bnao (foi|foste|fui|esta sendo|sera) (selecionad|aprovad|escolhid|classificad)",
    r"\b(voce|candidatura|perfil)\b.{0,30}\bnao (avancou|avancara|seguira|seguiu|passou|prosseguira|continuara|atende|foi aprovad|foi selecionad)",
    r"\bnao (avancou|seguira|seguiu|prosseguira|continuara) (para|no|na|em|nesta|neste)\b.{0,40}\b(etapa|fase|processo|selecao)",
    r"\b(infelizmente|lamentamos)\b.{0,160}\b(nao|outr[oa]s? (candidat|perfi|profission)|encerr|cancelad)",
    r"\b(processo seletivo|processo|vaga|posicao|candidatura)\b.{0,50}\b(foi|esta|sera) (encerrad|cancelad|finalizad|congelad|suspens|preenchid|fechad|reprovad)",
    r"\b(vaga|posicao) (ja )?(foi )?preenchida\b",
    r"\bseu perfil nao\b", r"\bbanco de talentos\b.{0,80}\b(futuras|proximas|outras) (oportunidades|vagas)",
    r"\bfeedback negativo\b",
    r"\bnot (be )?(moving|move|proceed|proceeding|progress|progressing|going|continuing)\b.{0,20}\b(forward|with|ahead|further|to the next|your)",
    r"\b(move|moving|proceed|proceeding|going|gone) (forward |ahead )?with (other|another|different)\b",
    r"\b(pursue|selected|chosen|chose|decided on|hire) (other|another|a different)\b.{0,20}\b(candidate|applicant)",
    r"\b(unfortunately|regret to inform)\b.{0,160}\b(not|other|another|unable|closed|filled|cancel)",
    r"\b(position|role|job) (has been|was|is|has) (now )?(been )?(filled|closed|cancell?ed|put on hold)",
    r"\bnot (been )?(selected|successful|shortlisted)\b", r"\bno longer (under consideration|being considered)\b",
]

ETAPA = r"(entrevista|proxima (etapa|fase)|(segunda|terceira|nova|ultima|fase|etapa) ?(etapa|fase|final)?\b|bate[- ]papo|conversa|call|dinamica|teste|desafio|avaliacao|case)"
CONTINUA_PADROES = [
    r"\b(voce|sua candidatura|seu perfil|candidatura)\b.{0,30}\b(avancou|passou para|passou na|passou da|foi aprovad|foi selecionad|foi pre-selecionad|foi escolhid|foi classificad|segue no processo|continua no processo|esta na proxima)",
    r"\bavancou (para|de|no|na)\b.{0,40}\b(etapa|fase|processo)",
    r"\bconvid\w*\b.{0,80}\b" + ETAPA, r"\bconvite\b.{0,40}\b" + ETAPA,
    r"\b(agendar|agendarmos|marcar|marcarmos|agende|confirmar|reagendar|remarcar)\b.{0,50}\b(entrevista|bate[- ]papo|conversa|call|reuniao|horario)",
    r"\bentrevista\b.{0,40}\b(agendada|marcada|confirmada|sera realizada|reagendada|remarcada)",
    r"\b(gostariamos|gostaria|queremos|vamos|adorariamos)\b.{0,40}\b(conversar com voce|te conhecer|conhecer voce|conhecer melhor|seguir com (voce|sua|seu)|avancar com (voce|sua|seu)|prosseguir com (voce|sua|seu)|entrevist)",
    r"\b(qual|quais|tem|teria|informe|envie|me passe|compartilh\w+)\b.{0,30}\b(disponibilidade|melhor horario|melhores horarios|pretensao salarial)",
    r"\b(realize|realizar|responda|responder|complete|concluir|faca|fazer)\b.{0,40}\b(teste|desafio tecnico|avaliacao|questionario|case tecnico)",
    r"\b(teste tecnico|desafio tecnico)\b.{0,60}\b(prazo|link|ate o dia|anexo|disponivel)",
    r"\b(carta|proposta) (proposta|de trabalho|de emprego|de contratacao|salarial)\b",
    r"\bbem[- ]vind[oa] a proxima (etapa|fase)", r"\bparabens\b.{0,80}\b(aprovad|selecionad|etapa|fase|avanc|contratad)",
    r"\bdocument(os|acao)\b.{0,30}\b(admiss|contratacao)",
    r"\b(invite|inviting|invitation)\b.{0,60}\b(interview|next (step|stage|round)|chat|call|assessment|challenge|meet)",
    r"\b(schedule|book|arrange|set up)\b.{0,40}\b(interview|call|chat|time|meeting|conversation)",
    r"\b(would|we'd|i'd) (like|love) to (move|proceed|speak|talk|chat|meet|learn more|advance|interview)",
    r"\b(moving|move|moved|advance|advanced|advancing|progressed)\b.{0,30}\b(forward with you|you forward|to the next|next (step|stage|round))",
    r"\b(complete|take)\b.{0,40}\b(assessment|coding (test|challenge)|technical (test|challenge)|take-home)",
    r"\b(you have been|you've been|you were) (selected|shortlisted)", r"\b(job offer|offer letter|pleased to offer)\b",
    r"\b(what is|share|let (me|us) know)\b.{0,20}\byour availability",
]

CONFIRMACAO_PADROES = [
    r"\b(recebemos|registramos|confirmamos)\b.{0,40}\b(candidatura|curriculo|inscricao|cadastro)",
    r"\b(candidatura|inscricao|curriculo)\b.{0,40}\b(recebid|enviad|realizad|registrad|confirmad|concluid|efetuad|visualizad|vist[ao])",
    r"\bobrigad[oa] (por|pela|pelo)\b.{0,30}\b(candidat|inscri|interesse|aplica)",
    r"\b(thank you|thanks) for (applying|your (application|interest))",
    r"\bapplication (was |has been |is )?(successfully )?(sent|received|submitted|viewed)",
    r"\b(we|we've|we have) received your application",
    r"\b(codigo de verificacao|verification code|redefin\w+ (de |a |sua )?senha|reset your password|confirme seu e-?mail)",
]

# "Se o seu perfil for selecionado, vamos agendar uma entrevista" ainda não é retorno.
CONDICIONAL = re.compile(
    r"\b(caso|se|quando|if|should|once)\b[^,.;]{0,70}"
    r"\b(perfil|selecionad\w*|aprovad\w*|avanc\w*|aderente|aderencia|compativel|match\w*"
    r"|selected|shortlisted|qualif\w*|good fit|chosen|progress\w*|successful)\b"
)

_compila = lambda padroes: [re.compile(p) for p in padroes]
_ENCERRADO, _CONTINUA = _compila(ENCERRADO_PADROES), _compila(CONTINUA_PADROES)
_CONFIRMACAO, _ALERTA = _compila(CONFIRMACAO_PADROES), _compila(ASSUNTO_DE_ALERTA)


def normalizar(texto):
    texto = texto.replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-")
    texto = unicodedata.normalize("NFKD", texto.lower())
    return re.sub(r"\s+", " ", "".join(c for c in texto if not unicodedata.combining(c))).strip()


def sem_historico(corpo):
    """Remove a conversa anterior citada no fim de uma resposta."""
    corte = re.search(
        r"(?mi)^\s*(em .{5,120}escreveu:|on .{5,120}wrote:|-{3,} ?(mensagem original|original message))",
        corpo,
    )
    if corte and corpo[: corte.start()].strip():
        corpo = corpo[: corte.start()]
    return "\n".join(l for l in corpo.splitlines() if not l.lstrip().startswith(">"))


def _frases(texto):
    return [f.strip() for f in re.split(r"(?<=[.!?;])\s+|\n\s*\n", texto) if f.strip()]


def _procura(padroes, frases):
    for frase in frases:
        limpa = normalizar(frase)
        if not CONDICIONAL.search(limpa) and any(p.search(limpa) for p in padroes):
            return re.sub(r"\s+", " ", frase)
    return None


def _da_plataforma(remetente):
    dominio = remetente.lower().rpartition("@")[2]
    return any(dominio == p or dominio.endswith("." + p) for p in PLATAFORMAS)


def classificar(assunto, remetente, corpo):
    """Devolve (situação, trecho), ou None se não for retorno de candidatura."""
    remetente, assunto_n = remetente.lower(), normalizar(assunto)
    corpo = sem_historico(corpo)[:20000]
    tudo = assunto_n + " \n " + normalizar(corpo)

    if any(r in remetente for r in REMETENTES_DE_ALERTA):
        return None
    if any(p.search(assunto_n) for p in _ALERTA):
        return None
    if FORA_DE_CONTEXTO.search(tudo) or not (_da_plataforma(remetente) or CONTEXTO.search(tudo)):
        return None

    frases = [assunto] + _frases(corpo)
    trecho = _procura(_ENCERRADO, frases)
    if trecho:
        return ENCERRADO, trecho
    trecho = _procura(_CONTINUA, frases)
    if trecho:
        return CONTINUA, trecho
    if any(p.search(tudo) for p in _CONFIRMACAO):
        return None
    if _da_plataforma(remetente) or re.search(
        r"\b(candidatura|processo seletivo|your application|entrevista|interview)\b", assunto_n
    ):
        return CONFERIR, re.sub(r"\s+", " ", corpo).strip()
    return None
