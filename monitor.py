"""Lê as contas Gmail, seleciona retornos de vagas e avisa pelo Telegram.

Só usa a biblioteca padrão do Python. A caixa é aberta em modo somente leitura:
nada é apagado, movido ou marcado como lido. Os registros (logs) não mostram
endereços, assuntos nem conteúdo.
"""

import email
import email.policy
import html
import imaplib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

from classificador import CONFERIR, CONTINUA, ENCERRADO, classificar

ARQUIVO_ESTADO = os.environ.get("ARQUIVO_ESTADO", "estado/estado.json")
DIAS_PRIMEIRA_VEZ = 7
MAX_DIAS = 60
MAX_BYTES = 300_000
MESES = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
TITULOS = {
    CONTINUA: "✅ Você continua no processo",
    ENCERRADO: "❌ Fora do processo",
    CONFERIR: "❔ Retorno de vaga: confira",
}


class ErroDeConfiguracao(Exception):
    """Erro cuja mensagem pode aparecer no log."""


class _Texto(HTMLParser):
    BLOCOS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes, self.oculto = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "title"):
            self.oculto += 1
        elif tag in self.BLOCOS:
            self.partes.append("\n\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "title"):
            self.oculto = max(0, self.oculto - 1)
        elif tag in self.BLOCOS:
            self.partes.append("\n\n")

    def handle_data(self, dados):
        if not self.oculto:
            self.partes.append(re.sub(r"\s+", " ", dados))


def html_para_texto(conteudo):
    leitor = _Texto()
    leitor.feed(conteudo)
    leitor.close()
    return "".join(leitor.partes)


def extrair_corpo(msg):
    parte = msg.get_body(preferencelist=("plain", "html"))
    if parte is None:
        return ""
    texto = ler_parte(parte)
    if parte.get_content_type() == "text/html":
        return html_para_texto(texto)
    if len(texto.strip()) < 40:  # versão em texto vazia: usa a versão HTML
        alternativa = msg.get_body(preferencelist=("html",))
        if alternativa is not None:
            return html_para_texto(ler_parte(alternativa))
    return texto


def ler_parte(parte):
    try:
        return parte.get_content()
    except (LookupError, ValueError):  # codificação desconhecida ou inválida
        return (parte.get_payload(decode=True) or b"").decode("utf-8", "replace")


# ---------------------------------------------------------------- Telegram

def enviar_telegram(texto):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage"
    dados = urllib.parse.urlencode({
        "chat_id": os.environ["TELEGRAM_CHAT_ID"],
        "text": texto,
        "parse_mode": "HTML",
        "link_preview_options": json.dumps({"is_disabled": True}),
    }).encode()
    for tentativa in range(4):
        try:
            with urllib.request.urlopen(url, dados, timeout=30) as resposta:
                resposta.read()
            time.sleep(1.1)  # limite de cerca de 1 mensagem por segundo
            return
        except urllib.error.HTTPError as erro:
            if erro.code == 429:
                try:
                    espera = json.load(erro)["parameters"]["retry_after"]
                except (ValueError, KeyError):
                    espera = 5
                time.sleep(min(espera, 60) + 1)
            elif erro.code >= 500:
                time.sleep(3 * (tentativa + 1))
            else:
                raise ErroDeConfiguracao(
                    f"o Telegram recusou o aviso (código {erro.code}). Confira TELEGRAM_BOT_TOKEN "
                    "e TELEGRAM_CHAT_ID, e se você já mandou uma mensagem ao bot."
                ) from None
        except (urllib.error.URLError, TimeoutError):
            time.sleep(3 * (tentativa + 1))
    raise ErroDeConfiguracao("não consegui falar com o Telegram depois de 4 tentativas")


def cortar(texto, limite):
    texto = texto.strip()
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


def montar_aviso(situacao, trecho, msg, conta):
    nome, endereco = parseaddr(str(msg.get("From", "")))
    try:
        quando = msg["Date"].datetime.astimezone(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m %H:%M")
    except (AttributeError, TypeError, ValueError, OverflowError):
        quando = "sem data"
    e = html.escape
    linhas = [
        f"<b>{TITULOS[situacao]}</b>", "",
        f"<b>{e(cortar(str(msg.get('Subject', '')) or '(sem assunto)', 200))}</b>",
        f"De: {e(cortar(f'{nome} <{endereco}>' if nome else endereco, 200))}",
        f"Conta: {e(conta)}", f"Recebido: {quando}",
    ]
    if trecho:
        linhas += ["", f"<i>{e(cortar(trecho, 350))}</i>"]
    id_msg = str(msg.get("Message-ID", "")).strip().strip("<>")
    if id_msg:
        link = (
            "https://mail.google.com/mail/?authuser=" + urllib.parse.quote(conta)
            + "#search/" + urllib.parse.quote("rfc822msgid:" + id_msg, safe="")
        )
        linhas += ["", f'<a href="{e(link)}">Abrir no Gmail</a>']
    return "\n".join(linhas)


# ------------------------------------------------------------------- Gmail

def pasta_todos(imap):
    """Acha 'Todos os e-mails', cujo nome muda conforme o idioma da conta."""
    _, pastas = imap.list()
    for linha in pastas or []:
        if isinstance(linha, bytes) and b"\\All" in linha:
            achado = re.search(rb'"((?:[^"\\]|\\.)*)"\s*$', linha)
            if achado:
                return '"' + achado.group(1).decode("ascii") + '"'
    return "INBOX"


def conectar(usuario, senha):
    imap = imaplib.IMAP4_SSL("imap.gmail.com", timeout=60)
    try:
        imap.login(usuario, senha)
    except imaplib.IMAP4.error:
        raise ErroDeConfiguracao(
            "o Gmail recusou o login. Confira o endereço e a senha de app "
            "(ela deixa de valer se você trocar a senha da conta)."
        ) from None
    return imap


def verificar_conta(imap, usuario, meus_enderecos, estado, dias, salvar):
    """Processa os e-mails novos. Devolve (lidos, avisos)."""
    pasta = pasta_todos(imap)
    ok, _ = imap.select(pasta, readonly=True)
    if ok != "OK":
        raise ErroDeConfiguracao("não consegui abrir a caixa de e-mails")
    validade = (imap.response("UIDVALIDITY")[1] or [b""])[0]
    validade = (validade or b"").decode()
    proximo = int((imap.response("UIDNEXT")[1] or [b"1"])[0] or 1)

    conhecido = estado.get("validade") == validade and "ultimo" in estado
    ultimo = estado["ultimo"] if conhecido else 0
    if dias or not conhecido:
        desde = datetime.now(timezone.utc) - timedelta(days=dias or DIAS_PRIMEIRA_VEZ)
        criterio = f"SINCE {desde.day:02d}-{MESES[desde.month - 1]}-{desde.year}"
    else:
        criterio = f"UID {ultimo + 1}:*"
    ok, dados = imap.uid("SEARCH", criterio)
    if ok != "OK":
        raise ErroDeConfiguracao("a busca no Gmail falhou")
    uids = sorted(int(u) for u in (dados[0] or b"").split())
    if not dias:
        uids = [u for u in uids if u > ultimo]  # "N:*" sempre devolve ao menos o último

    lidos = avisos = 0
    for uid in uids:
        ok, dados = imap.uid("FETCH", str(uid), f"(BODY.PEEK[]<0.{MAX_BYTES}>)")
        if ok != "OK":
            raise ErroDeConfiguracao("a leitura de um e-mail falhou")
        bruto = next((d[1] for d in dados or [] if isinstance(d, tuple)), None)
        if bruto:
            lidos += 1
            avisos += processar(bruto, usuario, meus_enderecos)
        # Só avança depois do aviso entregue: se o envio falhar, tenta de novo.
        ultimo = max(ultimo, uid)
        estado.update(validade=validade, ultimo=ultimo)
        salvar()
    if not conhecido and not uids:
        # Caixa parada: começa do próximo e-mail, em vez de reler tudo desde o início.
        estado.update(validade=validade, ultimo=proximo - 1)
        salvar()
    return lidos, avisos


def processar(bruto, usuario, meus_enderecos):
    try:
        msg = email.message_from_bytes(bruto, policy=email.policy.default)
        remetente = parseaddr(str(msg.get("From", "")))[1].lower()
        if remetente in meus_enderecos:
            return 0
        resultado = classificar(str(msg.get("Subject", "")), remetente, extrair_corpo(msg))
        aviso = montar_aviso(*resultado, msg, usuario) if resultado else None
    except Exception as erro:  # um e-mail malformado não pode travar os seguintes
        print(f"  um e-mail não pôde ser interpretado ({type(erro).__name__})")
        return 0
    if not aviso:
        return 0
    enviar_telegram(aviso)
    return 1


# --------------------------------------------------------------- Principal

def ler_contas():
    contas = []
    for n in (1, 2):
        usuario = os.environ.get(f"GMAIL_{n}_USER", "").strip().lower()
        senha = re.sub(r"\s", "", os.environ.get(f"GMAIL_{n}_APP_PASSWORD", ""))
        contas.append((f"conta{n}", usuario, senha))
    return contas


def ler_estado():
    try:
        with open(ARQUIVO_ESTADO, encoding="utf-8") as arquivo:
            estado = json.load(arquivo)
        return estado if isinstance(estado, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def main():
    contas = ler_contas()
    # Uma conta sem endereço ou sem senha é pulada; as outras continuam.
    completas = [c for c in contas if c[1] and c[2]]
    faltando = ([] if completas else ["GMAIL_1_USER e GMAIL_1_APP_PASSWORD"]) + [v for v in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID") if not os.environ.get(v, "").strip()]
    if faltando:
        print("ERRO: faltam estes segredos: " + ", ".join(faltando))
        return 1
    for v in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        os.environ[v] = os.environ[v].strip()

    texto_dias = os.environ.get("DIAS", "").strip()
    if texto_dias and not texto_dias.isdigit():
        print("ERRO: o campo de dias precisa ser um número")
        return 1
    dias = min(int(texto_dias or 0), MAX_DIAS)

    estado = ler_estado()
    conta_nova = False
    meus_enderecos = {usuario for _, usuario, _ in contas if usuario}

    def salvar():
        os.makedirs(os.path.dirname(ARQUIVO_ESTADO) or ".", exist_ok=True)
        with open(ARQUIVO_ESTADO, "w", encoding="utf-8") as arquivo:
            json.dump(estado, arquivo)

    falhas, resumo = 0, []
    for chave, usuario, senha in contas:
        if not (usuario and senha):
            print(f"{chave}: sem endereço ou senha de app cadastrados, não verificada")
            resumo.append(f"{chave}: ainda não configurada, não verificada.")
            continue
        imap = None
        try:
            imap = conectar(usuario, senha)
            nova = chave not in estado
            lidos, avisos = verificar_conta(
                imap, usuario, meus_enderecos, estado.setdefault(chave, {}), dias, salvar
            )
            conta_nova = conta_nova or nova
            print(f"{chave}: {lidos} e-mails lidos, {avisos} avisos enviados")
            resumo.append(f"{usuario}: {lidos} e-mails lidos, {avisos} retornos")
        except ErroDeConfiguracao as erro:
            falhas += 1
            print(f"ERRO na {chave}: {erro}")
            resumo.append(f"{usuario}: falhou. Veja o registro no GitHub.")
        except (OSError, imaplib.IMAP4.error) as erro:
            falhas += 1
            print(f"ERRO na {chave}: falha de conexão com o Gmail ({type(erro).__name__})")
            resumo.append(f"{usuario}: falha de conexão com o Gmail.")
        finally:
            if imap is not None:
                try:
                    imap.logout()
                except (OSError, imaplib.IMAP4.error):
                    pass

    # Resumo só ao ligar uma conta ou ao rodar pelo botão, não a cada 30 minutos.
    if conta_nova or dias or os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        try:
            enviar_telegram(html.escape("🤖 Verificação concluída.\n" + "\n".join(resumo)))
        except ErroDeConfiguracao as erro:
            falhas += 1
            print(f"ERRO: {erro}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
