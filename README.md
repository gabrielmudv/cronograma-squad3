# Cronograma da Squad 3 · Super Hackathon PoD 2026

App Streamlit com Gantt ao vivo, SPI por tarefa, entregável e fase CRISP-DM, e bot de avanço.
Os dados ficam na planilha Google **Cronograma Squad 3 · dados do app**; o app lê e grava nela por uma conta de serviço.

## Como funciona
- O app é um **painel somente leitura**: Gantt, SPI por tarefa, entregável e fase CRISP-DM, painel de cards, tabela filtrável, critérios de aceite e histórico.
- O avanço é registrado pela gestão do projeto na planilha, sempre com evidência.
- **% físico preciso:** cada tarefa tem critérios de aceite com peso na aba `criterios`. % físico = Σ pesos cumpridos ÷ Σ pesos da tarefa. Sem critérios, vale a coluna `fisico` da aba `tarefas`.
- SPI = Σ(peso × % físico) ÷ Σ(peso × % planejado); % planejado = dias decorridos ÷ duração.
- Farol do SPI: 🟢 ≥ 0,95 · 🟡 0,90–0,94 · 🔴 < 0,90. Status: 🟢 concluída · 🟡 em andamento · 🔴 atrasada · ⚪ a iniciar.

### Aba `criterios`
| tarefa | criterio | peso | feito | evidencia | data |
|---|---|---|---|---|---|
| 7.2 | Silver da carteira | 2 | 1 | https://github.com/... | 2026-12-05 |

## Segurança
- Acesso só com senha da squad (comparação em tempo constante; 5 tentativas erradas bloqueiam por 5 min).
- Senhas e credenciais só nos Secrets do Streamlit; nada disso fica no repositório (`.gitignore`).
- A conta de serviço do Google só enxerga a planilha que foi compartilhada com ela.
- O app só lê a planilha; a conta de serviço pode ficar como Leitor.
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
