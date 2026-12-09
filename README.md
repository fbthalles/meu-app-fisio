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
├── ui_dados_paciente.py      ← Cadastro, edição e seleção de pacientes
├── modulo_avaliacao.py       ← 🔎 Avaliação Inicial (anamnese, exame físico, dinamometria, PROMs, PDF)
├── modulo_checkin.py         ← 📝 Check-in Diário (EVA, derrame, ADM, gestos funcionais, SANE/GROC/PASS)
├── modulo_painel.py          ← 📊 Painel Analítico longitudinal + exportação de laudos
├── ia_clinica.py             ← Regras clínicas explícitas e auditáveis (LSI, estagnação, bandeiras)
├── pdf_laudo.py              ← Laudo executivo Clean Light editável e pronto para impressão A4/PDF
├── services/
│   ├── medidas.py            ← Parsers e cálculos clínicos compartilhados (LSI, derrame, PASS, metas)
│   ├── patient_context.py    ← Isolamento de sessão entre pacientes/fichas e gravação segura
│   └── session_resilience.py ← Helpers de resiliência de rascunhos
├── tests/                    ← Suíte de testes unitários e regressões clínicas/técnicas
├── docs/                     ← Relatórios de auditoria (P1/P2) e validações do MVP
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
| Cadastro de paciente | `ui_dados_paciente.py` |
| Anamnese, exame físico, PROMs | `modulo_avaliacao.py` |
| Check-in diário (EVA, ADM, sono, gestos) | `modulo_checkin.py` |
| Dashboard longitudinal | `modulo_painel.py` |
| Motor de regras clínicas | `ia_clinica.py` e `services/medidas.py` |
| Laudo HTML/PDF pronto para impressão | `pdf_laudo.py` |
| Isolamento de sessão e gravação | `services/patient_context.py` |

---

## 🧠 Coleções Firestore

| Coleção | Conteúdo | Quando é escrita |
|---|---|---|
| `Cadastro` | Dados pessoais do paciente | Ao cadastrar novo paciente |
| `Avaliacao_Inicial` | Anamnese + exame físico + PROMs | Ao salvar avaliação |
| `Evolucao` | Check-ins diários (EVA, ADM, sono) | Ao salvar check-in |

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

Toda regra clínica do app é baseada em regras explícitas e auditáveis (nunca LLM gerando parecer). Versões clínicas adaptadas pela GENUA (`KOOS-12`, `IKDC-5`, `LEFS-10`, `WOMAC-15`) são identificadas explicitamente na interface e nos laudos; metas locais de acompanhamento não substituem critérios multifatoriais de alta clínica.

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
