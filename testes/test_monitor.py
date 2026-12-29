import os
import sys
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor


def criar(assunto, corpo, de="RH <rh@empresa.com>", html=False):
    m = EmailMessage()
    m["From"], m["Subject"] = de, assunto
    m["Date"], m["Message-ID"] = "Mon, 28 Dec 2026 12:00:00 +0000", "<abc+1@empresa.com>"
    m.set_content(corpo, subtype="html" if html else "plain")
    return m.as_bytes()


class GmailFalso:
    def __init__(self, mensagens):
        self.mensagens, self.somente_leitura = mensagens, None

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\All \\HasNoChildren) "/" "[Gmail]/Todos os e-mails"']

    def select(self, pasta, readonly=False):
        assert pasta == '"[Gmail]/Todos os e-mails"'
        self.somente_leitura = readonly
        return "OK", [b"1"]

    def response(self, codigo):
        return codigo, [b"7" if codigo == "UIDVALIDITY" else b"900"]

    def uid(self, comando, *args):
        if comando == "SEARCH":
            return "OK", [b" ".join(str(u).encode() for u in self.mensagens)]
        return "OK", [(b"cabecalho", self.mensagens[int(args[0])]), b")"]

    def logout(self):
        pass


AVANCO = criar("Entrevista <Dev>", "<p>Gostaríamos de <b>agendar uma entrevista</b> para a vaga.</p>", html=True)
FATURA = criar("Fatura", "Seu boleto chegou.")
MEU = criar("Re: Entrevista", "Vamos agendar a entrevista da vaga", de="Eu <b@gmail.com>")


class TesteMonitor(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        ambiente = {
            "GMAIL_1_USER": "a@gmail.com", "GMAIL_1_APP_PASSWORD": "aaaa bbbb",
            "GMAIL_2_USER": "b@gmail.com", "GMAIL_2_APP_PASSWORD": "x",
            "TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1", "DIAS": "",
            "GITHUB_EVENT_NAME": "schedule",
        }
        for alvo in (
            mock.patch.dict(os.environ, ambiente),
            mock.patch.object(monitor, "ARQUIVO_ESTADO", os.path.join(self.pasta.name, "e", "estado.json")),
        ):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.caixas = {"a@gmail.com": GmailFalso({5: FATURA, 6: AVANCO, 7: MEU}), "b@gmail.com": GmailFalso({})}
        self.enviados = []

    def rodar(self, enviar=None):
        with mock.patch.object(monitor, "conectar", lambda u, s: self.caixas[u]), \
             mock.patch.object(monitor, "enviar_telegram", enviar or self.enviados.append):
            return monitor.main()

    def test_avisa_uma_vez_so(self):
        self.assertEqual(self.rodar(), 0)
        self.assertEqual(len(self.enviados), 2)  # um retorno e o resumo da primeira vez
        self.assertIn("Você continua no processo", self.enviados[0])
        self.assertIn("Entrevista &lt;Dev&gt;", self.enviados[0])
        self.assertIn("28/12 09:00", self.enviados[0])
        self.assertIn("rfc822msgid%3Aabc%2B1%40empresa.com", self.enviados[0])
        self.assertTrue(self.caixas["a@gmail.com"].somente_leitura)
        self.rodar()
        self.assertEqual(len(self.enviados), 2)
        self.caixas["a@gmail.com"].mensagens[8] = AVANCO
        self.rodar()
        self.assertEqual(len(self.enviados), 3)

    def test_falha_no_envio_tenta_de_novo(self):
        def falha(_):
            raise monitor.ErroDeConfiguracao("fora do ar")
        self.assertEqual(self.rodar(falha), 1)
        self.rodar()
        self.assertTrue(any("continua no processo" in t for t in self.enviados))

    def test_reler_dias_repete(self):
        self.rodar()
        os.environ["DIAS"] = "30"
        self.rodar()
        self.assertEqual(sum("continua no processo" in t for t in self.enviados), 2)

    def test_caixa_parada_nao_rele_tudo(self):
        self.rodar()
        with open(monitor.ARQUIVO_ESTADO) as arquivo:
            self.assertEqual(monitor.json.load(arquivo)["conta2"]["ultimo"], 899)

    def test_funciona_com_uma_conta_e_aceita_a_outra_depois(self):
        os.environ["GMAIL_2_APP_PASSWORD"] = ""
        self.assertEqual(self.rodar(), 0)
        self.assertIn("conta2: ainda não configurada", self.enviados[-1])
        self.rodar()
        self.assertEqual(len(self.enviados), 2)  # sem resumo repetido
        os.environ["GMAIL_2_APP_PASSWORD"] = "x"
        self.rodar()
        self.assertIn("b@gmail.com: 0 e-mails lidos", self.enviados[-1])

    def test_nenhuma_conta_configurada(self):
        os.environ["GMAIL_1_APP_PASSWORD"] = os.environ["GMAIL_2_APP_PASSWORD"] = ""
        self.assertEqual(self.rodar(), 1)
        self.assertEqual(self.enviados, [])

    def test_rodar_pelo_botao_sempre_manda_resumo(self):
        self.rodar()
        os.environ["GITHUB_EVENT_NAME"] = "workflow_dispatch"
        self.rodar()
        self.assertEqual(len(self.enviados), 3)


if __name__ == "__main__":
    unittest.main()
