# Lucas Andrade — caso fictício de tornozelo

Cenário para revisar o painel e o laudo antes do deploy. Homem fictício de 32 anos, entorse lateral direita em 29/10/2026; dificuldade principal: descer escadas e retornar ao futebol recreativo. Não é um protocolo de reabilitação.

Avaliação inicial: 02/11/2026. Reavaliações: 14/11 e 24/11. Todas as abas foram preenchidas, incluindo os dois lados, testes especiais, perimetria, edema, trofismo, função e questionários sintéticos. Impacto inicialmente não liberado; saltos medidos apenas na fase autorizada do roteiro.

| Sessão | Data | Dor /10 | Função % | GROC | DF direita ° | Lunge direito cm |
|---|---|---:|---:|---:|---:|---:|
| 1 | 2026-11-03 | 5 | 43.0 | +0 | 5 | 3 |
| 2 | 2026-11-05 | 4 | 48.0 | +1 | 6 | 4 |
| 3 | 2026-11-07 | 3 | 53.0 | +2 | 8 | 4.5 |
| 4 | 2026-11-10 | 3 | 58.0 | +2 | 10 | 5 |
| 5 | 2026-11-12 | 2 | Não coletada | +3 | 12 | 6 |
| 6 | 2026-11-14 | 3 | 60.0 | +2 | 11 | 5.5 |
| 7 | 2026-11-17 | 2 | 68.0 | +3 | 13 | 7 |
| 8 | 2026-11-19 | 2 | 73.0 | +4 | 14 | 7.5 |
| 9 | 2026-11-21 | 1 | 78.0 | +4 | 15 | 8 |
| 10 | 2026-11-24 | 1 | 83.0 | +5 | 17 | 9 |
| 11 | 2026-11-26 | 0 | 86.0 | +5 | 18 | 9.5 |
| 12 | 2026-11-28 | 0 | 88.0 | +5 | 18 | 10 |

## Pontos para conferir

- Sessão 5: função percebida não coletada propositalmente; deve deixar lacuna, não virar zero.
- Sessão 6: piora passageira após esforço; a curva não é uma melhora artificialmente perfeita.
- Sessões 11 e 12: dor atual zero válida; ainda existe desconforto nos gestos de impacto.
- Última sessão: função percebida 88%, GROC +5, meta pessoal 85%, tolerância nos gestos aproximadamente 95,6%.
- LSI de eversão: 60% na avaliação inicial, 75% na intermediária e 90% na final. Medidas de força vêm da avaliação de referência, não são copiadas como nova medida em cada check-in.
- Abrir a sessão 1 deve mostrar a avaliação de 02/11 e LSI de eversão 60%, sem trazer a avaliação final.
- Lados esquerdo e direito têm valores próprios. O esquerdo foi descrito sem sintomas.
- FAAM/LEFS são totais sintéticos para testar a interface; nenhum questionário foi aplicado de verdade.

## Persistência e abertura

Dados originais: `fixtures/tornozelo_lucas_12_sessoes.json`. Banco editável exclusivamente local: `.local/genua_ankle_preview.sqlite3` (ignorado pelo Git). Reabrir a prévia preserva edições e não duplica os 12 registros. Nenhum acesso ao Firebase é necessário.

Executar: `.venv/bin/streamlit run scripts/preview_tornozelo.py --server.address 127.0.0.1 --server.port 8503`. O processo anterior pode continuar usando `/tmp/genua-ankle-preview.py`, que encaminha para este script.

O cenário foi validado pelas regras do aplicativo; a persistência foi verificada com reabertura do arquivo, repetição da carga inicial e conflito entre duas edições.
