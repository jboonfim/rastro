"""Leitura dos CSVs de dados abertos do VigiMed (Anvisa)."""
from pathlib import Path

import pandas as pd

from .agrupamento import ambiguos, chave, principio

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "documentos"
ARQUIVOS = ("VigiMed_Notificacoes.csv", "VigiMed_Reacoes.csv", "VigiMed_Medicamentos.csv")


def ler(nome, colunas):
    caminho = DOCS / nome
    if not caminho.exists():
        raise SystemExit(f"Arquivo não encontrado: {caminho}\nBaixe os CSVs do VigiMed e coloque em documentos/ (veja o README).")
    # o VigiMed usa \r dentro do campo NOTIFICADOR; sem lineterminator o pandas quebra a linha ali
    df = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str, usecols=colunas, lineterminator="\n")
    return df.apply(lambda s: s.str.replace("\r", "|", regex=False).str.rstrip("|") if s.dtype == object else s)


def dicionario_principios():
    """Nome comercial (WHODrug) -> princípio(s) ativo(s). Nome com mais de um princípio registrado: vale o mais frequente.
    Devolve (dicionário, chaves dos nomes ambíguos)."""
    med = ler("VigiMed_Medicamentos.csv", ["NOME_MEDICAMENTO_WHODRUG", "PRINCIPIOS_ATIVOS_WHODRUG"]).dropna()
    # a moda é contada depois de normalizar nome e princípio (sal e grafia), não por grafia original
    k = med.NOME_MEDICAMENTO_WHODRUG.map(chave)
    p = med.PRINCIPIOS_ATIVOS_WHODRUG.map(lambda x: chave(principio(x)))
    venc = pd.DataFrame({"k": k, "p": p}).value_counts().reset_index().drop_duplicates("k").set_index("k")["p"]
    dentro = med[p.values == k.map(venc).values]
    dic = dentro.groupby(k[dentro.index]).PRINCIPIOS_ATIVOS_WHODRUG.agg(lambda v: v.value_counts().index[0])
    return dic, ambiguos(med)


def dicionario_meddra():
    """Dicionário LLT -> PT e PT -> SOC tirado do VigiMed_Reacoes.csv."""
    dic = ler("VigiMed_Reacoes.csv", ["REACAO_EVTO_ADVERSO_MEDDRA_LLT", "PT", "SOC"]).dropna()
    soc_of = dic.drop_duplicates("PT").set_index("PT").SOC
    llt2pt = dic.drop_duplicates("REACAO_EVTO_ADVERSO_MEDDRA_LLT").set_index("REACAO_EVTO_ADVERSO_MEDDRA_LLT").PT
    return llt2pt, soc_of
