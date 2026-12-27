# GENUA — Entrada Comum (Anamnese Inicial) e Unificação Local (11/12/2026)

Fechamento da etapa de entrada comum iniciada em 11/12/2026, integrada sobre o commit `5ae44a7` (impressão A4, cache granular e PDF sob demanda). Sem push ou deploy automático nesta etapa de testes locais.

## O que foi entregue e ajustado

1. **Entrada comum na seleção/cadastro de paciente (`ui_dados_paciente.py` + `services/anamnese.py`)**:
   - Novo cadastro redireciona para a anamnese inicial do paciente recém-cadastrado (em vez de abrir diretamente Joelho).
   - Para pacientes já cadastrados, a tela exibe:
     - **Continuar tratamento**: lista tratamentos em andamento de **Joelho** e episódios de **Tornozelo e pé**, com atalhos diretos para **`📝 Ir para o check-in`** e **`📊 Abrir painel`** (ou **`🔎 Completar avaliação`** quando o episódio ainda não possui avaliação elegível).
     - **📋 Anamnese inicial**: coleta Queixa Principal, História/Mecanismo, Objetivo funcional e Diagnóstico de encaminhamento; sugere a ficha (`Joelho` ou `Tornozelo e pé`) apenas quando há correspondência anatômica inequívoca, preservando a decisão final do profissional.
   - Adicionado retorno defensivo explícito no ramo de Joelho para evitar queda acidental no bloco de criação de episódio de tornozelo.

2. **Propagação completa do diagnóstico na avaliação de Joelho (`modulo_avaliacao.py`)**:
   - O campo **"Diagnóstico de encaminhamento"** pré-preenchido pela anamnese comum lê `Diagnostico` ou `Diagnostico_Clinico` (retrocompatível) e persiste ambos os campos no payload salvo, garantindo que o diagnóstico apareça automaticamente no Painel Analítico e no Laudo A4 de Joelho.

3. **Alinhamento de performance e impressão A4 no módulo de Tornozelo (`modules/tornozelo/`)**:
   - Invalidação de cache granular (`invalidar_cache(colecao, paciente)`) adotada em todas as gravações/restaurações de tornozelo e na criação de episódio pela anamnese comum.
   - Laudo HTML de tornozelo (`modules/tornozelo/report.py`) atualizado com `@page` em `A4 portrait`, margens clínicas (`12mm / 14mm`) e barra superior `no-print` com botão **Imprimir / Salvar PDF**.

## Prévia local e verificação

- Prévia isolada em SQLite (sem tocar no Firebase): `.venv/bin/streamlit run scripts/preview_tornozelo.py --server.port 8503`
- App completo no emulador local do Firestore (`127.0.0.1:8080`): `.venv/bin/streamlit run streamlit_app.py --server.port 8502`
- Suíte unificada: `MPLCONFIGDIR=/tmp/genua-matplotlib .venv/bin/python -m unittest discover -s tests`
