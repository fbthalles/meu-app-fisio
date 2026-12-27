# 🦵 GENUA | Inteligência Clínica

> Plataforma de gestão fisioterapêutica com foco em joelho, baseada em ciência real, para uso da equipe clínica da **Genua Instituto de Fisioterapia Esportiva** (São Paulo).

[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io)
[![Firebase](https://img.shields.io/badge/Firebase-FFA000?style=for-the-badge&logo=firebase&logoColor=white)](https://firebase.google.com)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)

---

## 📋 O que o app faz

O GENUA é um sistema completo de acompanhamento fisioterapêutico com **3 módulos clínicos integrados**, alimentando um cérebro clínico baseado em evidência científica:

- **🔎 Avaliação Inicial** — anamnese, bandeiras, exame físico, dinamometria, controle motor e PROMs (LEFS, VISA-P, Lysholm, WOMAC, KOOS, IKDC)
- **📝 Check-in Diário** — EVA, inchaço, ADM, sono e testes funcionais dinâmicos
- **📊 Painel Analítico** — dashboard, árvore de decisão por fenótipo, gráficos e laudo PDF

---

## 🏗️ Arquitetura

O app está organizado por responsabilidade, separando interface, regras clínicas, geração de laudo, acesso ao Firestore e testes automatizados:

```
meu-app-fisio/
├── streamlit_app.py          ← Entrypoint — orquestra roteamento e navegação superior
├── config.py                 ← Paleta GENUA, logo, CSS responsivo, helpers (cabecalho/titulo/toast/secao)
├── firebase_client.py        ← Conexão Firestore + emulador local + cache granular (TTL 60s)
├── routing.py                ← Roteamento, persistência de sessão mobile e link do cirurgião
├── ui_login.py               ← Tela de acesso profissional
├── ui_dados_paciente.py      ← Cadastro, anamnese inicial unificada e retomada de tratamentos
├── modulo_avaliacao.py       ← 🔎 Avaliação Inicial de Joelho (anamnese, exame físico, dinamometria, PROMs, PDF)
├── modulo_checkin.py         ← 📝 Check-in Diário de Joelho (EVA, derrame, ADM, gestos funcionais, SANE/GROC/PASS)
├── modulo_painel.py          ← 📊 Painel Analítico longitudinal de Joelho + exportação de laudos
├── ia_clinica.py             ← Regras clínicas explícitas e auditáveis (LSI, estagnação, bandeiras)
├── pdf_laudo.py              ← Laudo executivo Clean Light de Joelho editável e pronto para impressão A4/PDF
├── modules/
│   └── tornozelo/            ← Módulo completo de Tornozelo e Pé (`clinical.py`, `repository.py`, `ui.py`, `report.py`)
├── services/
│   ├── anamnese.py           ← Sugestão local da ficha por termos anatômicos na anamnese inicial
│   ├── medidas.py            ← Parsers e cálculos clínicos compartilhados (LSI, derrame, PASS, metas)
│   ├── patient_context.py    ← Isolamento de sessão entre pacientes/fichas e gravação segura
│   ├── regions.py            ← Registro multi-articulação (`Joelho` e `Tornozelo e pé`)
│   └── session_resilience.py ← Helpers de resiliência de rascunhos
├── fixtures/                 ← Casos fictícios para revisão local (ex.: Lucas Andrade — 12 sessões)
├── scripts/                  ← Prévia local SQLite sem conexão ao Firebase (`preview_tornozelo.py`)
├── tests/                    ← Suíte de testes unitários e regressões clínicas/técnicas
├── docs/                     ← Relatórios de auditoria (P1/P2), tornozelo, anamnese e validações do MVP
├── requirements.txt          ← Dependências Python
├── logo_genua_novo_v2.png    ← Logo institucional
└── mapa_joelho.png           ← Mapa anatômico interativo
```

### Onde editar o quê

| Quero mexer em… | Vou em… |
|---|---|
| Cores, fontes, CSS, logo | `config.py` |
| Coleções Firebase, emulador ou cache | `firebase_client.py` |
| Roteamento e link do cirurgião | `routing.py` |
| Tela de login | `ui_login.py` |
| Cadastro, anamnese inicial e seleção de tratamento | `ui_dados_paciente.py` e `services/anamnese.py` |
| Registro de articulações | `services/regions.py` |
| Joelho — anamnese, exame físico, PROMs | `modulo_avaliacao.py` |
| Joelho — check-in diário | `modulo_checkin.py` |
| Joelho — dashboard longitudinal | `modulo_painel.py` |
| Joelho — motor de regras e laudo A4 | `ia_clinica.py`, `services/medidas.py` e `pdf_laudo.py` |
| Tornozelo e pé — regras, persistência, UI e laudo A4 | `modules/tornozelo/` |
| Isolamento de sessão e gravação | `services/patient_context.py` |

---

## 🧠 Coleções Firestore

| Coleção | Conteúdo | Quando é escrita |
|---|---|---|
| `Cadastro` | Dados pessoais do paciente | Ao cadastrar/editar paciente |
| `Avaliacao_Inicial` | Avaliação inicial de Joelho (anamnese, exame físico, PROMs) | Ao salvar avaliação de joelho |
| `Evolucao` | Check-ins diários de Joelho (EVA, ADM, sono, gestos) | Ao salvar check-in de joelho |
| `Tornozelo_Episodios` | Tratamentos de Tornozelo e Pé (`Schema_Version=1`) | Ao iniciar tratamento de tornozelo/pé |
| `Tornozelo_Avaliacoes` | Avaliações e reavaliações de Tornozelo e Pé | Ao salvar avaliação de tornozelo/pé |
| `Tornozelo_Sessoes` | Check-ins diários de Tornozelo e Pé vinculados à avaliação de referência | Ao salvar sessão de tornozelo/pé |

⚠️ **Não alterar os nomes das coleções** — quebra a leitura dos históricos existentes.

---

## 🚀 Como rodar localmente

```bash
# 1. Clone o repo
git clone https://github.com/fbthalles/meu-app-fisio.git
cd meu-app-fisio

# 2. Instale dependências
pip install -r requirements.txt

# 3. Configure secrets (credenciais Firebase ou emulador local de testes)
mkdir -p .streamlit
# Para ambiente local de testes (dados fictícios + Firestore Emulator na porta 8080):
echo 'GENUA_EMULADOR = true' > .streamlit/secrets.toml
# Ou para conectar ao Firestore real:
# echo 'FIREBASE_JSON = """<seu-json-aqui>"""' > .streamlit/secrets.toml

# 4. Rode a suíte de testes
python -m unittest discover -s tests

# 5. Rode o app
streamlit run streamlit_app.py
```

---

## ☁️ Deploy

O app é hospedado no **Streamlit Cloud** com auto-deploy:

1. Push no branch `main` do GitHub
2. Streamlit Cloud detecta e faz redeploy em ~30s
3. Ambiente sem Docker, sem containerização — Streamlit gerencia tudo

**Secrets do Firebase** são configurados no painel web do Streamlit Cloud (Settings → Secrets), não no repo.

---

## 🎯 Roadmap

### ✅ Fase 1 — Fundação UX/UI e Integridade Clínica (concluída)
- Modularização da aplicação e serviços compartilhados (`services/medidas.py`, `services/patient_context.py`)
- Isolamento de sessão entre pacientes e entre fichas (anti-state bleed) e controle de concorrência/idempotência
- Cache Firestore granular por coleção e paciente (TTL 60s) + lazy load e geração sob demanda de PDFs
- Rigor clínico auditado: ausência de dado ≠ zero/normal, identificação explícita das versões adaptadas dos PROMs e suíte automatizada de testes

### ✅ Fase 2 — Painel Longitudinal e Laudo Pronto para Impressão A4/PDF (concluída)
- Painel analítico responsivo com evolução da dor, ADM, dinamometria (LSI e razão I:Q isométrica) e 6 metas de acompanhamento
- Laudo executivo Clean Light editável ao clique (`contenteditable`) com paginação A4 (`@page` e `@media print`), controle de quebras, restauração de textos e bloco de assinatura

### ⏳ Fase 3 — Preparação para Uso Real com Pacientes (próxima etapa)
- Autenticação real de profissionais e assinatura criptográfica (HMAC + expiração) para sessão e link do cirurgião
- Identificador único estável por paciente (`paciente_id`) com retrocompatibilidade
- Revisão de regras de segurança do Firestore, LGPD e testes em dispositivos móveis/impressão física

---

## 📚 Referências Científicas

### Referência-base de cinesiologia e biomecânica

Por definição do responsável pelo GENUA em 09/12/2026, o livro de **Donald A. Neumann, Cinesiologia do Aparelho Musculoesquelético — Fundamentos para a Reabilitação**, passa a ser referência-base para as próximas revisões de cinesiologia e biomecânica do aplicativo.

- [PDF na pasta Genua do Google Drive](https://drive.google.com/file/d/1tCYo0PjZ8mAmTNbwqHjCk1vwU62JX8mH/view?usp=drivesdk)
- [Registro da fonte e critérios de aplicação](docs/auditoria_p1_p2/referencias.md#referência-base-adicionada-em-09122026)

Ao revisar ADM, ação muscular ou interpretação biomecânica, consultar o trecho pertinente e registrar capítulo e página antes de mudar uma regra. O cadastro desta referência não significa integração automática do PDF ao motor clínico nem validação dos cálculos existentes.

Toda regra clínica do app é baseada em regras explícitas e auditáveis (nunca LLM gerando parecer). Versões clínicas adaptadas pela GENUA (`KOOS-12`, `IKDC-5`, `LEFS-10`, `WOMAC-15`) são identificadas explicitamente na interface e nos laudos; metas locais de acompanhamento não substituem critérios multifatoriais de alta clínica.

## 🦶 Tornozelo e pé & Entrada comum

O prontuário permite iniciar pela **Anamnese inicial unificada** (com sugestão local de **Joelho** ou **Tornozelo e pé** e confirmação manual do profissional) ou retomar tratamentos em andamento diretamente no check-in ou no painel.

- Escopo, cálculos, referências e verificações de tornozelo: [módulo de tornozelo — 10/12/2026](docs/tornozelo_2026-12-10.md)
- Fluxo de entrada comum e integração local: [anamnese unificada — 11/12/2026](docs/anamnese_entrada_2026-12-11.md)

---

## 🔒 Privacidade, Segurança & LGPD

- ⚠️ **Status atual (MVP / homologação com dados fictícios):** o acesso em `ui_login.py` e os parâmetros Base64 de URL em `routing.py` (`auth` e `token` do portal do cirurgião) são apenas codificação reversível, **não criptografia nem autenticação segura**.
- Antes de operar com prontuários de pacientes reais, a etapa de autenticação real, assinatura/expiração de tokens e endurecimento das regras do Firestore deve ser concluída.

---

## 🩺 Sobre a Genua

**Genua Instituto de Fisioterapia Esportiva** — Perdizes, São Paulo
Fisioterapia esportiva e ortopédica particular, 11 anos de operação, foco em joelho.

---

**Desenvolvido por Thalles Biondi** — Fisioterapeuta, empresário e diretor clínico
