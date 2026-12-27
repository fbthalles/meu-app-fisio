# GENUA — módulo de tornozelo e pé

Implementado localmente em 10/12/2026. Esta etapa não inclui push ou deploy.

## Uso

No prontuário, escolher **Região do tratamento → Tornozelo e pé**. Criar um tratamento com título, lado e condição principal. Preencher a avaliação, registrar os check-ins e escolher a sessão no painel. O mesmo paciente pode ter tratamentos diferentes de tornozelo, mantendo o histórico de joelho nas coleções anteriores.

| Recurso | Conteúdo do tornozelo |
|---|---|
| Anamnese | Queixa, mecanismo, cirurgia, antecedentes, objetivo, conduta e restrições vigentes |
| Dor / triagem | Dor atual e em 24 h, zonas bilaterais, bandeiras, exame neurovascular, encaminhamento e sono |
| Físico | Marcha, inspeção, trofismo, figura de oito, perimetria de panturrilha e protocolos |
| ADM | Dorsiflexão, flexão plantar, inversão, eversão bilaterais e joelho à parede |
| Força | Dinamometria em kgf ou N, protocolo, LSI quando calculável e força manual |
| Testes especiais | Gavetas, inclinação talar, sindesmose, Thompson, palpação e registro da triagem de Ottawa |
| Funcional | Gestos, dor durante execução, quantidade, condições, elevação do calcanhar, equilíbrio, alcances e saltos autorizados |
| Percepção | Função global, proximidade da meta, GROC, PASS e confiança registrados separadamente |
| Questionários | Registro de resultados de FAAM, CAIT, OMAS e LEFS, com versão/fonte. Os formulários integrais não foram incorporados; não há soma automática de itens |
| Check-in | Dor, resposta em 24 h, sono, restrições, ADM, edema, joelho à parede, gestos, percepção e conduta |
| Painel | Curvas de evolução, dados da avaliação de referência, dinamometria, tabelas funcionais e síntese descritiva |
| Laudo | HTML autônomo com impressão pelo navegador, avaliação completa, evolução e conclusão do fisioterapeuta |
| Histórico | IDs próprios, edição com controle de versão, salvamento manual/automático opcional, arquivamento e restauração |

## Regras e limites clínicos

- Ausente não vira zero. Os gráficos interrompem a linha em dados ausentes; dor zero permanece válida.
- LSI = acometido / referência × 100. Sem dois valores, com referência zero ou comprometimento bilateral, não há LSI. Força unilateral continua visível. A troca kgf/N não converte números automaticamente.
- Tolerância nos gestos mantém a regra anterior do GENUA: média de (10 − dor) × 10. Incapaz recebe zero; não testado/não liberado é excluído. Esse índice descreve tolerância à dor, não recuperação funcional global.
- Quantidade, unidade e condições de cada gesto ficam junto à dor. Não se afirma melhora clinicamente significativa apenas porque a dor caiu.
- Sessões preservam o ID da avaliação de referência. A referência deve pertencer ao mesmo paciente/tratamento e não pode ter data posterior. Se a referência original não estiver disponível, o painel busca a avaliação elegível pela data e informa sua origem.
- Ao mudar a data de uma sessão nova para outro contexto de avaliação, restrições e seleção dos gestos são recarregadas. O profissional deve conferir a orientação vigente.
- A ordenação usa data e ID estável para desempatar registros do mesmo dia; não há registro de horário clínico nesta versão.
- Carga, testes em carga e impacto dependem da autorização registrada pelo profissional. O aplicativo não libera apoio após fratura por um prazo fixo.
- PAASS organiza a disponibilidade de dados na entorse/instabilidade; não é pontuação de aptidão, checklist completo de retorno ou protocolo para fratura.
- Os insights são descrições calculadas a partir dos registros; não há nova integração de IA generativa nesta etapa. Não produzem diagnóstico ou alta automática.

## Fundamentação

- Neumann, *Cinesiologia do Aparelho Musculoesquelético*, tradução da 2ª edição, Elsevier, 2011. O arquivo do usuário está registrado como referência de cinesiologia; capítulos 14 e 15 tratam de tornozelo/pé e marcha. Não foi convertido em um mecanismo de consulta automática, nem usado para atribuir cortes universais de normalidade.
- [Diretriz JOSPT 2021 — entorse lateral e instabilidade](https://doi.org/10.2519/jospt.2021.0302): orienta o conjunto de domínios de avaliação; os protocolos de medição devem ser registrados para comparação.
- [Consenso PAASS 2021](https://doi.org/10.1136/bjsports-2021-104087): domínios de retorno ao esporte após entorse lateral, sem total validado inventado pelo app.
- [FAAM-Brasil — validação](https://pubmed.ncbi.nlm.nih.gov/26878102/): manter versão e pontuação do instrumento completo; transcrição de total não substitui aplicação dos itens.
- [WAX, 2024](https://pubmed.ncbi.nlm.nih.gov/38848738/): estudo de carga após cirurgia de fratura de tornozelo em população específica; não fundamenta liberação automática para qualquer fratura.

A conferência de software não substitui revisão clínica dos protocolos e da adequação dos instrumentos a cada condição.

## Organização e crescimento

`services/regions.py` registra as regiões e os módulos de avaliação/check-in/painel. `modules/tornozelo/clinical.py` concentra cálculos e validações sem Streamlit; `repository.py` concentra persistência; `ui.py` monta as telas; `report.py` gera o laudo. As coleções novas são `Tornozelo_Episodios`, `Tornozelo_Avaliacoes` e `Tornozelo_Sessoes`, com `Schema_Version=1` e vínculo de tratamento. Nenhuma migração dos documentos de joelho foi executada.

Streamlit e Firebase podem continuar nesta expansão. Mais articulações exigem módulos clínicos próprios, não uma mudança imediata de tecnologia. O limite operacional deve ser medido por usuários simultâneos, tempo de resposta, volume de leitura/escrita, custos e recursos necessários. Não foi feito teste de carga nesta etapa.

A [arquitetura do Streamlit](https://docs.streamlit.io/develop/concepts/architecture/architecture) exige dimensionamento do servidor e cuidado com sessões/arquivos ao usar múltiplas réplicas. O [Firestore](https://firebase.google.com/docs/firestore/understand-reads-writes-scale) pode escalar, mas desempenho depende do modelo de dados e dos padrões de acesso. Para uma operação maior, avaliar também hospedagem, índices/consultas, IDs permanentes de pacientes e separação de organizações; a preparação de segurança para uso real permanece no escopo adiado pelo usuário.

## Validação realizada

- 104 testes automatizados passaram: 90 existentes e 14 novos, com dados sintéticos em memória e Streamlit AppTest.
- Cobertura nova: criação/edição, identidade de gravação e repetição após falha, conflito de versão, isolamento de paciente/região/tratamento, arquivamento/restauração, troca de ficha, sessão antiga, mudança de data/restrições, restauração da região por URL, zero, ausência, unilateralidade, LSI, autorização de carga, lacunas dos gráficos e escape de HTML.
- O AppTest 1.50 apresenta limitação na serialização de `segmented_control` com escolha única. O teste integrado usa o fallback de rádio já existente; a navegação real com botões foi conferida no navegador.
- Prévia isolada no navegador: avaliação, check-in, painel, dinamometria e laudo. Conferência a 390 × 844: ADM lado a lado e largura da página de 390 px, sem transbordamento horizontal global.
- A prévia usa registros sintéticos em memória e não se conecta ao Firebase. Não foram escritos pacientes no banco oficial.
- Não verificados nesta etapa: operação em escala, gravação desta ampliação no Firestore oficial, impressão física e validação clínica em atendimento.

Comando: `MPLCONFIGDIR=/tmp/genua-matplotlib .venv/bin/python -m unittest discover -s tests -q`.
