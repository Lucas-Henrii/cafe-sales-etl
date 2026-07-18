import pandas as pd
import numpy as np
from sqlalchemy import create_engine
import logging

# Configuração de Logs
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

USER = ""
PASSWORD = ""
HOST = ""
PORT = ""
DATABASE = ""

try:
    engine = create_engine(f"postgresql://{USER}:{PASSWORD}@{HOST}:{PORT}/{DATABASE}")
    logging.info("Conexão com o PostgreSQL configurada com sucesso!")
except Exception as e:
    logging.error(f"Erro ao configurar conexão com o banco: {e}")

# 2. Leitura dos dados brutos
path_xlsx = "src/data/dirty_cafe_sales.xlsx"
logging.info(f"Carregando dados de: {path_xlsx}")
df = pd.read_excel(path_xlsx)

# 3. Processo de limpeza e saneamento
logging.info("iniciando o tratamento dos dados...")

# Dropar colunas inúteis/completamente nulas
colunas_para_dropar = [
    "Unnamed: 8",
    "Unnamed: 10",
    "Unnamed: 12",
    "Item",
    "Nova Coluna de Itens",
    "Itens Arrumados",
    "Total Spent",
    "Total Spent ",
]
df_clean = df.drop(columns=[col for col in colunas_para_dropar if col in df.columns])

# Renomear colunas para um padrão limpo e em português
df_clean = df_clean.rename(
    columns={
        "Transaction ID": "id_transacao",
        "Quantity": "quantidade",
        "Price Per Unit": "preco_unitario",
        "Payment Method": "metodo_pagamento",
        "Location": "localizacao",
        "Transaction Date": "data_venda",
        "Traduzido para português": "produto",
    }
)

# Tratar data_venda (converter para datetime e dropar nulos de data se houver)
df_clean["data_venda"] = pd.to_datetime(df_clean["data_venda"], errors="coerce")
df_clean = df_clean.dropna(subset=["data_venda"])

# Tratar quantidade (nulos viram 1)
df_clean["quantidade"] = (
    pd.to_numeric(df_clean["quantidade"], errors="coerce").fillna(1).astype(int)
)

# Tratar preco_unitario (converter para float, nulos temporariamente como NaN)
df_clean["preco_unitario"] = pd.to_numeric(df_clean["preco_unitario"], errors="coerce")

# Preencher preços nulos com base na média de preço daquele produto específico
medias_precos = df_clean.groupby("produto")["preco_unitario"].transform("mean")
df_clean["preco_unitario"] = (
    df_clean["preco_unitario"].fillna(medias_precos).fillna(0.0)
)

# Recalcular Faturamento Total de forma limpa (Quantidade * Preço) para eliminar "ERROR"
df_clean["faturamento"] = df_clean["quantidade"] * df_clean["preco_unitario"]

# Definir a lista de termos "sujos" que vieram no arquivo original
termos_invalidos = ["UNKNOWN", "ERROR", "unknown", "error", "nan", "NaN", "None"]

# Tratar Colunas de texto nulas
df_clean["metodo_pagamento"] = df_clean["metodo_pagamento"].fillna("Outros")
df_clean["metodo_pagamento"] = (
    df_clean["metodo_pagamento"].replace(termos_invalidos, "Outros").astype(str)
)

df_clean["produto"] = df_clean["produto"].fillna("Outros")
df_clean["produto"] = (
    df_clean["produto"].replace(termos_invalidos, "Outros").astype(str)
)

df_clean["localizacao"] = df_clean["localizacao"].fillna("Outros")
df_clean["localizacao"] = (
    df_clean["localizacao"].replace(termos_invalidos, "Outros").astype(str)
)

# Garante que não sobrou nenhum espaço em branco atrapalhando
df_clean["metodo_pagamento"] = df_clean["metodo_pagamento"].str.strip()
df_clean["localizacao"] = df_clean["localizacao"].str.strip()
df_clean["produto"] = df_clean["produto"].str.strip()

logging.info("Saneamento de dados concluído com sucesso!")

# 4. Carga dos dados na Camada Silver do PostgreSQL
try:
    logging.info("Iniciando carga de dados no PostgreSQL...")

    # Criando a tabela consolidada no Postgres
    df_clean.to_sql(
        name="fato_vendas_cafe", con=engine, if_exists="replace", index=False
    )

    logging.info(
        "Carga conluída! A tabela 'fato_vendas_cafe' Já está disponível no PostgreSQL."
    )

except Exception as e:
    logging.error(f"Erro ao salvar dados no banco de dados: {e}")
