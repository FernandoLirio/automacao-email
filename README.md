# Avisos de retorno de vagas

Lê duas contas Gmail a cada 30 minutos, seleciona só os retornos de candidaturas e avisa pelo Telegram:

- ✅ **Você continua no processo**: entrevista, teste, próxima etapa, proposta.
- ❌ **Fora do processo**: recusa, vaga encerrada ou cancelada.
- ❔ **Confira**: parece um retorno, mas o texto não deixa claro qual.

Divulgação de vagas e confirmações do tipo "recebemos sua candidatura" são ignoradas.

Roda no GitHub Actions, com o computador desligado. A caixa de e-mail é aberta em modo somente leitura.

## Configuração

**Não escreva senhas em nenhum arquivo desta pasta.** Elas ficam só nos segredos do GitHub.

### 1. Repositório público ou privado

Funciona dos dois jeitos. Em um repositório público, qualquer pessoa vê o código e os registros de execução, que mostram só quantos e-mails foram lidos e quantos avisos foram enviados. Os segredos, os endereços e o conteúdo dos e-mails não aparecem.

### 2. Senha de app do Gmail (repita nas duas contas)

1. Ative a [verificação em duas etapas](https://myaccount.google.com/signinoptions/twosv).
2. Abra [Senhas de app](https://myaccount.google.com/apppasswords), crie uma chamada `avisos-vagas` e copie as 16 letras. O Google só mostra uma vez.

A senha de app dá acesso à conta de e-mail. Para cancelar, remova-a nessa mesma página.

### 3. Bot do Telegram

1. No Telegram, abra [@BotFather](https://t.me/BotFather), mande `/newbot` e siga as perguntas. Ele devolve o **token**.
2. Abra a conversa com o seu bot novo e mande um `oi`. Sem isso, o bot não consegue escrever para você.
3. No navegador, abra `https://api.telegram.org/bot<TOKEN>/getUpdates`, trocando `<TOKEN>` pelo seu.
4. Procure `"chat":{"id":123456789`. Esse número é o **chat ID**.

### 4. Segredos no GitHub

Em **Settings > Secrets and variables > Actions > New repository secret**, crie os seis. Se só uma conta estiver pronta, crie os dois dela e os dois do Telegram: a outra é pulada até você cadastrar.

| Nome | Valor |
| --- | --- |
| `GMAIL_1_USER` | endereço da primeira conta |
| `GMAIL_1_APP_PASSWORD` | senha de app da primeira conta |
| `GMAIL_2_USER` | endereço da segunda conta |
| `GMAIL_2_APP_PASSWORD` | senha de app da segunda conta |
| `TELEGRAM_BOT_TOKEN` | token do BotFather |
| `TELEGRAM_CHAT_ID` | número do chat |

### 5. Primeira execução

Em **Actions > Monitorar retornos de vagas > Run workflow**, clique em **Run workflow**. A primeira execução lê os últimos 7 dias e manda um resumo no Telegram. Depois disso, roda sozinho.

Para testar com e-mails mais antigos, preencha o campo de dias (até 60). Os avisos desse período são enviados de novo.

## Custo

O bot do Telegram é gratuito. No GitHub Actions:

- **Repositório público:** uso gratuito nas máquinas padrão, que são as usadas aqui.
- **Repositório privado:** o plano gratuito inclui US$ 12 por mês. Rodando a cada 30 minutos são cerca de 1.490 execuções por mês, ou US$ 9 se cada uma durar menos de 1 minuto. Sem forma de pagamento cadastrada, o GitHub bloqueia o uso ao atingir o limite, em vez de cobrar.

## Ajustes

- **Filtro:** listas no começo de `classificador.py`.
- **Frequência:** linha `cron` em `.github/workflows/monitor.yml`. Em repositório privado, mais que a cada 30 minutos pode passar do limite gratuito.
- **Testes:** `python -m unittest discover testes`

## Limites

- O GitHub pode atrasar execuções agendadas em horários de pico.
- Em repositório público, o GitHub desativa o agendamento após 60 dias sem atividade no repositório. Para religar, abra a página do fluxo em **Actions** e clique em **Enable workflow**.
- A pasta Spam não é lida.
- O filtro usa palavras-chave em português e inglês, então pode errar.
- Se uma execução falhar, o GitHub avisa por e-mail, e a próxima retoma de onde parou.
