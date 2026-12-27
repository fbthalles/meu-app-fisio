"""Seção Análise clínica. Usa o histórico já limitado pelo painel."""
from html import escape
import streamlit as st
from config import secao
from . import clinical as c
from .acompanhamento import blocos, comparar_forca, comparar_gesto, pontos_revisao, resumo_gesto, valor, variacoes


def _data(registro):
    return c.data_registro(registro.get('Data')).strftime('%d/%m/%Y') if registro else 'sem registro'


def _checklist(av, atual):
    itens = blocos(av, atual)
    completos = sum(i['estado'] == 'Registrado' for i in itens)
    parciais = sum(i['estado'] == 'Parcial' for i in itens)
    secao('🚦 Checklist de acompanhamento', 'O preenchimento indica quais medidas estão disponíveis. A decisão de alta cabe ao profissional.')
    st.progress(completos / len(itens), text=f'{completos} de {len(itens)} blocos registrados · {parciais} parciais · {len(itens)-completos-parciais} pendentes')
    cartoes = []
    for item in itens:
        status = item['estado']
        icone, cor = {'Registrado': ('✓', '#14745e'), 'Parcial': ('◐', '#99601a'), 'Pendente': ('○', '#576c77')}[status]
        valores = ''.join(f'<div><span>{escape(k)}</span><b>{escape(v)}</b></div>' for k,v in item['campos'])
        origem = item['fonte']
        data = _data(atual if origem == 'Sessão' else av)
        cartoes.append(f'<article style="--estado:{cor}"><header>{escape(item["titulo"])}</header>'
                       f'{valores}<footer>{origem} · {data}<strong>{icone} {status}</strong></footer></article>')
    st.html('<div class="pe-checklist">' + ''.join(cartoes) + '</div>')
    st.caption('D · Direito　 E · Esquerdo　 — · Sem medida. Cada bloco considera os campos exibidos.')


def _comparar_sessoes(historico):
    secao('🧠 Evolução desde o início', f'{len(historico)} sessões até {_data(historico[-1])} · A comparação usa somente os registros deste tratamento.')
    atual = historico[-1]
    if len(historico) == 1:
        st.info('Primeira sessão registrada. A partir do próximo check-in, aqui você verá as mudanças entre as sessões.')
    else:
        linhas = []
        for nome, unidade, inicio, anterior, fim in variacoes(historico):
            if inicio is None and anterior is None and fim is None:
                continue
            mudanca = '—'
            if inicio is not None and fim is not None:
                delta = fim - inicio
                mudanca = ('+' if delta > 0 else '') + valor(round(delta, 2), ' p.p.' if unidade == '%' else unidade)
            linhas.append(dict(Medida=nome, **{'Inicial': valor(inicio, unidade), 'Anterior': valor(anterior, unidade),
                               'Selecionada': valor(fim, unidade), 'Variação desde o início': mudanca}))
        if linhas:
            st.dataframe(linhas, width='stretch', hide_index=True)
            st.caption(f'Inicial · {_data(historico[0])}　 Anterior · {_data(historico[-2])}　 p.p. · pontos percentuais')
        else:
            st.caption('Sem medidas para comparar nas sessões indicadas.')
    groc = c.numero(atual.get('GROC'), -7, 7)
    pass_atual = atual.get('PASS') or 'Não informado'
    st.write(f"Mudança percebida (GROC) · {format(groc, '+g') if groc is not None else '—'}　 Satisfação (PASS) · {pass_atual}")


def _tarefa(av, historico):
    secao('🏃 Dor e capacidade no mesmo gesto', av.get('Objetivo') or 'Objetivo não registrado')
    nomes = list(dict.fromkeys(n for s in reversed(historico) for n in (s.get('Gestos') or {})))
    if not nomes:
        st.caption('Sem gestos registrados até esta sessão.')
        return
    nome = st.selectbox('Gesto para comparar', nomes, key='pe_gesto_analise')
    antes, resumo = comparar_gesto(historico, nome)
    atual = (historico[-1].get('Gestos') or {}).get(nome)
    a, b = st.columns(2)
    for coluna, titulo, gesto in [(a, f'Primeira execução · S{antes[0]}' if antes else 'Sem execução anterior', antes[1] if antes else None),
                                  (b, f'Sessão selecionada · S{len(historico)}', atual)]:
        with coluna:
            st.html(f'<div class="pe-contexto"><small>{escape(titulo)}</small><strong>{escape(resumo_gesto(gesto))}</strong>'
                    f'{escape((gesto or {}).get("Condicoes") or "")}</div>')
    st.info(resumo)


def render_analise(av, historico, perfil, avaliacoes):
    atual = historico[-1]
    with st.container(border=True, key='ficha_pe_checklist'):
        _checklist(av, atual)
    with st.container(border=True, key='ficha_insights_tornozelo'):
        _comparar_sessoes(historico)
        inicial, forca, aviso = comparar_forca(avaliacoes, av)
        if forca:
            st.divider()
            periodo = f'Inicial · {_data(inicial)}　 ' if inicial else ''
            secao('💪 Força e simetria nas avaliações', periodo + 'Referência · ' + _data(av))
            if aviso:
                st.caption(aviso)
            st.dataframe(forca, width='stretch', hide_index=True)
            st.caption('A simetria (LSI) compara a força do lado acometido com a do outro lado. Sem os dois lados ou com referência zero, o índice fica indisponível.')
        st.divider()
        _tarefa(av, historico)
    with st.container(border=True, key='ficha_pe_revisao'):
        secao('🔬 Sinais para revisão clínica', 'Compare os achados com a resposta à carga e as condições de execução.')
        notas = pontos_revisao(av, historico)
        if notas:
            for nota in notas:
                st.write('• ' + nota)
        else:
            st.caption('Sem observações adicionais a partir dos campos disponíveis.')
        restr = c.restricoes_efetivas(av, atual)
        st.write(f"**Carga informada** · {restr.get('Carga') or 'Não informada'}")
        for rotulo, texto in [('Orientações em vigor', restr.get('Orientacoes')),
                              ('Resposta em 24h', atual.get('Resposta_24h')), ('Conduta registrada', atual.get('Conduta'))]:
            if texto:
                st.html(f'<div class="pe-contexto"><small>{rotulo}</small>{escape(str(texto))}</div>')
        if perfil in ('Entorse lateral', 'Instabilidade recorrente'):
            with st.expander('📋 Retorno ao esporte · Domínios PAASS'):
                st.caption('O PAASS foi proposto para entorse lateral aguda. Estes registros são parciais e não definem prontidão para voltar ao esporte.')
                for dominio, presente in c.dominios_paass(av, atual).items():
                    st.write(f"{'🔹 Há registros' if presente else '○ Dados insuficientes'} · {dominio}")
        with st.expander('📚 Referências clínicas'):
            for nome, url in c.FONTES:
                st.markdown(f'[{nome}]({url})')
