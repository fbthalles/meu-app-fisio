"""Comparações descritivas do tornozelo, limitadas à sessão selecionada."""
from . import clinical as c


def medida(registro, grupo, nome, lado):
    return c.numero(((registro.get(grupo) or {}).get(nome) or {}).get(lado))


def valor(n, unidade=''):
    if n is None:
        return '—'
    return f'{n:g}'.replace('.', ',') + unidade


def resumo_gesto(item):
    if not item:
        return 'Sem registro'
    if item.get('Estado') != 'Realizado':
        return item.get('Estado') or 'Sem registro'
    dor = c.numero(item.get('Dor'), 0, 10)
    qtd = c.numero(item.get('Capacidade'), 0)
    texto = f'Dor {valor(dor, "/10")}' if dor is not None else 'Dor não medida'
    if qtd is not None:
        texto += ' · ' + valor(qtd, ' ' + (item.get('Unidade') or '').lower())
    return texto.strip()


def comparar_gesto(historico, nome):
    """Compara o mesmo gesto sem equiparar doses, protocolos ou incapacidade à dor."""
    hoje = (historico[-1].get('Gestos') or {}).get(nome) or {}
    anterior = None
    for i, sessao in enumerate(historico[:-1], 1):
        gesto = (sessao.get('Gestos') or {}).get(nome) or {}
        if gesto.get('Estado') == 'Realizado':
            anterior = i, gesto
            break
    if not anterior or hoje.get('Estado') != 'Realizado':
        return anterior, 'Sem duas execuções para comparar até esta sessão.'
    _, antes = anterior
    notas = []
    d1, d2 = (c.numero(g.get('Dor'), 0, 10) for g in (antes, hoje))
    if None not in (d1, d2):
        notas.append('Dor sem mudança.' if d1 == d2 else f'Dor de {valor(d1, "/10")} para {valor(d2, "/10")}.')
    else:
        notas.append('Falta uma nota de dor para comparar.')
    q1, q2 = (c.numero(g.get('Capacidade'), 0) for g in (antes, hoje))
    if None in (q1, q2) or not antes.get('Unidade'):
        notas.append('Quantidade ou unidade incompleta.')
    elif antes['Unidade'] != hoje.get('Unidade'):
        notas.append('Unidades diferentes. Compare as quantidades separadamente.')
    elif q1 != q2:
        notas.append(f'Quantidade de {valor(q1)} para {valor(q2)} {hoje["Unidade"].lower()}.')
    if not antes.get('Condicoes') or not hoje.get('Condicoes'):
        notas.append('Condições de execução incompletas.')
    elif antes['Condicoes'] != hoje['Condicoes']:
        notas.append('As condições mudaram. Confira o apoio e o protocolo.')
    return anterior, ' '.join(notas)


def blocos(av, atual):
    """Seis blocos de documentação do GENUA. Cada estado se refere aos campos exibidos."""
    lado = atual.get('Lado') or av.get('Lado')
    lados = c.LADOS[:2] if lado == 'Bilateral' else [lado]

    def linha(titulo, campos, fonte):
        presentes = sum(v != '—' for _, v in campos)
        return dict(titulo=titulo, campos=campos, fonte=fonte,
                    estado='Registrado' if presentes == len(campos) else 'Parcial' if presentes else 'Pendente')

    def bilateral(rotulo, registro, grupo, nome, unidade):
        return [(f'{rotulo} · {l[0]}' if l else rotulo, valor(medida(registro, grupo, nome, l), unidade))
                for l in lados]

    def escala(k, u, maximo):
        return valor(c.numero(atual.get(k), 0, maximo), u)

    gestos = (atual.get('Gestos') or {}).values()
    feitos = [g for g in gestos if g.get('Estado') == 'Realizado']
    com_dor = sum(c.numero(g.get('Dor'), 0, 10) is not None for g in feitos)
    incapazes = sum(g.get('Estado') == 'Incapaz de realizar' for g in gestos)
    desempenho = linha('🏃 Desempenho nos gestos', [('Realizados', str(len(feitos))),
                        ('Com nota de dor', f'{com_dor} de {len(feitos)}' if feitos else '—'),
                        ('Incapaz de realizar', str(incapazes))], 'Sessão')
    if not feitos and not incapazes:
        desempenho['estado'] = 'Pendente'
    elif com_dor < len(feitos):
        desempenho['estado'] = 'Parcial'
    forca = bilateral('Flexão plantar', av, 'Dinamometria', 'Flexão plantar', ' ' + (av.get('Dinamometria_Unidade') or ''))
    forca += bilateral('Elevação do calcanhar', av, 'Resistencia', 'Elevação unipodal do calcanhar', ' rep.')
    return [
        linha('🔥 Dor e resposta em 24h', [('Dor atual', escala('Dor', '/10', 10)), ('Pior em 24h', escala('Dor_24h', '/10', 10))], 'Sessão'),
        linha('📐 Mobilidade e edema', bilateral('Dorsiflexão', atual, 'ADM', 'Dorsiflexão', '°') +
              bilateral('Figura de oito', atual, 'Edema', 'Figura de oito', ' cm'), 'Sessão'),
        linha('💪 Força e resistência', forca, 'Avaliação'),
        linha('⚖️ Equilíbrio', bilateral('Apoio unipodal', av, 'Equilibrio', 'Apoio unipodal', ' s') +
              bilateral('Alcance anterior', av, 'Equilibrio', 'Alcance anterior', ' cm'), 'Avaliação'),
        desempenho,
        linha('🎯 Percepção do paciente', [('Função', escala('Percepcao_Funcao', '%', 100)),
              ('Confiança', escala('Confianca', '/10', 10)), ('Meta', escala('Meta_Pct', '%', 100))], 'Sessão')
    ]


def variacoes(historico):
    """Compara a primeira e a anterior com a atual, sem preencher lacunas."""
    atual = historico[-1]
    chaves = [('Dor atual', 'Dor', '/10', 10), ('Pior dor em 24h', 'Dor_24h', '/10', 10),
              ('Função percebida', 'Percepcao_Funcao', '%', 100), ('Confiança', 'Confianca', '/10', 10),
              ('Proximidade da meta', 'Meta_Pct', '%', 100)]
    def linha(nome, campo, unidade):
        inicial = campo(historico[0])
        ultimo = campo(atual)
        anterior = campo(historico[-2]) if len(historico) > 1 else None
        return (nome, unidade, inicial, anterior, ultimo)
    linhas = [linha(nome, lambda s: c.numero(s.get(k), 0, limite), u) for nome, k, u, limite in chaves]
    lados = c.LADOS[:2] if atual.get('Lado') == 'Bilateral' else [atual.get('Lado')]
    for lado in lados:
        for grupo, nome, unidade in [('ADM', 'Dorsiflexão', '°'), ('ADM', 'Flexão plantar', '°'),
                                     ('Edema', 'Figura de oito', ' cm'), ('Lunge', 'Joelho à parede', ' cm')]:
            linhas.append(linha(f'{nome} · {lado}', lambda s: medida(s, grupo, nome, lado), unidade))
    return linhas


def pontos_revisao(av, historico):
    atual = historico[-1]
    observacoes = []
    for flag in av.get('Bandeiras') or []:
        observacoes.append(f'Bandeira na avaliação de referência · {flag}. Confirme o estado atual.')
    restr = c.restricoes_efetivas(av, atual)
    if not restr.get('Testes_Carga') or not c.carga_liberada(restr):
        observacoes.append('Sem autorização registrada para testes em carga nesta sessão.')
    elif not restr.get('Impacto'):
        observacoes.append('Sem autorização de impacto registrada nesta sessão.')
    if len(historico) > 1:
        for nome, unidade, _, anterior, ultimo in variacoes(historico):
            if anterior is None or ultimo is None:
                continue
            if ((nome in ('Dor atual', 'Pior dor em 24h') and ultimo > anterior) or
                    (nome in ('Função percebida', 'Confiança') and ultimo < anterior)):
                observacoes.append(f'{nome} passou de {valor(anterior, unidade)} para {valor(ultimo, unidade)} desde a sessão anterior.')
        if atual.get('Protocolo_Medidas') != historico[0].get('Protocolo_Medidas'):
            observacoes.append('O registro do protocolo de medidas mudou desde a primeira sessão. Confira a comparabilidade.')
    incapazes = [nome for nome, g in (atual.get('Gestos') or {}).items() if g.get('Estado') == 'Incapaz de realizar']
    if incapazes:
        observacoes.append('Gestos marcados como incapaz · ' + ', '.join(incapazes))
    dores = {nome: c.numero(g.get('Dor'), 0, 10) for nome, g in (atual.get('Gestos') or {}).items()
             if g.get('Estado') == 'Realizado' and c.numero(g.get('Dor'), 0, 10) is not None}
    if dores and max(dores.values()) > 0:
        pico = max(dores.values())
        observacoes.append('Maior dor entre os gestos realizados · ' + ', '.join(k for k,v in dores.items() if v == pico) + f' ({pico:g}/10).')
    return observacoes


def comparar_forca(avaliacoes, referencia):
    """Compara reavaliações do mesmo lado e tratamento até a referência da sessão."""
    if not referencia or not referencia.get('Dinamometria'):
        return None, [], ''
    anteriores = [a for a in avaliacoes if not a.get('Arquivado') and a.get('Dinamometria')
                  and all(a.get(k) == referencia.get(k) for k in ('Paciente', 'Episodio_ID', 'Lado'))
                  and c.data_registro(a.get('Data')) < c.data_registro(referencia.get('Data'))]
    inicial = min(anteriores, key=lambda a: (c.data_registro(a.get('Data')), a.get('_doc_id', '')), default=None)
    aviso = ''
    if inicial:
        for k, descricao in [('Dinamometria_Unidade', 'Unidade'), ('Protocolo_Dinamometria', 'Descrição do protocolo')]:
            if not referencia.get(k) or referencia[k] != inicial.get(k):
                aviso = f'{descricao} diferente ou ausente. Exibindo apenas as medidas da avaliação de referência.'
                inicial = None
                break
    def lsi(av, movimento):
        return c.simetria(medida(av, 'Dinamometria', movimento, 'Direito'),
                          medida(av, 'Dinamometria', movimento, 'Esquerdo'), av.get('Lado'))
    linhas = []
    lado = referencia.get('Lado')
    unidade = ' ' + (referencia.get('Dinamometria_Unidade') or '')
    for nome in c.MOVIMENTOS:
        if nome not in referencia['Dinamometria']:
            continue
        linha = {'Movimento': nome}
        for l in c.LADOS[:2] if lado == 'Bilateral' else [lado]:
            if inicial:
                linha[f'Inicial · {l}'] = valor(medida(inicial, 'Dinamometria', nome, l), unidade)
            linha[f'Referência · {l}'] = valor(medida(referencia, 'Dinamometria', nome, l), unidade)
        if lado in c.LADOS[:2]:
            if inicial:
                linha['LSI inicial'] = c.percentual_formatado(lsi(inicial, nome))
            linha['LSI de referência'] = c.percentual_formatado(lsi(referencia, nome))
        linhas.append(linha)
    return inicial, linhas, aviso
