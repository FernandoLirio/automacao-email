import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from classificador import CONFERIR, CONTINUA, ENCERRADO, classificar

# (esperado, assunto, remetente, corpo). Exemplos inventados.
CASOS = [
    (CONTINUA, "Você avançou no processo!", "no-reply@gupy.io", "Oi! Sua candidatura avançou para a próxima etapa da vaga Analista."),
    (CONTINUA, "Entrevista - Analista de Dados", "rh@empresa.com.br", "Olá, gostaríamos de agendar uma entrevista com você. Qual sua disponibilidade?"),
    (CONTINUA, "Próximos passos", "ana@empresa.com", "Obrigado por se candidatar. Queremos convidar você para um bate-papo sobre a vaga."),
    (CONTINUA, "Teste técnico", "rh@tech.com", "Para seguir na vaga, realize o teste até sexta-feira."),
    (CONTINUA, "Parabéns!", "rh@tech.com", "Parabéns, você foi aprovado no processo seletivo. Segue a carta proposta."),
    (CONTINUA, "Your application at Acme", "jobs@greenhouse.io", "Thanks for applying! We would like to invite you to an interview."),
    (CONTINUA, "Next steps", "talent@acme.com", "We'd love to chat about the job. Please schedule a call using the link."),
    (CONTINUA, "Vaga Dev", "rh@x.com", "Se você tiver disponibilidade amanhã, gostaria de marcar uma conversa sobre a vaga."),
    (ENCERRADO, "Retorno sobre sua candidatura", "no-reply@gupy.io", "Agradecemos o interesse. Infelizmente, desta vez não vamos seguir com a sua candidatura."),
    (ENCERRADO, "Atualização do processo seletivo", "rh@empresa.com", "Decidimos seguir com outros candidatos para a próxima etapa. Boa sorte!"),
    (ENCERRADO, "Processo seletivo", "rh@empresa.com", "Informamos que a vaga foi encerrada."),
    (ENCERRADO, "Feedback", "rh@empresa.com", "Você não foi selecionado para a vaga. Convidamos você para uma conversa futura."),
    (ENCERRADO, "Your application to Dev at Acme", "jobs-noreply@linkedin.com", "Unfortunately, we will not be moving forward with your application."),
    (ENCERRADO, "Update", "no-reply@ashbyhq.com", "Thank you for applying. We have decided to move forward with other candidates."),
    (ENCERRADO, "Sua candidatura", "rh@x.com", "Seu perfil não avançou, mas ficará em nosso banco de talentos para futuras oportunidades."),
    (CONFERIR, "Mensagem sobre a sua inscrição", "no-reply@gupy.io", "A empresa deixou uma mensagem. Acesse a plataforma para ler."),
    (CONFERIR, "Re: Candidatura Dev Python", "joao@empresa.com", "Oi Fernando, me liga quando puder?\n\nEm seg., 1 de dez. de 2026, F escreveu:\n> gostaria de agendar uma entrevista"),
    (None, "Recebemos sua candidatura", "no-reply@gupy.io", "Se o seu perfil for selecionado, vamos agendar uma entrevista. Boa sorte!"),
    (None, "Candidatura enviada", "rh@x.com", "Caso você seja aprovado, entraremos em contato para a próxima etapa."),
    (None, "Your application was sent to Acme", "jobs-noreply@linkedin.com", "Your application was sent to Acme."),
    (None, "Thank you for applying", "no-reply@greenhouse.io", "We received your application. If you are selected for an interview, we will schedule a call."),
    (None, "12 novas vagas para você", "no-reply@gupy.io", "Analista, Dev. Candidate-se já."),
    (None, "Analista: Acme está contratando", "jobalerts-noreply@linkedin.com", "Veja a vaga."),
    (None, "Seu cartão", "banco@banco.com", "Infelizmente você não foi aprovado para o cartão."),
    (None, "Vestibular 2027", "contato@faculdade.br", "Você foi aprovado no processo seletivo! Matricule-se."),
    (None, "Consulta marcada", "clinica@saude.com", "Vamos confirmar seu horário de amanhã."),
    (None, "Fatura disponível", "nao-responda@loja.com", "Seu pedido foi enviado."),
    (None, "Dicas de carreira", "news@blog.com", "Como se preparar para uma entrevista de emprego em 5 passos."),
    (None, "Código de verificação", "no-reply@gupy.io", "Seu código de verificação é 123456."),
]


class TesteClassificador(unittest.TestCase):
    def test_casos(self):
        for esperado, assunto, remetente, corpo in CASOS:
            with self.subTest(assunto=assunto, corpo=corpo[:50]):
                resultado = classificar(assunto, remetente, corpo)
                self.assertEqual(resultado[0] if resultado else None, esperado)


if __name__ == "__main__":
    unittest.main()
