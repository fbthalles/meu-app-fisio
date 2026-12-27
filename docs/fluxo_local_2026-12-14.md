# GENUA · Avaliação por região

## Ambiente de validação

Na pasta `meu-app-fisio`, inicie a prévia combinada com o comando abaixo.

```sh
GENUA_PREVIA_QA=1 .venv/bin/python -m streamlit run scripts/preview_tornozelo.py --server.address 127.0.0.1 --server.port 8517 --server.headless true
```

A [prévia local](http://127.0.0.1:8517/) usa o arquivo `.local/genua_qa.sqlite3`. O script substitui o cliente do Firebase por armazenamento local. O caso de Lucas vem de `fixtures/tornozelo_lucas_12_sessoes.json`. O caso de Maria Lua depende do arquivo local `.emulator/casos.json`. A prévia anterior continua em `.local/genua_ankle_preview.sqlite3`. Os registros de exemplo são adicionados somente quando seus IDs estão ausentes.

## Roteiro para conferir a interface

1. Em **Novo paciente**, informe um nome fictício e o diagnóstico “Entorse lateral do tornozelo esquerdo”. Salve o cadastro. Confira a região, o lado e a condição sugeridos. Acrescente queixa, história e objetivo e confirme. Os textos devem chegar à ficha de tornozelo e pé.
2. Confira as sete abas na mesma ordem que no joelho. Em **Dor**, marque uma zona no mapa e remova pela lista. Em **Funcional e força**, experimente uma força unilateral e depois as duas medidas. Salve explicitamente a nova ficha de tornozelo antes de trocar de tela.
3. Em **Pacientes**, selecione o tratamento e abra o check-in. O seletor deve começar em nova sessão. Confira que a edição de registros anteriores depende de escolher a sessão.
4. Abra o painel, selecione a sessão e use **Gerar laudo** abaixo das abas. Confira o valor da sessão e a data de origem da dinamometria. O GROC e a proximidade da meta são campos independentes.
5. Confira o mesmo caminho com Maria Lua. Para mudar a região, volte a **Pacientes** e escolha outro tratamento ou **Iniciar novo tratamento**.

| Caso fictício | Dor | ADM | Tolerância nos gestos | Simetria de força |
|---|---:|---|---:|---|
| Lucas · S1 | 5/10 | Dorsiflexão direita 5° | 55% | Flexão plantar 70% |
| Lucas · S12 | 0/10 | Dorsiflexão direita 18° | 95,6% | Flexão plantar 95% |
| Maria Lua · S12 | 1/10 | Flexão 135° | 97% | Quadríceps 75% |

## Limites

A sugestão usa palavras da queixa, história e diagnóstico. Exige confirmação profissional. Uma região sem ficha pode ficar em rascunho temporário enquanto se permanece na lista, sem gravação clínica. O joelho mantém o histórico anterior por paciente. O tornozelo usa tratamentos separados. O mapa é esquemático. Os arcos de ADM mostram graus medidos dentro dos limites do formulário, sem meta clínica presumida.

Para repetir a suíte, execute `.venv/bin/python -m unittest discover -s tests`. A prévia verifica o comportamento de software com dados fictícios. A revisão clínica, a impressão física e o teste em aparelho real são verificações separadas.
