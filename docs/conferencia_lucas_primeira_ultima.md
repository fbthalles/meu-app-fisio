# Conferência numérica — Lucas, primeira e última sessão

Conferência de 10/12/2026 sobre o banco local efetivamente usado na prévia. Os documentos coincidem com o cenário original: 3 avaliações e 12 sessões. Nenhuma medida clínica foi alterada nesta conferência.

## Resultado

Os valores e vínculos de referência estão corretos. Corrigida apenas a apresentação da tolerância final: painel e laudo agora mostram 95,6%, em vez de 95,6% no painel e 95,5556% no laudo. O cálculo integral continua disponível nos dados dos gráficos. A fonte e a data das medidas atuais ficaram explícitas no painel e no laudo.

| Indicador | Sessão 1 — 03/11 | Sessão 12 — 28/11 | Fonte |
|---|---:|---:|---|
| Dor atual /10 | 5.0 | 0.0 | Check-in |
| Pior dor em 24h /10 | 7.0 | 1.0 | Check-in |
| Função percebida % | 43.0 | 88.0 | Check-in |
| Proximidade da meta % | 28.0 | 85.0 | Check-in |
| GROC | 0 | 5 | Check-in |
| Confiança /10 | 3.0 | 8.0 | Check-in |
| PASS | Não | Sim | Check-in |
| Tolerância nos gestos | 55% | 95,6% | Cálculo sobre os gestos de cada sessão |

A primeira sessão inclui seis gestos realizados, com dores 4, 4, 5, 5, 5 e 4: média 4,5/10 → tolerância 55%. Os três gestos não liberados são excluídos. Na última, os nove gestos têm soma de dor 4 e média 4/9: (10 − 4/9) × 10 = 95,555…%, exibido como 95,6%.

## Mobilidade, edema e perimetria

D/E = direito/esquerdo. As medidas de avaliação e check-in são mantidas separadas, pois ocorreram em dias diferentes.

| Medida | Avaliação 02/11 | Sessão 03/11 | Reavaliação 24/11 | Sessão 28/11 |
|---|---|---|---|---|
| Dorsiflexão (°, D/E) | 5.0 / 20.0 | 5.0 / 20.0 | 18.0 / 20.0 | 18.0 / 20.0 |
| Flexão plantar (°, D/E) | 32.0 / 50.0 | 32.0 / 50.0 | 47.0 / 50.0 | 48.0 / 50.0 |
| Inversão (°, D/E) | 18.0 / 35.0 | Não medido | 32.0 / 35.0 | Não medido |
| Eversão (°, D/E) | 8.0 / 15.0 | Não medido | 14.0 / 15.0 | Não medido |
| Joelho à parede (cm, D/E) | 3.0 / 11.0 | 3.0 / 11.0 | 9.0 / 11.0 | 10.0 / 11.0 |
| Figura de oito (cm, D/E) | 55.0 / 52.0 | 55.0 / 52.0 | 52.5 / 52.0 | 52.2 / 52.0 |
| Panturrilha (cm, D/E) | 35.0 / 36.5 | Não medido | 36.0 / 36.5 | Não medido |

Diferenças legítimas: função percebida 40% na avaliação inicial e 43% na sessão 1; 83% na reavaliação final e 88% na sessão 12. Flexão plantar direita 47° na reavaliação e 48° no último check-in. Lunge direito 9 cm versus 10 cm; edema direito 52,5 cm versus 52,2 cm. Esses valores não devem ser forçados a coincidir.

## Dinamometria — avaliação de referência

| Movimento | 02/11: D/E kgf | LSI | 24/11: D/E kgf | LSI |
|---|---:|---:|---:|---:|
| Dorsiflexão | 16 / 25 | 64% | 23 / 25 | 92% |
| Flexão plantar | 28 / 40 | 70% | 38 / 40 | 95% |
| Inversão | 12 / 20 | 60% | 18.5 / 20 | 92.5% |
| Eversão | 12 / 20 | 60% | 18 / 20 | 90% |

LSI conferido por divisão independente: direito ÷ esquerdo × 100. A sessão 1 usa 02/11; a sessão 12 usa 24/11. A força não foi medida novamente nos check-ins.

## Demais números da avaliação

| Medida | 02/11 | 24/11 |
|---|---|---|
| Forca_Manual: Dorsiflexão (D/E) | 4.0 / 5.0 | 4.0 / 5.0 |
| Forca_Manual: Eversão (D/E) | 4.0 / 5.0 | 4.0 / 5.0 |
| Forca_Manual: Flexão plantar (D/E) | 4.0 / 5.0 | 4.0 / 5.0 |
| Forca_Manual: Inversão (D/E) | 4.0 / 5.0 | 4.0 / 5.0 |
| Resistencia: Elevação unipodal do calcanhar (D/E) | 6.0 / 25.0 | 23.0 / 25.0 |
| Equilibrio: Alcance anterior (D/E) | 42.0 / 62.0 | 60.0 / 62.0 |
| Equilibrio: Alcance posterolateral (D/E) | 60.0 / 88.0 | 85.0 / 88.0 |
| Equilibrio: Alcance posteromedial (D/E) | 65.0 / 90.0 | 87.0 / 90.0 |
| Equilibrio: Apoio unipodal (D/E) | 12.0 / 30.0 | 30.0 / 30.0 |
| Saltos: Figure-of-eight hop (D/E) | Não medido | 15.0 / 13.0 |
| Saltos: Side hop (D/E) | Não medido | 13.5 / 11.5 |
| FAAM — atividades diárias (%) | 55.0 | 93.0 |
| FAAM — esporte (%) | 20.0 | 72.0 |
| LEFS original (0–80) | 38.0 | 70.0 |

## Verificação

- Teste de integração abre o painel real em Streamlit AppTest, alterna entre primeira/última sessão e compara métricas, tabela de evolução, dinamometria e o HTML efetivamente enviado ao botão de download.
- Abre também o formulário real das duas avaliações e confere os campos de força, mobilidade e percepção.
- Testes independentes verificam os valores esperados, os quatro LSI, tolerância, fonte temporal e ausência de registros futuros no laudo da sessão 1.
- Laudos locais regenerados em `.local/laudo_lucas_primeira_sessao.html` e `.local/laudo_lucas_tornozelo.html`.
- Suíte completa: 108 testes aprovados. Prévia reiniciada e conferida no navegador: painel e laudo exibem 95,6%, fonte temporal explícita e eversão 18/20 kgf (LSI 90%).
- Nenhuma gravação no Firebase e nenhum deploy.
