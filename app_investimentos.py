import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import json
import os

# ============================================================================
# CONFIGURAÇÃO DA PÁGINA STREAMLIT
# ============================================================================
st.set_page_config(
    page_title="Dashboard de Investimentos - Sistema Automático",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================================
# CONFIGURAÇÕES
# ============================================================================
CONFIG = {
    # Email - SUAS CREDENCIAIS
    "EMAIL_CONFIG": {
        "smtp_server": "smtp.gmail.com",
        "smtp_port": 587,
        "sender_email": "angelogab759@gmail.com",
        "sender_password": "qyruwmgeomnawytf",
        "receiver_email": "enduardokeven19@gmail.com"
    },
    
    # Configurações do sistema
    "META_LUCRO_PADRAO": 30,
    "STOP_LOSS_PADRAO": 15,
}

# ============================================================================
# FUNÇÕES DE BANCO DE DADOS (LOCAL - SEM FIREBASE PARA EVITAR ERROS)
# ============================================================================
def carregar_dados():
    """Carrega dados do arquivo local"""
    try:
        if os.path.exists("dados_investimentos.json"):
            with open("dados_investimentos.json", "r") as f:
                dados = json.load(f)
                
                # Verifica se tem a estrutura correta
                if "ativos" not in dados:
                    dados = criar_dados_padrao()
                
                return dados
    except Exception as e:
        st.warning(f"⚠️ Erro ao carregar dados locais: {str(e)[:50]}")
    
    # Se não conseguir, cria dados padrão
    return criar_dados_padrao()

def criar_dados_padrao():
    """Cria estrutura de dados padrão"""
    return {
        "ativos": {
            "MXRF11.SA": {"qtd": 31, "custo_total": 295.74},
            "VALE3.SA": {"qtd": 2, "custo_total": 148.28},
            "WEGE3.SA": {"qtd": 1, "custo_total": 48.16}
        },
        "configuracoes": {
            "meta_lucro": CONFIG["META_LUCRO_PADRAO"],
            "stop_loss": CONFIG["STOP_LOSS_PADRAO"]
        },
        "historico": {},
        "dividendos": {"total": 0, "registros": []},
        "notificacoes": {"ultima_verificacao": None, "alertas_enviados": []}
    }

def salvar_dados(dados):
    """Salva dados no arquivo local"""
    try:
        with open("dados_investimentos.json", "w") as f:
            json.dump(dados, f, indent=4)
        return True
    except Exception as e:
        st.error(f"❌ Erro ao salvar dados: {str(e)[:50]}")
        return False

# ============================================================================
# FUNÇÕES DE NOTIFICAÇÃO
# ============================================================================
def enviar_email_alerta(ticker, lucro_perc, preco_atual, lucro_rs, valor_mercado):
    """Envia email de alerta quando meta é atingida"""
    try:
        config = CONFIG["EMAIL_CONFIG"]
        
        msg = MIMEMultipart()
        msg['From'] = config["sender_email"]
        msg['To'] = config["receiver_email"]
        msg['Subject'] = f"🎯 ALERTA: {ticker} atingiu {lucro_perc:.1f}% de lucro!"
        
        body = f"""
        🚨 ALERTA DE INVESTIMENTO 🚨

        📈 {ticker} - META ATINGIDA!
        🎯 Lucro Alcançado: {lucro_perc:.1f}%
        💰 Preço Atual: R$ {preco_atual:.2f}
        💵 Lucro em R$: R$ {lucro_rs:.2f}
        📊 Valor de Mercado: R$ {valor_mercado:.2f}
        🕒 Data/Hora: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}

        🎯 AÇÃO RECOMENDADA:
        1. VENDER as ações para realizar o lucro
        2. Acessar o Dashboard de Investimentos
        3. Clicar em "REALIZAR GIRO"

        Sistema de Giro de Lucros - Automático
        """
        
        msg.attach(MIMEText(body, 'plain'))
        
        with smtplib.SMTP(config["smtp_server"], config["smtp_port"]) as server:
            server.starttls()
            server.login(config["sender_email"], config["sender_password"])
            server.send_message(msg)
        
        return True
        
    except Exception as e:
        st.error(f"❌ Erro ao enviar email: {str(e)}")
        return False

# ============================================================================
# FUNÇÃO DE VERIFICAÇÃO
# ============================================================================
def verificar_metas():
    """Verifica se alguma meta foi atingida"""
    try:
        dados = st.session_state.dados
        alertas = []
        
        for ticker, info in dados.get("ativos", {}).items():
            if "MXRF" in ticker or "11" in ticker:
                continue
            
            try:
                obj = yf.Ticker(ticker)
                hist = obj.history(period="1d")
                
                if len(hist) > 0 and hist['Open'].iloc[-1] != 0:
                    preco_atual = hist['Close'].iloc[-1]
                    qtd = info.get("qtd", 0)
                    custo_total = info.get("custo_total", 0)
                    
                    if qtd > 0 and custo_total > 0:
                        preco_medio = custo_total / qtd
                        if preco_medio > 0:
                            lucro_perc = ((preco_atual / preco_medio) - 1) * 100
                            lucro_rs = (preco_atual * qtd) - custo_total
                            valor_mercado = preco_atual * qtd
                            
                            meta = dados.get("configuracoes", {}).get("meta_lucro", 30)
                            
                            if lucro_perc >= meta:
                                alertas.append({
                                    "ticker": ticker,
                                    "lucro_perc": lucro_perc,
                                    "preco_atual": preco_atual,
                                    "lucro_rs": lucro_rs,
                                    "valor_mercado": valor_mercado
                                })
            
            except:
                continue
        
        return alertas
        
    except Exception as e:
        st.error(f"Erro na verificação: {str(e)[:50]}")
        return []

# ============================================================================
# FUNÇÕES DO SISTEMA DE GIRO
# ============================================================================
def calcular_giro(ticker, dados_ativo, mesada):
    """Calcula os valores para realizar um giro"""
    try:
        obj = yf.Ticker(ticker)
        hist = obj.history(period="1d")
        if len(hist) == 0:
            return None
            
        preco_atual = hist['Close'].iloc[-1]
        
        qtd = dados_ativo.get("qtd", 0)
        custo_total = dados_ativo.get("custo_total", 0)
        
        if qtd == 0 or preco_atual == 0:
            return None
        
        valor_mercado = preco_atual * qtd
        lucro = valor_mercado - custo_total
        
        lucro_para_mxrf = lucro
        valor_recompra = custo_total + mesada
        
        # MXRF11
        mxrf_obj = yf.Ticker("MXRF11.SA")
        mxrf_hist = mxrf_obj.history(period="1d")
        if len(mxrf_hist) == 0:
            mxrf_price = 10.0
        else:
            mxrf_price = mxrf_hist['Close'].iloc[-1]
        
        if mxrf_price > 0:
            qtd_mxrf_comprar = lucro_para_mxrf / mxrf_price
        else:
            qtd_mxrf_comprar = 0
            
        if preco_atual > 0:
            qtd_recomprar = valor_recompra / preco_atual
        else:
            qtd_recomprar = 0
        
        return {
            "lucro": lucro,
            "valor_mercado": valor_mercado,
            "lucro_para_mxrf": lucro_para_mxrf,
            "qtd_mxrf_comprar": qtd_mxrf_comprar,
            "valor_recompra": valor_recompra,
            "qtd_recomprar": qtd_recomprar,
            "preco_atual": preco_atual,
            "mxrf_price": mxrf_price,
            "qtd_atual": qtd
        }
        
    except Exception as e:
        st.error(f"❌ Erro ao calcular giro: {e}")
        return None

def realizar_giro(ticker, mesada):
    """Executa o giro no banco de dados"""
    try:
        dados = st.session_state.dados
        
        if ticker not in dados.get("ativos", {}):
            st.error(f"❌ Ativo {ticker} não encontrado")
            return False
        
        calculo = calcular_giro(ticker, dados["ativos"][ticker], mesada)
        
        if not calculo:
            st.error("❌ Não foi possível calcular o giro")
            return False
        
        # Atualiza MXRF11
        mxrf_ref = "MXRF11.SA"
        if mxrf_ref in dados["ativos"]:
            dados["ativos"][mxrf_ref]["qtd"] += calculo["qtd_mxrf_comprar"]
            dados["ativos"][mxrf_ref]["custo_total"] += calculo["lucro_para_mxrf"]
        else:
            dados["ativos"][mxrf_ref] = {
                "qtd": calculo["qtd_mxrf_comprar"],
                "custo_total": calculo["lucro_para_mxrf"]
            }
        
        # Reseta a ação
        nova_qtd = dados["ativos"][ticker]["qtd"]
        novo_custo = calculo["preco_atual"] * nova_qtd
        dados["ativos"][ticker]["custo_total"] = novo_custo
        
        # Registra histórico
        historico_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        dados.setdefault("historico", {})
        dados["historico"][historico_id] = {
            "ticker": ticker,
            "data": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "lucro_realizado": calculo["lucro"],
            "mesada_utilizada": mesada,
            "mxrf_adquirido": calculo["qtd_mxrf_comprar"],
            "qtd_recomprada": nova_qtd,
            "novo_custo": novo_custo
        }
        
        if salvar_dados(dados):
            st.session_state.dados = dados
            st.success(f"✅ Giro realizado com sucesso!")
            st.info(f"""
            **Resumo do Giro:**
            - 📈 Lucro: R$ {calculo['lucro']:.2f}
            - 🏦 MXRF11: {calculo['qtd_mxrf_comprar']:.4f} cotas
            - 🔄 {ticker}: {nova_qtd} ações por R$ {novo_custo:.2f}
            - 💰 Mesada: R$ {mesada:.2f}
            """)
            return True
        else:
            st.error("❌ Erro ao salvar")
            return False
            
    except Exception as e:
        st.error(f"❌ Erro ao realizar giro: {e}")
        return False

# ============================================================================
# FUNÇÕES AUXILIARES
# ============================================================================
def get_semaforo_status(ticker, preco_atual, preco_medio, lucro_perc):
    """Retorna o status do semáforo"""
    if "MXRF" in ticker or "11" in ticker:
        return "🔵", "Renda: Destino de lucros"
    
    if preco_atual < preco_medio * 0.98:
        return "🟢", "Oportunidade: Compre mais!"
    elif lucro_perc > 15 and lucro_perc < 25:
        return "🟡", "Atenção: Aguarde a meta"
    elif lucro_perc >= 25:
        return "🟠", "Próximo da meta!"
    else:
        return "⚪", "Em andamento"

def calcular_previsao_dias(ticker, preco_atual, meta_valor):
    """Calcula previsão de dias para atingir a meta"""
    try:
        # Busca histórico de 3 meses para calcular média diária
        obj = yf.Ticker(ticker)
        hist = obj.history(period="3mo")
        
        if len(hist) > 10:  # Pelo menos 10 dias de dados
            # Calcula retorno médio diário
            hist['Retorno'] = hist['Close'].pct_change()
            retorno_medio = hist['Retorno'].mean()
            
            if retorno_medio > 0:
                # Calcula quantos dias faltam
                distancia = meta_valor - preco_atual
                crescimento_diario = preco_atual * retorno_medio
                
                if crescimento_diario > 0:
                    dias_estimados = distancia / crescimento_diario
                    return max(1, int(dias_estimados))
        
        return None
    except:
        return None

def processar_dados_carteira():
    """Processa todos os dados da carteira"""
    dados = st.session_state.dados
    ativos = dados.get("ativos", {})
    
    dados_tabela = []
    patrimonio_total = 0
    investimento_inicial_total = 0
    
    for ticker, info in ativos.items():
        try:
            obj = yf.Ticker(ticker)
            hist = obj.history(period="1d")
            
            if len(hist) > 0:
                preco_atual = hist['Close'].iloc[-1]
                qtd = info.get("qtd", 0)
                custo_total = info.get("custo_total", 0)
                
                if qtd > 0 and custo_total > 0:
                    preco_medio = custo_total / qtd
                    valor_mercado = preco_atual * qtd
                    lucro_rs = valor_mercado - custo_total
                    
                    if preco_medio > 0:
                        lucro_perc = ((preco_atual / preco_medio) - 1) * 100
                    else:
                        lucro_perc = 0
                    
                    patrimonio_total += valor_mercado
                    investimento_inicial_total += custo_total
                    
                    status_emoji, status_text = get_semaforo_status(ticker, preco_atual, preco_medio, lucro_perc)
                    
                    if len(hist) > 0 and hist['Open'].iloc[-1] > 0:
                        variacao_dia = ((preco_atual / hist['Open'].iloc[-1]) - 1) * 100
                    else:
                        variacao_dia = 0
                    
                    dados_tabela.append({
                        "Ticker": ticker,
                        "Qtd": qtd,
                        "Preço Médio": preco_medio,
                        "Preço Atual": preco_atual,
                        "Var. Dia (%)": variacao_dia,
                        "Lucro (R$)": lucro_rs,
                        "Lucro (%)": lucro_perc,
                        "Total Mercado": valor_mercado,
                        "Status": status_emoji,
                        "Status Texto": status_text,
                        "Peso": 0
                    })
                    
        except Exception as e:
            continue
    
    for item in dados_tabela:
        if patrimonio_total > 0:
            item["Peso"] = (item["Total Mercado"] / patrimonio_total) * 100
    
    df = pd.DataFrame(dados_tabela) if dados_tabela else pd.DataFrame()
    
    return df, patrimonio_total, investimento_inicial_total

# ============================================================================
# INTERFACE STREAMLIT
# ============================================================================

# Inicializa dados
if 'dados' not in st.session_state:
    st.session_state.dados = carregar_dados()
    st.session_state.mesada = 30.0

# Título principal
st.title("📈 Dashboard de Investimentos - Sistema Automático")
st.markdown("---")

# Sidebar
with st.sidebar:
    st.title("🎮 Painel de Controle")
    
    # Verificação manual
    if st.button("🔍 Verificar Metas Agora"):
        with st.spinner("Verificando..."):
            alertas = verificar_metas()
            if alertas:
                st.success("🎯 Metas encontradas!")
                for alerta in alertas:
                    st.error(f"{alerta['ticker']}: {alerta['lucro_perc']:.1f}% de lucro!")
                    
                    # Envia email
                    if st.button(f"📧 Enviar alerta para {alerta['ticker']}", key=f"email_{alerta['ticker']}_{datetime.now().timestamp()}"):
                        if enviar_email_alerta(
                            alerta['ticker'],
                            alerta['lucro_perc'],
                            alerta['preco_atual'],
                            alerta['lucro_rs'],
                            alerta['valor_mercado']
                        ):
                            st.success("✅ Email enviado!")
                            st.rerun()
            else:
                st.info("Nenhuma meta atingida ainda.")
    
    st.markdown("---")
    
    # Mesada
    st.subheader("💰 Mesada do Mês")
    mesada = st.number_input("Valor disponível (R$)", 
                           min_value=0.0, 
                           value=st.session_state.mesada, 
                           step=5.0,
                           key="mesada_input")
    st.session_state.mesada = mesada
    
    st.markdown("---")
    
    # Novo aporte
    st.subheader("📥 Novo Aporte")
    with st.form("novo_aporte"):
        ativos = list(st.session_state.dados.get("ativos", {}).keys()) + ["NOVO ATIVO"]
        t_input = st.selectbox("Ativo", ativos, key="select_ativo")
        
        if t_input == "NOVO ATIVO":
            novo_ticker = st.text_input("Novo ticker:", key="novo_ticker")
            if novo_ticker:
                t_input = novo_ticker
        
        q_input = st.number_input("Quantidade", min_value=1, value=1, key="qtd_input")
        c_input = st.number_input("Custo (R$)", min_value=0.0, value=0.0, key="custo_input")
        
        if st.form_submit_button("💾 Registrar"):
            if t_input and t_input != "NOVO ATIVO":
                if t_input not in st.session_state.dados["ativos"]:
                    st.session_state.dados["ativos"][t_input] = {"qtd": 0, "custo_total": 0}
                
                st.session_state.dados["ativos"][t_input]["qtd"] += q_input
                st.session_state.dados["ativos"][t_input]["custo_total"] += c_input
                
                if salvar_dados(st.session_state.dados):
                    st.success("✅ Aporte registrado!")
                    st.rerun()

# ============================================================================
# CONTEÚDO PRINCIPAL
# ============================================================================

# Processa dados
df, patrimonio_total, investimento_inicial_total = processar_dados_carteira()

# Métricas
st.subheader("📊 Visão Geral da Carteira")
col1, col2, col3, col4 = st.columns(4)

lucro_total = patrimonio_total - investimento_inicial_total
lucro_perc_total = ((patrimonio_total / investimento_inicial_total) - 1) * 100 if investimento_inicial_total > 0 else 0

with col1:
    st.metric("💰 Patrimônio Total", f"R$ {patrimonio_total:,.2f}", f"{lucro_perc_total:.1f}%")

with col2:
    st.metric("💵 Total Investido", f"R$ {investimento_inicial_total:,.2f}")

with col3:
    st.metric("🎯 Lucro Total", f"R$ {lucro_total:,.2f}", f"{lucro_perc_total:.1f}%")

with col4:
    total_div = st.session_state.dados.get("dividendos", {}).get("total", 0)
    st.metric("💸 Dividendos", f"R$ {total_div:,.2f}")

st.markdown("---")

# ============================================================================
# MISSÕES EM ANDAMENTO (Gráficos restaurados!)
# ============================================================================
st.subheader("🎯 Missões em Andamento")

# Filtra apenas ações (não FIIs)
acoes_meta = [t for t in st.session_state.dados.get("ativos", {}).keys() 
              if "MXRF" not in t and "11" not in t]

for ticker in acoes_meta:
    if ticker in st.session_state.dados["ativos"]:
        col_miss1, col_miss2 = st.columns([3, 1])
        
        with col_miss1:
            try:
                obj = yf.Ticker(ticker)
                hist = obj.history(period="3mo")
                
                if len(hist) > 0:
                    preco_atual = hist['Close'].iloc[-1]
                    info = st.session_state.dados["ativos"][ticker]
                    
                    qtd = info.get("qtd", 0)
                    custo_total = info.get("custo_total", 0)
                    
                    if qtd > 0 and custo_total > 0:
                        preco_medio = custo_total / qtd
                        lucro_perc = ((preco_atual / preco_medio) - 1) * 100 if preco_medio > 0 else 0
                        
                        meta = st.session_state.dados.get("configuracoes", {}).get("meta_lucro", 30)
                        stop_loss = st.session_state.dados.get("configuracoes", {}).get("stop_loss", 15)
                        
                        meta_valor = preco_medio * (1 + meta/100)
                        stop_valor = preco_medio * (1 - stop_loss/100)
                        
                        # Cria o gráfico
                        fig = go.Figure()
                        
                        # Linha do preço
                        fig.add_trace(go.Scatter(
                            x=hist.index, 
                            y=hist['Close'], 
                            name="Preço",
                            line=dict(color='blue', width=2),
                            fill='tozeroy',
                            fillcolor='rgba(0, 100, 255, 0.1)'
                        ))
                        
                        # Linha do preço médio
                        fig.add_hline(
                            y=preco_medio, 
                            line_dash="dot", 
                            line_color="orange",
                            annotation_text=f"Preço Médio: R$ {preco_medio:.2f}",
                            annotation_position="bottom right"
                        )
                        
                        # Linha da meta
                        fig.add_hline(
                            y=meta_valor, 
                            line_dash="dash", 
                            line_color="green",
                            annotation_text=f"Meta {meta}%: R$ {meta_valor:.2f}",
                            annotation_position="top right"
                        )
                        
                        # Linha do stop loss
                        fig.add_hline(
                            y=stop_valor, 
                            line_dash="dash", 
                            line_color="red",
                            annotation_text=f"Stop Loss: R$ {stop_valor:.2f}",
                            annotation_position="bottom right"
                        )
                        
                        # Ponto do preço atual
                        fig.add_trace(go.Scatter(
                            x=[hist.index[-1]],
                            y=[preco_atual],
                            mode='markers',
                            marker=dict(size=12, color='red'),
                            name="Preço Atual"
                        ))
                        
                        fig.update_layout(
                            height=350,
                            title=f"{ticker} - Evolução do Preço (Últimos 3 meses)",
                            xaxis_title="Data",
                            yaxis_title="Preço (R$)",
                            showlegend=True,
                            hovermode='x unified',
                            margin=dict(l=0, r=0, t=50, b=0)
                        )
                        
                        st.plotly_chart(fig, width='stretch')
                        
            except Exception as e:
                st.warning(f"Erro ao carregar gráfico de {ticker}: {str(e)[:50]}")
        
        with col_miss2:
            try:
                if 'preco_atual' in locals() and 'preco_medio' in locals() and preco_medio > 0:
                    # Calcula valores
                    lucro_rs = (preco_atual * qtd) - custo_total
                    valor_mercado = preco_atual * qtd
                    
                    st.metric(f"Preço Atual", f"R$ {preco_atual:.2f}")
                    st.metric(f"Lucro", f"{lucro_perc:.1f}%", f"R$ {lucro_rs:.2f}")
                    
                    # Barra de progresso
                    progresso = min(lucro_perc / meta, 1.0)
                    st.progress(progresso)
                    st.caption(f"Progresso: {lucro_perc:.1f}% / {meta}%")
                    
                    # Status
                    if lucro_perc >= meta:
                        st.error("🎯 **META ATINGIDA!**")
                        st.info(f"**Giro disponível:** R$ {lucro_rs:.2f}")
                    elif preco_atual <= stop_valor:
                        st.error("🆘 **STOP LOSS ATINGIDO!**")
                    elif lucro_perc >= meta * 0.8:
                        st.warning("⚠️ **Próximo da meta!**")
                    else:
                        st.info("📈 **Em andamento**")
                    
                    # Previsão de dias (calculada aqui)
                    dias_estimados = calcular_previsao_dias(ticker, preco_atual, meta_valor)
                    if dias_estimados:
                        st.info(f"⏱️ **Previsão:** {dias_estimados} dias para meta")
                    else:
                        st.info("⏱️ **Previsão:** Calculando...")
                    
                    # Distância até a meta
                    distancia_rs = meta_valor - preco_atual
                    if distancia_rs > 0:
                        st.caption(f"Faltam: R$ {distancia_rs:.2f}")
                    else:
                        st.caption("✅ Meta superada!")
                        
            except:
                st.warning("Dados insuficientes")

st.markdown("---")

# ============================================================================
# SIMULADOR DE GIRO
# ============================================================================
st.subheader("🔄 Simulador de Giro")

col_sim1, col_sim2 = st.columns([3, 1])

with col_sim1:
    if acoes_meta:
        ticker_giro = st.selectbox("Selecione o ativo para giro:", acoes_meta, key="giro_select")
        
        if ticker_giro:
            info = st.session_state.dados["ativos"][ticker_giro]
            calculo = calcular_giro(ticker_giro, info, st.session_state.mesada)
            
            if calculo:
                st.info(f"""
                **📈 Situação Atual de {ticker_giro}:**
                - Quantidade: {info['qtd']} ações
                - Preço Médio: R$ {info['custo_total']/info['qtd']:.2f}
                - Preço Atual: R$ {calculo['preco_atual']:.2f}
                - Lucro: R$ {calculo['lucro']:.2f} ({(calculo['lucro']/info['custo_total']*100):.1f}%)
                - Valor de mercado: R$ {calculo['valor_mercado']:.2f}
                
                **🔄 Após o Giro:**
                - Lucro para MXRF11: R$ {calculo['lucro_para_mxrf']:.2f}
                - Compre: {calculo['qtd_mxrf_comprar']:.4f} cotas de MXRF11
                - Mesada utilizada: R$ {st.session_state.mesada:.2f}
                """)
            else:
                st.warning("Não foi possível calcular o giro para este ativo.")
    else:
        st.info("Nenhuma ação disponível para giro.")

with col_sim2:
    st.metric("Mesada Disponível", f"R$ {st.session_state.mesada:.2f}")
    
    if st.button("🎯 REALIZAR GIRO", type="primary", key="btn_giro"):
        if realizar_giro(ticker_giro, st.session_state.mesada):
            st.rerun()

st.markdown("---")

# ============================================================================
# TABELA DE INVESTIMENTOS
# ============================================================================
st.subheader("📋 Carteira de Investimentos")

if not df.empty:
    df_display = df.copy()
    df_display['Peso'] = df_display['Peso'].apply(lambda x: f"{x:.1f}%")
    
    def color_lucro(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return 'color: green; font-weight: bold;'
            elif val < 0:
                return 'color: red;'
        return 'color: gray;'
    
    styled_df = df_display.style.format({
        "Preço Médio": "R$ {:.2f}",
        "Preço Atual": "R$ {:.2f}",
        "Var. Dia (%)": "{:.2f}%",
        "Lucro (R$)": "R$ {:.2f}",
        "Lucro (%)": "{:.1f}%",
        "Total Mercado": "R$ {:.2f}"
    }).map(color_lucro, subset=['Lucro (R$)', 'Lucro (%)', 'Var. Dia (%)'])
    
    st.dataframe(styled_df, width='stretch', height=400)
else:
    st.warning("Nenhum ativo encontrado na carteira.")

st.markdown("---")

# ============================================================================
# GRÁFICOS DE ANÁLISE
# ============================================================================
st.subheader("📊 Análise Visual")

col_graf1, col_graf2 = st.columns(2)

with col_graf1:
    if not df.empty:
        fig_pizza = px.pie(df, values='Total Mercado', names='Ticker', 
                          title="Distribuição da Carteira",
                          hole=0.3)
        st.plotly_chart(fig_pizza, width='stretch')

with col_graf2:
    if not df.empty:
        df_lucro = df.copy()
        df_lucro = df_lucro.sort_values('Lucro (%)', ascending=True)
        
        fig_barras = px.bar(df_lucro, x='Lucro (%)', y='Ticker',
                           orientation='h', title="Lucro por Ativo (%)",
                           color='Lucro (%)', color_continuous_scale='RdYlGn')
        st.plotly_chart(fig_barras, width='stretch')

st.markdown("---")

# ============================================================================
# HISTÓRICO E DIVIDENDOS
# ============================================================================
tab1, tab2 = st.tabs(["📜 Histórico de Giros", "💸 Dividendos"])

with tab1:
    historico = st.session_state.dados.get("historico", {})
    if historico:
        historico_list = []
        for id_giro, giro in historico.items():
            historico_list.append({
                "Data": giro.get("data", ""),
                "Ativo": giro.get("ticker", ""),
                "Lucro (R$)": giro.get("lucro_realizado", 0),
                "MXRF Adquirido": giro.get("mxrf_adquirido", 0),
                "Mesada (R$)": giro.get("mesada_utilizada", 0)
            })
        
        if historico_list:
            df_historico = pd.DataFrame(historico_list)
            df_historico = df_historico.sort_values("Data", ascending=False)
            
            st.dataframe(
                df_historico.style.format({
                    "Lucro (R$)": "R$ {:.2f}",
                    "MXRF Adquirido": "{:.4f}",
                    "Mesada (R$)": "R$ {:.2f}"
                }),
                width='stretch'
            )
        else:
            st.info("Nenhum giro registrado.")
    else:
        st.info("Nenhum giro registrado.")

with tab2:
    dividendos = st.session_state.dados.get("dividendos", {})
    registros = dividendos.get("registros", [])
    total = dividendos.get("total", 0)
    
    st.metric("Total Recebido em Dividendos", f"R$ {total:.2f}")
    
    if registros:
        df_dividendos = pd.DataFrame(registros)
        if not df_dividendos.empty:
            df_dividendos = df_dividendos.sort_values("data", ascending=False)
            
            st.dataframe(
                df_dividendos.style.format({
                    "valor": "R$ {:.2f}"
                }),
                width='stretch',
                height=300
            )
            
            # Calcula cotas grátis de MXRF11
            try:
                mxrf_obj = yf.Ticker("MXRF11.SA")
                mxrf_hist = mxrf_obj.history(period="1d")
                if len(mxrf_hist) > 0 and mxrf_hist['Close'].iloc[-1] > 0:
                    mxrf_price = mxrf_hist['Close'].iloc[-1]
                    cotas_gratis = total / mxrf_price
                    st.info(f"💰 Com os dividendos recebidos, você poderia comprar **{cotas_gratis:.4f} cotas** de MXRF11!")
            except:
                pass
    else:
        st.info("Nenhum dividendo registrado ainda.")

# ============================================================================
# RODAPÉ
# ============================================================================
st.markdown("---")
st.caption("""
**Sistema de Giro Automático** • Desenvolvido para acelerar sua liberdade financeira
""")