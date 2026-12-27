"""Sugestões locais para a ficha. A escolha do tratamento é do profissional."""
import re
import unicodedata

from services.regions import REGIOES

TERMOS = {
    'Joelho': r'joelhos?|patel\w*|menisc\w*|lca|lcp|femoropatel\w*|gonartrose|ligamento cruzado',
    'Tornozelo e pé': r'tornozelos?|pes?|calcane\w*|aquiles|maleol\w*|metatars\w*|talofibular|fascite plantar|retrope|mediope|antepe|talocrural',
    'Ombro': r'ombros?|manguito(?: rotador)?|supraespinhal|glenoumeral',
    'Cotovelo': r'cotovelos?|epicondil\w*',
    'Coluna': r'coluna|lomb\w*|cervical\w*|dorsalgia',
    'Quadril': r'quadril|quadris',
    'Punho e mão': r'punhos?|mao|maos',
}


def _normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.casefold())
    return ''.join(c for c in texto if not unicodedata.combining(c))


def pistas(queixa, historia, diagnostico=''):
    """Agrupa evidências por região, inclusive as que ainda não têm ficha."""
    achados = {}
    for origem, valor in [('queixa', queixa), ('história', historia), ('diagnóstico', diagnostico)]:
        texto = re.sub(r'\b(?:em|de|a) pe\b', ' ', _normalizar(valor))
        for regiao, termos in TERMOS.items():
            if re.search(r'\b(?:' + termos + r')\b', texto):
                achados.setdefault(regiao, []).append(origem)
    return achados


def sugerir_regiao(queixa, historia, diagnostico=''):
    achados = pistas(queixa, historia, diagnostico)
    if len(achados) == 1:
        regiao = next(iter(achados))
        if regiao in REGIOES:
            return regiao
    return None


def sugerir_lado(*campos):
    texto = _normalizar(' '.join(campos))
    lados = [lado for lado, padrao in [('Direito', r'direit[oa]s?'), ('Esquerdo', r'esquerd[oa]s?')]
             if re.search(r'\b' + padrao + r'\b', texto)]
    if len(lados) == 1 and not re.search(r'\b(bilateral|ambos|ambas)\b', texto):
        return lados[0]


def sugerir_perfil(*campos):
    texto = _normalizar(' '.join(campos))
    if re.search(r'\bentorse lateral\b', texto) and not re.search(r'\b(fratura|cirurgia|pos-operatorio|instabilidade|sem|nega)\b', texto):
        return 'Entorse lateral'
