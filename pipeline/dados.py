"""Leitura dos CSVs de dados abertos do VigiMed (Anvisa)."""
import csv
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "documentos"
ARQUIVOS = ("VigiMed_Notificacoes.csv", "VigiMed_Reacoes.csv", "VigiMed_Medicamentos.csv")


def ler(nome, colunas):
    caminho = DOCS / nome
    if not caminho.exists():
        raise SystemExit(f"Arquivo não encontrado: {caminho}\nBaixe os CSVs do VigiMed e coloque em documentos/ (veja o README).")
    # \r dentro do campo NOTIFICADOR quebraria a linha; aspas não delimitam campo nesta exportação
    # (tratadas como delimitador, fundem até 594 linhas de Medicamentos num registro só)
    df = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str, usecols=colunas, lineterminator="\n",
                     quoting=csv.QUOTE_NONE)
    return df.apply(lambda s: s.str.replace("\x00", "", regex=False).str.replace("\r", "|", regex=False).str.rstrip("|")
                    if s.dtype == object else s)


def linhas_fisicas(nome):
    with open(DOCS / nome, "rb") as f:
        return sum(1 for _ in f) - 1


def dicionario_meddra():
    """Dicionário LLT -> PT e PT -> SOC tirado do VigiMed_Reacoes.csv."""
    dic = ler("VigiMed_Reacoes.csv", ["REACAO_EVTO_ADVERSO_MEDDRA_LLT", "PT", "SOC"]).dropna()
    soc_of = dic.drop_duplicates("PT").set_index("PT").SOC
    llt2pt = dic.drop_duplicates("REACAO_EVTO_ADVERSO_MEDDRA_LLT").set_index("REACAO_EVTO_ADVERSO_MEDDRA_LLT").PT
    return llt2pt, soc_of
