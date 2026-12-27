"""Registro de regiões: novas articulações não exigem copiar a aplicação."""
REGIOES = {
    'Joelho': {'avaliacao': ('modulo_avaliacao', 'render'), 'sessao': ('modulo_checkin', 'render'), 'painel': ('modulo_painel', 'render')},
    'Tornozelo e pé': {'avaliacao': ('modules.tornozelo.ui', 'render_avaliacao'), 'sessao': ('modules.tornozelo.ui', 'render_sessao'), 'painel': ('modules.tornozelo.ui', 'render_painel')},
}


def regiao_valida(valor):
    return valor if valor in REGIOES else 'Joelho'


def trocar_regiao(estado, regiao):
    from services.patient_context import limpar_contexto_paciente
    regiao = regiao_valida(regiao)
    if regiao != estado.get('membro_ativo', 'Joelho'):
        limpar_contexto_paciente(estado)
        estado['membro_ativo'] = regiao
        estado['modulo_ativo'] = 'Avaliação Inicial 🔎'


def destino(regiao, menu):
    tipo = {'Avaliação Inicial 🔎': 'avaliacao', 'Check-in Diário 📝': 'sessao', 'Painel Analítico 📊': 'painel'}[menu]
    return REGIOES[regiao_valida(regiao)][tipo]
