# Cronograma da Squad 3 · Super Hackathon PoD 2026

App Streamlit com Gantt ao vivo, SPI por tarefa, entregável e fase CRISP-DM, e bot de avanço.
Os dados ficam na planilha Google **Cronograma Squad 3 · dados do app**; o app lê e grava nela por uma conta de serviço.

## Como a squad usa
1. Abre o link do app e digita a senha da squad.
2. Escolhe o próprio nome em **Quem é você?**.
3. Conta o avanço ao bot, por exemplo `2.2 75% https://github.com/...` ou `2.2 em revisão https://...`.
4. O bot valida a regra, grava na planilha e devolve o SPI da tarefa, do entregável, da fase e do projeto.

Atalhos: `meu SPI`, `status 02`, `status Luiza`, `o que está atrasado?`, `7.2 50% https://... por Lucas` (registrar por outra pessoa).

## Anexos no bot
O bot aceita até 5 anexos por mensagem (15 MB cada) e usa o anexo como evidência no lugar do link.
- Lê o conteúdo de PDF, Word, PowerPoint, notebooks (.ipynb, sem as saídas), código e texto, e a lista de arquivos de um ZIP.
- Imagens são analisadas quando o bot com IA está ligado.
- De planilhas e bases (CSV, Excel, Parquet etc.) lê **só a estrutura** (colunas e nº de linhas), nunca os valores.
- CPF, CNPJ, e-mail, telefone, chaves e senhas encontrados no texto são removidos antes de qualquer análise.
- Nada é guardado: na planilha ficam o nome do arquivo, a impressão digital (8 primeiros caracteres do SHA-256) e o resumo.
- Com `ANTHROPIC_API_KEY` o bot entende o conteúdo e sugere o nível; sem ela, ele registra o anexo como evidência e usa o número da tarefa e o estágio que você escrever (ou o número da tarefa no nome do arquivo).

## Regra de avanço (% físico)
| % | Estágio | Evidência |
|---|---|---|
| 0 | Não iniciada | nenhuma |
| 25 | Iniciada | branch, issue ou rascunho aberto |
| 50 | 1ª versão | roda ponta a ponta |
| 75 | Em revisão | PR aberto ao head |
| 100 | Concluída | merge na main + decisão registrada |

O % só sobe com evidência: link https ou anexo. SPI = Σ(peso × % físico) ÷ Σ(peso × % planejado); % planejado = dias decorridos ÷ duração.
Farol do SPI: 🟢 ≥ 0,95 (1,00 ou mais = adiantado) · 🟡 0,90–0,94 atenção · 🔴 < 0,90 atrasado.
Status da tarefa: 🟢 concluída (100%) · 🟡 em andamento · 🔴 atrasada (passou do fim sem 100% ou SPI < 0,90) · ⚪ a iniciar.
O responsável de cada tarefa pode ser trocado direto na aba **Tarefas** (fica registrado no histórico).

## Segurança
- Acesso só com senha da squad (comparação em tempo constante; 5 tentativas erradas bloqueiam por 5 min).
- Senha da gestão separada para remarcar datas da baseline.
- Senhas e credenciais só nos Secrets do Streamlit; nada disso fica no repositório (`.gitignore`).
- A conta de serviço do Google só enxerga a planilha que foi compartilhada com ela.
- Textos gravados na planilha são limpos contra injeção de fórmula e têm tamanho limitado; limite de 12 mensagens por minuto por sessão.
- Todo avanço fica no histórico com quem, quando, de/para e evidência.
- O app guarda só o cronograma da squad: nenhum dado da 4C Digital passa por aqui.

## Mudar o cronograma
Edite direto a planilha (abas `tarefas`, `entregaveis`, `marcos`, `config`, `membros`). O app relê os dados a cada 30 s.

## Rodar localmente (opcional)
Sem `GCP_SERVICE_ACCOUNT` o app abre em **modo demonstração** com os CSVs de `dados_iniciais/` (nada é salvo).
```
pip install -r requirements.txt
streamlit run app.py
```
