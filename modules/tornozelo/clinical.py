"""Regras puras do tornozelo. Não dependem de Streamlit ou Firestore."""
from datetime import date, datetime
from math import isfinite

REGIAO = 'Tornozelo e pé'
COLECOES = {'avaliacao': 'Tornozelo_Avaliacoes', 'sessao': 'Tornozelo_Sessoes', 'episodio': 'Tornozelo_Episodios'}
PERFIS = ['Entorse lateral', 'Instabilidade recorrente', 'Fratura / pós-imobilização', 'Pós-operatório ligamentar', 'Outra condição de tornozelo/pé']
LADOS = ['Direito', 'Esquerdo', 'Bilateral']
MOVIMENTOS = ['Dorsiflexão', 'Flexão plantar', 'Inversão', 'Eversão']
ZONAS = ['Maléolo lateral', 'Maléolo medial', 'Região anterior', 'Região posterior / Aquiles', 'Seio do tarso', 'Base do 5º metatarso', 'Navicular / mediopé', 'Calcâneo / região plantar', 'Ante pé / dedos']
TESTES_ESPECIAIS = ['Gaveta anterior', 'Gaveta anterolateral reversa', 'Inclinação talar', 'Squeeze test — sindesmose', 'Rotação externa — sindesmose', 'Thompson', 'Palpação ligamentar / óssea']
GESTOS = ['Caminhar', 'Subir escadas', 'Descer escadas', 'Agachamento', 'Elevação do calcanhar', 'Apoio unipodal', 'Correr', 'Saltar / aterrissar', 'Mudar de direção']
IMPACTO = {'Correr', 'Saltar / aterrissar', 'Mudar de direção'}
ESTADOS_TESTE = ['Não testado', 'Não liberado', 'Realizado', 'Incapaz de realizar']
CARGAS = ['Não informada', 'Sem carga', 'Carga parcial', 'Carga conforme tolerância', 'Carga total']
FONTES = [
    ('Neumann — cap. 14 (tornozelo/pé) e 15 (marcha), 2ª edição', 'https://drive.google.com/file/d/1tCYo0PjZ8mAmTNbwqHjCk1vwU62JX8mH/view'),
    ('Diretriz de entorse lateral e instabilidade — JOSPT, 2021', 'https://doi.org/10.2519/jospt.2021.0302'),
    ('PAASS — domínios para retorno ao esporte, 2021', 'https://doi.org/10.1136/bjsports-2021-104087'),
    ('FAAM-Brasil — validação, 2016', 'https://pubmed.ncbi.nlm.nih.gov/26878102/'),
    ('WAX — carga após cirurgia por fratura, 2024', 'https://pubmed.ncbi.nlm.nih.gov/38848738/'),
]


def numero(valor, minimo=None, maximo=None):
    if valor is None or isinstance(valor, bool):
        return None
    try:
        n = float(valor)
    except (ValueError, TypeError):
        return None
    if not isfinite(n) or (minimo is not None and n < minimo) or (maximo is not None and n > maximo):
        return None
    return n


def data_registro(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    for fmt in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(str(valor), fmt).date()
        except ValueError:
            pass
    return date.min


def historico_ate(registros, selecionado):
    """Limita por identidade, incluindo ordenação estável para datas iguais."""
    ordenados = sorted(registros, key=lambda r: (data_registro(r.get('Data')), str(r.get('_doc_id', ''))))
    for i, item in enumerate(ordenados):
        if item.get('_doc_id') == selecionado:
            return ordenados[:i + 1]
    return []


def avaliacao_na_data(avaliacoes, data):
    validas = [a for a in avaliacoes if data_registro(a.get('Data')) <= data_registro(data) and not a.get('Arquivado')]
    return max(validas, key=lambda a: (data_registro(a.get('Data')), str(a.get('_doc_id', ''))), default={})


def avaliacao_da_sessao(avaliacoes, sessao):
    referencia = next((a for a in avaliacoes if a.get('_doc_id') == sessao.get('Avaliacao_ID')
                       and data_registro(a.get('Data')) <= data_registro(sessao.get('Data'))
                       and not a.get('Arquivado')), None)
    return referencia or avaliacao_na_data(avaliacoes, sessao.get('Data'))


def simetria(direito, esquerdo, lado, menor_melhor=False):
    """Acometido/referência; testes de tempo invertem o quociente. Bilateral não define controle saudável."""
    d, e = numero(direito, 0), numero(esquerdo, 0)
    if d is None or e is None or lado not in ('Direito', 'Esquerdo'):
        return None
    afetado, referencia = (d, e) if lado == 'Direito' else (e, d)
    numerador, denominador = (referencia, afetado) if menor_melhor else (afetado, referencia)
    return None if denominador == 0 else 100 * numerador / denominador


def tolerancia(gestos):
    pontos = []
    for item in (gestos or {}).values():
        if item.get('Estado') == 'Incapaz de realizar':
            pontos.append(0)
        elif item.get('Estado') == 'Realizado':
            dor = numero(item.get('Dor'), 0, 10)
            if dor is not None:
                pontos.append(10 - dor)
    return 10 * sum(pontos) / len(pontos) if pontos else None


def carga_liberada(restricoes):
    return (restricoes or {}).get('Carga') in ('Carga parcial', 'Carga conforme tolerância', 'Carga total')


def gesto_permitido(gesto, restricoes):
    return carga_liberada(restricoes) and restricoes.get('Testes_Carga') is True and (gesto not in IMPACTO or (restricoes or {}).get('Impacto') is True)


def restricoes_efetivas(avaliacao, sessao):
    return sessao.get('Restricoes') or avaliacao.get('Restricoes') or {}


def diferenca(atual, inicial):
    a, b = numero(atual), numero(inicial)
    return a - b if a is not None and b is not None else None


def validar(payload, tipo, paciente, episodio, avaliacao=None):
    erros = []
    if payload.get('Paciente') != paciente or not paciente or payload.get('Episodio_ID') != episodio or not episodio or payload.get('Membro') != REGIAO:
        erros.append('O registro não pertence ao paciente, região ou tratamento ativo.')
    if data_registro(payload.get('Data')) == date.min:
        erros.append('Informe uma data válida.')
    if tipo == 'avaliacao' and not str(payload.get('QP', '')).strip():
        erros.append('Preencha a queixa principal.')
    for campo, mn, mx in [('Dor', 0, 10), ('Dor_24h', 0, 10), ('Percepcao_Funcao', 0, 100), ('GROC', -7, 7), ('Meta_Pct', 0, 100), ('Confianca', 0, 10)]:
        if payload.get(campo) is not None and numero(payload[campo], mn, mx) is None:
            erros.append(f'{campo}: valor inválido.')
    if tipo == 'sessao':
        if not avaliacao or avaliacao.get('Paciente') != paciente or avaliacao.get('Membro') != REGIAO or avaliacao.get('Episodio_ID') != episodio or data_registro(avaliacao.get('Data')) > data_registro(payload.get('Data')) or payload.get('Avaliacao_ID') != avaliacao.get('_doc_id'):
            erros.append('A avaliação de referência não é válida para esta sessão.')
    restricoes = restricoes_efetivas(avaliacao or payload, payload)
    em_carga = carga_liberada(restricoes) and restricoes.get('Testes_Carga') is True
    if any(payload.get(grupo) for grupo in ('Lunge', 'Resistencia', 'Equilibrio')) and not em_carga:
        erros.append('Registre a autorização para os testes em carga.')
    if payload.get('Saltos') and not (em_carga and restricoes.get('Impacto') is True):
        erros.append('Registre a autorização de impacto para os saltos.')
    for grupo, minimo, maximo in [('ADM', -30, 100), ('Lunge', 0, 40), ('Edema', 0, 150), ('Perimetria', 0, 100), ('Dinamometria', 0, 3000), ('Forca_Manual', 0, 5), ('Resistencia', 0, 200), ('Equilibrio', 0, 600), ('Saltos', 0, 600)]:
        for medida in (payload.get(grupo) or {}).values():
            if any(v is not None and numero(v, minimo, maximo) is None for v in medida.values()):
                erros.append(f'{grupo}: medida fora da faixa de registro.')
    for nome, item in (payload.get('Gestos') or {}).items():
        if item.get('Estado') == 'Realizado' and item.get('Dor') is not None and numero(item['Dor'], 0, 10) is None:
            erros.append(f'{nome}: dor inválida.')
        if item.get('Estado') == 'Realizado' and not gesto_permitido(nome, restricoes):
            erros.append(f'{nome}: registre a autorização de carga/impacto antes do teste.')
    return erros


def resumo_clinico(avaliacao, historico):
    """Descreve medidas observadas, sem diagnosticar, prescrever ou liberar alta."""
    if not historico:
        return ['Ainda não há sessões registradas neste tratamento.']
    atual, inicial = historico[-1], historico[0]
    texto = []
    for campo, nome, unidade in [('Dor', 'Dor atual', '/10'), ('Percepcao_Funcao', 'Função percebida', '%')]:
        n = numero(atual.get(campo))
        if n is not None:
            texto.append(f'{nome}: {n:g}{unidade}.')
    g = numero(atual.get('GROC'), -7, 7)
    if g is not None:
        texto.append(f'Mudança percebida (GROC): {g:+g}, na escala de −7 a +7.')
    for nome, gesto in (atual.get('Gestos') or {}).items():
        n = numero(gesto.get('Dor'), 0, 10)
        antes = (inicial.get('Gestos') or {}).get(nome, {})
        n0 = numero(antes.get('Dor'), 0, 10)
        if gesto.get('Estado') == 'Realizado' and n is not None:
            if len(historico) > 1 and antes.get('Estado') == 'Realizado' and n0 is not None:
                texto.append(f'{nome}: dor de {n0:g}/10 para {n:g}/10. Comparar também as condições e a capacidade de execução.')
            else:
                texto.append(f'{nome}: dor registrada de {n:g}/10.')
    if not texto:
        texto.append('Medidas insuficientes para descrever a evolução nesta sessão.')
    texto.append('Menor dor isoladamente não comprova recuperação de força, equilíbrio ou prontidão esportiva.')
    return texto


def dominios_paass(avaliacao, sessao):
    """Disponibilidade de informação, sem soma ou classificação de aptidão."""
    return {
        'Dor': numero(sessao.get('Dor'), 0, 10) is not None,
        'Mobilidade / força / resistência': bool(avaliacao.get('ADM')) and bool(avaliacao.get('Dinamometria')),
        'Percepção / confiança': numero(sessao.get('Confianca'), 0, 10) is not None,
        'Controle sensório-motor': bool(avaliacao.get('Equilibrio')),
        'Desempenho funcional / esportivo': any(v.get('Estado') == 'Realizado' for v in (sessao.get('Gestos') or {}).values()),
    }


def pontos_curva(registros, campos):
    """Trechos separados impedem que uma linha atravesse uma medida ausente."""
    pontos = []
    for campo in campos:
        trecho = 0
        for i, r in enumerate(registros):
            n = numero(r.get(campo))
            if n is None:
                trecho += 1
                continue
            pontos.append({'Sessão': r['Sessão'], 'Medida': campo, 'Valor': n,
                           'Trecho': f'{campo}:{trecho}', 'Ordem': i})
    return pontos


def percentual_formatado(valor):
    """Mesma precisão nos indicadores do painel e do laudo; cálculo permanece integral."""
    n = numero(valor)
    return 'Não medido' if n is None else f'{n:.1f}'.rstrip('0').rstrip('.') + '%'
