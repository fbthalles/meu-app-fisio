"""Laudos autônomos, responsivos e imprimíveis; todo texto clínico é escapado."""
from html import escape
from . import clinical as c
from .mapa import CONTORNO, PONTOS, orientar


def e(value):
    return escape(str(value), quote=True)


def valor(value, unidade=''):
    n = c.numero(value)
    return 'Não medido' if n is None else f'{n:g}{unidade}'


def tabela(headers, rows):
    return '<div class="scroll"><table><thead><tr>' + ''.join(f'<th>{e(h)}</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{e(v)}</td>' for v in row) + '</tr>' for row in rows) + '</tbody></table></div>'


def mapa_dor_svg(mapa):
    # Esquema de localização, sem inferência diagnóstica. Números remetem à legenda.
    panes = []
    for lado in ['Direito', 'Esquerdo']:
        pontos = orientar(PONTOS, lado)
        contorno = ' '.join(f'{x},{y}' for x,y in orientar(CONTORNO, lado))
        zonas = (mapa or {}).get(lado, [])
        marks = ''.join(f'<circle cx="{x}" cy="{y}" r="10" fill="{"#d97706" if z in zonas else "#dce7eb"}"/><text x="{x}" y="{y+4}" text-anchor="middle" font-size="11" fill="{"white" if z in zonas else "#294955"}">{i+1}</text>' for i, (z, (x, y)) in enumerate(zip(c.ZONAS, pontos)))
        panes.append(f'<div><svg viewBox="0 0 230 250" role="img" aria-label="Mapa esquemático de dor — {lado}" style="width:100%;max-height:230px"><polygon points="{contorno}" fill="#f0f6f7" stroke="#0e4255" stroke-width="3"/>{marks}<text x="115" y="25" text-anchor="middle" fill="#0e4255" font-size="16">{lado}</text></svg><p>{e(", ".join(zonas) or "Nenhuma zona assinalada")}</p></div>')
    return '<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">' + ''.join(panes) + '</div><p style="font-size:12px;color:#526670">Esquema de localização: ' + e(' · '.join(f'{i+1} {z}' for i, z in enumerate(c.ZONAS))) + '</p>'


def grafico(historico, campo, titulo, minimo, maximo):
    cor = {'Dor': '#d34740', 'Tolerancia': '#258e9b', 'Percepcao_Funcao': '#103e55', 'GROC': '#246ec6'}.get(campo, '#258e9b')
    w, h, pad = 620, 190, 35
    pontos, trechos, labels = [], [], []
    for i, registro in enumerate(historico):
        n = c.numero(c.tolerancia(registro.get('Gestos')) if campo == 'Tolerancia' else registro.get(campo), minimo, maximo)
        x = pad + (w-2*pad)*i/max(1, len(historico)-1)
        if n is None:
            if pontos:
                trechos.append(pontos)
                pontos = []
            continue
        y = h-pad-(h-2*pad)*(n-minimo)/(maximo-minimo)
        pontos.append((x, y, n, registro.get('Data', '')))
    if pontos:
        trechos.append(pontos)
    for trecho in trechos:
        labels.append(f'<polyline fill="none" stroke="{cor}" stroke-width="3" points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y, _, _ in trecho) + '"/>')
        for x, y, n, data in trecho:
            labels.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{cor}"><title>{e(data)}: {n:g}</title></circle>')
    if not trechos:
        return f'<h3>{e(titulo)}</h3><p>Sem medidas disponíveis.</p>'
    datas = f'{historico[0]["Data"]} → {historico[-1]["Data"]}'
    return f'<h3>{e(titulo)}</h3><svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(titulo)}" style="width:100%"><path d="M{pad} {pad} V{h-pad} H{w-pad}" fill="none" stroke="#cbd5e1"/><text x="0" y="{pad+5}" font-size="13">{maximo}</text><text x="0" y="{h-pad}" font-size="13">{minimo}</text>{"".join(labels)}<text x="{pad}" y="{h-5}" font-size="12" fill="#526670">{e(datas)}</text></svg>'


ROTULOS = {
    'QP': 'Queixa principal', 'HMA': 'História da condição', 'Diagnostico': 'Diagnóstico',
    'Restricoes': 'Restrições vigentes', 'Testes_Carga': 'Testes em carga autorizados',
    'Orientacoes': 'Orientações', 'Dor': 'Dor (0–10)', 'Dor_24h': 'Pior dor em 24 horas (0–10)',
    'Percepcao_Funcao': 'Função percebida (%)', 'Meta_Pct': 'Proximidade da meta (%)',
    'Confianca': 'Confiança (0–10)', 'Inspecao': 'Inspeção', 'ADM': 'Amplitude de movimento (°)',
    'Edema': 'Edema (cm)', 'Lunge': 'Joelho à parede (cm)', 'Perimetria': 'Perimetria (cm)',
    'Forca_Manual': 'Força manual (0–5)', 'Resistencia': 'Resistência (repetições)',
    'Equilibrio': 'Equilíbrio (apoio em segundos; alcances em cm)', 'Saltos': 'Saltos (segundos)',
    'Testes_Especiais': 'Testes especiais', 'Questionarios': 'Questionários',
    'Observacoes': 'Observações', 'Condicoes': 'Condições', 'Versao': 'Versão / idioma',
    'Protocolo_ADM': 'Protocolo da mobilidade', 'Protocolo_Dinamometria': 'Protocolo da dinamometria',
    'Protocolo_Perimetria': 'Protocolo da perimetria', 'Protocolo_Equilibrio': 'Protocolo do equilíbrio',
    'Protocolo_Resistencia': 'Protocolo da resistência', 'Protocolo_Medidas': 'Protocolo das medidas',
    'Notas_Funcionais': 'Observações funcionais', 'Notas_ADM': 'Observações da mobilidade',
    'Notas_Forca': 'Observações da força', 'Triagem_Ottawa': 'Triagem pelas regras de Ottawa',
    'Resposta_24h': 'Resposta nas últimas 24 horas', 'Dinamometria_Unidade': 'Unidade da dinamometria',
}


def detalhes(dados):
    if isinstance(dados, dict):
        if dados and all(isinstance(v, dict) and ('Direito' in v or 'Esquerdo' in v) for v in dados.values()):
            return tabela(['Medida / teste', 'Direito', 'Esquerdo', 'Observações'],
                          [[k, v.get('Direito', 'Não medido'), v.get('Esquerdo', 'Não medido'), v.get('Observacoes', '')] for k, v in dados.items()])
        return '<dl>' + ''.join(f'<dt>{e(ROTULOS.get(k, str(k).replace("_", " ")))}</dt><dd>{detalhes(v)}</dd>' for k, v in dados.items() if v is not None and v != '' and v != [] and v != {}) + '</dl>'
    if isinstance(dados, list):
        return e(' · '.join(map(str, dados)))
    if isinstance(dados, bool):
        return 'Sim' if dados else 'Não'
    return e(dados) if dados is not None else 'Não medido'


def relogios_adm(atual):
    """Escala do formulário. O marcador indica graus medidos, sem meta presumida."""
    from math import pi, cos, sin
    blocos = []
    for movimento in c.MOVIMENTOS[:2]:
        medidas = (atual.get('ADM') or {}).get(movimento, {})
        minimo = -30 if movimento == 'Dorsiflexão' else 0
        arcos = []
        for lado, raio, cor in [('Direito', 79, '#103e55'), ('Esquerdo', 62, '#2e8b9a')]:
            arco = f'M{110-raio} 94 A{raio} {raio} 0 0 1 {110+raio} 94'
            arcos.append(f'<path d="{arco}" stroke="#dae6e9" stroke-width="9" fill="none"/>')
            n = c.numero(medidas.get(lado), minimo, 100)
            if n is not None:
                fracao = (n-minimo)/(100-minimo)
                x, y = 110-raio*cos(fracao*pi), 94-raio*sin(fracao*pi)
                arcos.append(f'<path d="{arco}" stroke="{cor}" stroke-width="9" fill="none" pathLength="100" stroke-dasharray="{fracao*100} 100"/><circle cx="{x}" cy="{y}" r="6" fill="{cor}" stroke="white"/>')
        blocos.append(f'<div class="metric" style="background:#f0f6f7;border-radius:14px;padding:12px;text-align:center"><h3 style="font-size:15px;margin:0">{e(movimento)}</h3>'
                      f'<svg viewBox="0 0 220 117" style="width:100%;max-height:158px" aria-hidden="true">{"".join(arcos)}<text x="18" y="112" font-size="12">{minimo}°</text><text x="175" y="112" font-size="12">100°</text></svg>'
                      f'<div style="color:#103e55"><strong>D: {e(valor(medidas.get("Direito"), "°"))}</strong></div>'
                      f'<div style="color:#247583"><strong>E: {e(valor(medidas.get("Esquerdo"), "°"))}</strong></div></div>')
    return '<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px">' + ''.join(blocos) + '</div><p style="font-size:13px">D · Direito (arco externo)　E · Esquerdo (interno). A escala mostra os limites de registro em graus, sem indicar meta de recuperação.</p>'


def gerar_laudo(paciente, avaliacao, historico, conclusao=''):
    atual = historico[-1] if historico else avaliacao
    escopo = 'Evolução até ' + str(atual.get('Data', '')) if historico else 'Avaliação de ' + str(avaliacao.get('Data', ''))
    partes = [f'<header><b>GENUA</b><h1>Tornozelo e pé</h1><p>{e(paciente)} · {e(escopo)}</p><p>{e(atual.get("Tratamento", ""))} · {e(atual.get("Lado", ""))} · {e(atual.get("Perfil", ""))}</p></header>']
    partes.append('<section><h2>Objetivo e medidas atuais</h2><p>' + e(avaliacao.get('Objetivo') or 'Objetivo não informado') + '</p><div class="grid">' + ''.join(f'<div class="metric"><span>{e(nome)}</span><strong>{e(valor(atual.get(campo), unidade))}</strong></div>' for campo, nome, unidade in [('Dor', 'Dor atual', '/10'), ('Percepcao_Funcao', 'Função percebida', '%'), ('GROC', 'GROC (−7 a +7)', '')]) + '</div><p>Função percebida, meta pessoal e GROC são medidas distintas; não compõem um escore único.</p></section>')
    partes.append('<p class="fonte-medidas">Fonte das medidas atuais: ' + ('sessão' if historico else 'avaliação') + ' de ' + e(atual.get('Data', 'não informada')) + '. A dinamometria e os demais testes usam a avaliação de referência, identificada abaixo.</p>')
    # Mesma área visual e escala numérica explícita, sem percentuais de normalidade.
    partes.append('<section><h2>Amplitude de movimento — medida nesta data</h2>' + relogios_adm(atual) + '</section>')
    if historico:
        partes.append('<section><h2>Evolução</h2><div class="grid two curvas">')
        for campo, titulo, minimo, maximo in [('Dor', 'Dor atual (0–10)', 0, 10), ('Tolerancia', 'Tolerância nos gestos (%)', 0, 100), ('Percepcao_Funcao', 'Função percebida (%)', 0, 100), ('GROC', 'GROC — mudança desde o início (−7 a +7)', -7, 7)]:
            partes.append('<div class="curva">' + grafico(historico, campo, titulo, minimo, maximo) + '</div>')
        partes.append('</div><p>Lacunas representam medidas ausentes. Pontos representam registros em sequência, sem intervalo temporal proporcional.</p></section><section><h2>Relacional funcional</h2>')
        partes.append('<p>Tolerância nos gestos: <b>' + e(c.percentual_formatado(c.tolerancia(atual.get('Gestos')))) + '</b>. Média de (10 − dor) × 10; incapaz = zero, não testado/não liberado excluído. Não representa recuperação global.</p>')
        for gesto in sorted({nome for s in historico for nome in (s.get('Gestos') or {})}):
            linhas = []
            for s in historico:
                g = (s.get('Gestos') or {}).get(gesto, {})
                linhas.append([s['Data'], g.get('Estado', 'Não testado'), valor(g.get('Dor'), '/10') if g.get('Estado') == 'Realizado' else '—', valor(g.get('Capacidade')), g.get('Unidade', '—'), g.get('Condicoes', '')])
            partes.append('<h3>' + e(gesto) + '</h3>' + tabela(['Data', 'Execução', 'Dor', 'Quantidade', 'Unidade', 'Condições'], linhas))
        partes.append('</section>')
    partes.append('<section><h2>Dinamometria</h2><p>Fonte: avaliação de ' + e(avaliacao.get('Data', 'não disponível')) + '. ' + e(avaliacao.get('Protocolo_Dinamometria') or 'Protocolo não informado') + '</p>')
    linhas = []
    for movimento, med in (avaliacao.get('Dinamometria') or {}).items():
        unidade = ' ' + avaliacao.get('Dinamometria_Unidade', '')
        linhas.append([movimento, valor(med.get('Direito'), unidade), valor(med.get('Esquerdo'), unidade), valor(c.simetria(med.get('Direito'), med.get('Esquerdo'), avaliacao.get('Lado')), '%')])
    partes.append(tabela(['Movimento', 'Direito', 'Esquerdo', 'LSI'], linhas) if linhas else '<p>Sem dinamometria registrada nesta avaliação.</p>')
    partes.append('<p>LSI = acometido ÷ referência × 100. Lesão bilateral, medida ausente ou referência zero impedem o cálculo. Simetria isolada não comprova força suficiente ou prontidão.</p></section>')
    partes.append('<section><h2>Avaliação de referência — ' + e(avaliacao.get('Data', 'não disponível')) + '</h2>' + mapa_dor_svg(avaliacao.get('Mapa_Dor')))
    ignorar = {'Paciente', 'Membro', 'Episodio_ID', 'Schema_Version', 'Profissional_ID', 'Arquivado', 'Avaliacao_ID', 'Dinamometria', 'Mapa_Dor'}
    partes.append(detalhes({k: v for k, v in avaliacao.items() if k not in ignorar and not k.startswith('_')}) + '</section>')
    if historico:
        partes.append('<section><h2>Registro da sessão selecionada</h2>' + detalhes({k: v for k, v in atual.items() if k not in ignorar and not k.startswith('_')}) + '</section>')
        partes.append('<section><h2>Síntese descritiva</h2>' + ''.join('<p>' + e(t) + '</p>' for t in c.resumo_clinico(avaliacao, historico)) + '</section>')
    partes.append('<section><h2>Conclusão do fisioterapeuta</h2><p class="preserve">' + e(conclusao or 'Não informada.') + '</p></section>')
    partes.append('<footer><p>Relatório de medidas registradas. Não gera diagnóstico, prescrição ou liberação automática.</p><p>' + ' · '.join(f'<a href="{e(url)}">{e(nome)}</a>' for nome, url in c.FONTES) + '</p></footer>')
    css = '''*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}body{margin:0;background:#eef4f5;color:#233943;font:15px/1.55 system-ui,sans-serif}main{max-width:1000px;margin:24px auto;padding:16px}.action-bar{display:flex;justify-content:space-between;align-items:center;gap:12px;background:white;border:1px solid #dce7eb;border-radius:12px;padding:10px 16px;margin-bottom:14px;font-size:13px;color:#526670}.btn-print{background:linear-gradient(135deg,#0e4255 0%,#258e9b 100%);color:white;border:none;padding:9px 18px;border-radius:99px;font-weight:700;font-size:13px;cursor:pointer;white-space:nowrap}header{background:#0e4255;color:white;padding:30px;border-radius:18px}h1{margin:4px 0;font-size:30px}h2{font-size:19px;color:#0e4255}h3{font-size:15px}section{background:white;border:1px solid #dce7eb;border-radius:14px;padding:24px;margin:18px 0;break-inside:auto}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.two{grid-template-columns:repeat(2,minmax(0,1fr))}.curva{break-inside:avoid;min-width:0}.metric{padding:18px;border-radius:12px;background:#f0f6f7}.metric strong{display:block;font-size:24px;color:#0e4255}p,dd,td{overflow-wrap:anywhere}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px;border-bottom:1px solid #dce7eb;font-size:13px}th{background:#f0f6f7}dl{margin:0}dt{font-weight:650;color:#0e4255;margin-top:12px}dd{margin:3px 0 10px 12px}dd dl{border-left:2px solid #dce7eb;padding-left:12px}footer{font-size:12px;color:#526670}a{color:#137b8c}.preserve{white-space:pre-wrap}@page{size:A4 portrait;margin:12mm 12mm 14mm 12mm}@media(max-width:560px){main{margin:0;padding:10px}.action-bar{flex-direction:column;align-items:stretch}section{padding:16px}.grid{grid-template-columns:1fr}.two{grid-template-columns:1fr 1fr}.curvas{grid-template-columns:1fr}.metric{padding:10px}.metric strong{font-size:19px}}@media print{.no-print{display:none!important}body{background:white;font-size:11pt}main{max-width:none;padding:0;margin:0}header{background:#0e4255;color:white;padding:18px 22px;border-radius:12px;break-inside:avoid}section{padding:12px 14px;margin:12px 0;border-radius:10px}h2,h3{break-after:avoid;page-break-after:avoid}tr,.metric,svg,footer{break-inside:avoid;page-break-inside:avoid}.scroll{overflow:visible}thead{display:table-header-group}footer{font-size:9pt}}'''
    barra_print = '<div class="action-bar no-print"><span>💡 Configuração recomendada: papel <strong>A4</strong> · ative <strong>Gráficos de fundo</strong> para manter as cores GENUA.</span><button type="button" class="btn-print" onclick="window.print()">🖨️ Imprimir / Salvar PDF</button></div>'
    return '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>GENUA — Tornozelo e pé</title><style>' + css + '</style></head><body><main>' + barra_print + ''.join(partes) + '</main></body></html>'
