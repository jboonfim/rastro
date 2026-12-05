"""Gera os JSON do site a partir dos CSVs do VigiMed.

Uso, na raiz do projeto:  python -m pipeline.gerar
"""
import json
from datetime import date

import pandas as pd

from .agrupamento import chave, principio, raiz, slug, unificar_nomes, unificar_termos
from .dados import RAIZ, dicionario_meddra, dicionario_principios, ler
from .medidas import criterios, signals

OUT = RAIZ / "site" / "data"
MIN_DRUG, MIN_PAIR = 20, 3  # notificações mínimas por medicamento / por par
PAPEIS_SUSPEITOS = ["Suspeito"]

# Sinais conhecidos na literatura usados como controle positivo (medicamento, PT esperado, referência)
VALIDACAO = [
    ("Semaglutida", "Pancreatite", "GLP-1 — pancreatite aguda (bula/EMA)"),
    ("Liraglutida", "Pancreatite", "GLP-1 — pancreatite aguda (bula/EMA)"),
    ("Liraglutida", "Colelitíase", "GLP-1 — colelitíase (bula/EMA)"),
    ("Semaglutida", "Náusea", "GLP-1 — eventos gastrointestinais"),
    ("Isotretinoina", "Olho seco", "Isotretinoína — olho seco (bula)"),
    ("Clozapina", "Neutropenia", "Clozapina — neutropenia/agranulocitose"),
    ("Varfarina", "Hemorragia", "Varfarina — sangramento"),
    ("Metformina", "Diarreia", "Metformina — diarreia"),
    ("Dipirona", "Agranulocitose", "Dipirona — agranulocitose"),
]
# vitrine: fora erros de produto/medicação e circunstâncias, que são ruído de qualidade e não de segurança clínica
RUIDO = "Lesões, intoxicações|Problemas com produtos|Problemas relacionados ao produto|Circunstâncias sociais|Procedimentos"


FAIXAS = ["Menor que 1 ano", "1 a 11 anos", "12 a 17 anos", "18 a 44 anos", "45 a 64 anos", "65 anos ou mais", "Não informado"]


def faixa_etaria(idade):
    """Idade no momento da reação -> faixa, como no painel da Anvisa."""
    a = pd.to_numeric(idade, errors="coerce").mask(lambda x: (x < 0) | (x > 120))
    return pd.cut(a, [-1, 0.999, 11.999, 17.999, 44.999, 64.999, 120], labels=FAIXAS[:-1]).astype(str).replace("nan", "Não informado")


def faixas(s):
    v = s.value_counts()
    return {k: int(v.get(k, 0)) for k in FAIXAS}


def counts(s, top=None):
    # campo com vários valores conta cada um; ausente aparece como "Não informado" para a soma fechar com o total
    v = s.fillna("").str.split("|").explode().str.strip()
    v = v.mask(v.isin(["", "None", "Desconhecido", "Não Informado", "Não informado"]), "Não informado").value_counts()
    return {k: int(x) for k, x in (v.head(top) if top else v).items()}


def duplicatas_possiveis(ids):
    """Só informativo, nada é removido: notificações idênticas em UF, sexo, nascimento, início do evento,
    medicamentos e reações (com nascimento e início preenchidos). A Anvisa não remove duplicatas da base."""
    campos = ["UF", "SEXO", "DATA_NASCIMENTO", "DATA_INICIO_HORA", "NOME_MEDICAMENTO_WHODRUG", "REACAO_EVENTO_ADVERSO_MEDDRA"]
    d = ler("VigiMed_Notificacoes.csv", ["IDENTIFICACAO_NOTIFICACAO", *campos]).drop_duplicates("IDENTIFICACAO_NOTIFICACAO")
    d = d[d.IDENTIFICACAO_NOTIFICACAO.isin(ids)].dropna(subset=campos)
    return int(d.duplicated(campos).sum())


def main():
    n = ler("VigiMed_Notificacoes.csv", ["IDENTIFICACAO_NOTIFICACAO", "DATA_INCLUSAO_SISTEMA",
                                         "SEXO", "IDADE_MOMENTO_REACAO", "NOTIFICADOR", "TIPO_ENTRADA_VIGIMED", "UF"])
    n = n.dropna(subset=["IDENTIFICACAO_NOTIFICACAO"]).drop_duplicates("IDENTIFICACAO_NOTIFICACAO")
    n["ANO"] = n.DATA_INCLUSAO_SISTEMA.str[6:10]
    n["FAIXA"] = faixa_etaria(n.IDADE_MOMENTO_REACAO)
    # só o papel "Suspeito", mesmo critério do painel da Anvisa
    med = ler("VigiMed_Medicamentos.csv", ["IDENTIFICACAO_NOTIFICACAO", "RELACAO_MEDICAMENTO_EVENTO", "NOME_MEDICAMENTO_WHODRUG",
                                              "PRINCIPIOS_ATIVOS_WHODRUG"])
    drugs = med[med.RELACAO_MEDICAMENTO_EVENTO.isin(PAPEIS_SUSPEITOS)].rename(columns={"NOME_MEDICAMENTO_WHODRUG": "DRUG"})
    drugs["DRUG"] = drugs.DRUG.str.strip()
    drugs = drugs[drugs.DRUG.notna() & drugs.DRUG.ne("") & drugs.DRUG.ne("None")][["IDENTIFICACAO_NOTIFICACAO", "DRUG", "PRINCIPIOS_ATIVOS_WHODRUG"]]
    sem_suspeito = int((~n.IDENTIFICACAO_NOTIFICACAO.isin(drugs.IDENTIFICACAO_NOTIFICACAO)).sum())
    drugs["ORIG"] = drugs.DRUG
    drugs["DRUG"], via_nome = unificar_nomes(drugs.DRUG, *dicionario_principios())
    # como o painel da Anvisa conta: princípio ativo exatamente como registrado, sem agrupar
    no_painel = drugs[drugs.IDENTIFICACAO_NOTIFICACAO.isin(n.IDENTIFICACAO_NOTIFICACAO)]
    n_painel = no_painel.groupby("PRINCIPIOS_ATIVOS_WHODRUG").IDENTIFICACAO_NOTIFICACAO.nunique()
    # princípio de outro fármaco em menos de 1% do grupo é erro de cadastro (Taxilan registrado como sucralfato)
    no_grupo = no_painel.groupby(["DRUG", "PRINCIPIOS_ATIVOS_WHODRUG"]).IDENTIFICACAO_NOTIFICACAO.nunique()
    tam = no_painel.groupby("DRUG").IDENTIFICACAO_NOTIFICACAO.nunique()
    anvisa = {}
    for (grupo, p), q in no_grupo.items():
        if raiz(chave(principio(p))) == raiz(chave(principio(grupo))) or q >= 0.01 * tam[grupo]:
            anvisa.setdefault(grupo, []).append({"nome": p, "n": int(n_painel[p])})
    anvisa = {g: sorted(v, key=lambda x: -x["n"]) for g, v in anvisa.items()}

    # Reações vêm de Notificacoes (cobre 2018–hoje); o VigiMed_Reacoes.csv baixado para em 2022, então serve só
    # de dicionário LLT -> PT/SOC do MedDRA (cobre ~98,6% dos termos; o resto entra como está, sem SOC).
    llt2pt, soc_of = dicionario_meddra()
    rn = ler("VigiMed_Notificacoes.csv", ["IDENTIFICACAO_NOTIFICACAO", "REACAO_EVENTO_ADVERSO_MEDDRA", "GRAVE", "DESFECHO"])
    rn = rn.dropna(subset=["IDENTIFICACAO_NOTIFICACAO", "REACAO_EVENTO_ADVERSO_MEDDRA"]).drop_duplicates("IDENTIFICACAO_NOTIFICACAO")
    # shortcut: gravidade/óbito é por notificação (não por reação) — as listas com '|' não são confiáveis para alinhar posição a posição.
    rn["grave"] = rn.GRAVE.fillna("").str.contains("Sim")
    rn["fatal"] = rn.DESFECHO.fillna("").str.contains("Fatal")
    r = rn.assign(LLT=rn.REACAO_EVENTO_ADVERSO_MEDDRA.str.split("|")).explode("LLT")
    r["LLT"] = r.LLT.str.strip()
    r = r[r.LLT.ne("")]
    r["PT"] = r.LLT.map(llt2pt).fillna(r.LLT)
    r["PT_ORIG"] = r.PT
    r["PT"] = unificar_termos(r.PT)
    agrupados = r.groupby("PT").PT_ORIG.nunique()
    agrupados = set(agrupados[agrupados > 1].index)
    soc_of = pd.concat([soc_of, pd.Series({g: soc_of.get(r.PT_ORIG[r.PT == g].iloc[0], "") for g in agrupados})])
    soc_of = soc_of[~soc_of.index.duplicated()]
    r_orig = r.loc[r.PT.isin(agrupados), ["IDENTIFICACAO_NOTIFICACAO", "PT", "PT_ORIG"]].drop_duplicates()
    r = r[["IDENTIFICACAO_NOTIFICACAO", "PT", "grave", "fatal"]].drop_duplicates(["IDENTIFICACAO_NOTIFICACAO", "PT"])

    ids = set(drugs.IDENTIFICACAO_NOTIFICACAO) & set(r.IDENTIFICACAO_NOTIFICACAO)  # universo: notificações com droga E reação
    drugs = drugs[drugs.IDENTIFICACAO_NOTIFICACAO.isin(ids)]
    # quais nomes originais formam cada grupo, com quantas notificações cada um (já dentro do universo analisado)
    por_nome = drugs.groupby(["DRUG", "ORIG"]).IDENTIFICACAO_NOTIFICACAO.nunique()
    nomes_unidos = {}
    for (grupo, orig), q in por_nome.items():
        nomes_unidos.setdefault(grupo, []).append({"nome": orig, "n": int(q), "via": via_nome[orig]})
    nomes_unidos = {g: sorted(v, key=lambda x: -x["n"]) for g, v in nomes_unidos.items() if len(v) > 1 or v[0]["nome"] != g}
    drugs = drugs[["IDENTIFICACAO_NOTIFICACAO", "DRUG"]].drop_duplicates()  # duas grafias na mesma notificação contam uma vez
    r = r[r.IDENTIFICACAO_NOTIFICACAO.isin(ids)]
    r_orig = r_orig[r_orig.IDENTIFICACAO_NOTIFICACAO.isin(ids)]
    n = n[n.IDENTIFICACAO_NOTIFICACAO.isin(ids)].set_index("IDENTIFICACAO_NOTIFICACAO")
    N = len(ids)
    notif_grave = r.groupby("IDENTIFICACAO_NOTIFICACAO")[["grave", "fatal"]].max()

    n_drug = drugs.groupby("DRUG").size()
    n_event = r.groupby("PT").size()
    keep = n_drug[n_drug >= MIN_DRUG].index
    dk = drugs[drugs.DRUG.isin(keep)]
    joined = dk.merge(r, on="IDENTIFICACAO_NOTIFICACAO")
    pairs = joined.groupby(["DRUG", "PT"]).agg(a=("grave", "size"), grave=("grave", "sum"), fatal=("fatal", "sum")).reset_index()
    pairs = pairs[pairs.a >= MIN_PAIR]

    a = pairs.a.values
    b = n_drug.reindex(pairs.DRUG).values - a
    c = n_event.reindex(pairs.PT).values - a
    d = N - a - b - c
    ok = (b > 0) & (c > 0)
    pairs = pairs[ok].copy()
    for k, v in signals(a[ok], b[ok], c[ok], d[ok]).items():
        pairs[k] = v
    pairs["evans"], pairs["ror_s"], pairs["bcpnn"], pairs["consenso"] = criterios(pairs.prr, pairs.chi2, pairs.a, pairs.ror_lo, pairs.ic025)
    pairs["sinal"] = pairs.evans

    # ano por par (para tendência do evento)
    joined = joined.join(n.ANO, on="IDENTIFICACAO_NOTIFICACAO")
    ano_par = joined.groupby(["DRUG", "PT", "ANO"]).size()
    # termos MedDRA originais por par, para mostrar de onde vêm os casos de um evento agrupado
    termo_par = dk.merge(r_orig, on="IDENTIFICACAO_NOTIFICACAO").groupby(["DRUG", "PT", "PT_ORIG"]).IDENTIFICACAO_NOTIFICACAO.nunique()
    termo_par = {k: [{"termo": t, "n": int(q)} for t, q in v.droplevel([0, 1]).sort_values(ascending=False).items()]
                 for k, v in termo_par.groupby(level=[0, 1])}

    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.json"):
        f.unlink()
    index, usados = [], set()
    co = dk.merge(drugs, on="IDENTIFICACAO_NOTIFICACAO", suffixes=("", "_co"))
    co = co[co.DRUG != co.DRUG_co].groupby(["DRUG", "DRUG_co"]).size()
    for drug, g in pairs.groupby("DRUG"):
        s = slug(drug)[:60].strip("-") or "x"  # combinações longas estouram o limite de caminho do Windows
        while s in usados:
            s += "-2"  # nomes que viram o mesmo slug (ex.: maiúsculas/acentos)
        usados.add(s)
        g = g.sort_values(["sinal", "a"], ascending=False)
        ids_d = dk.IDENTIFICACAO_NOTIFICACAO[dk.DRUG == drug]
        nd = n.loc[ids_d]
        gv = notif_grave.loc[ids_d]
        try:
            anos_ev = ano_par.loc[drug]
        except KeyError:
            anos_ev = pd.Series(dtype=int)
        eventos = []
        for row in g.itertuples(index=False):
            ae = anos_ev.loc[row.PT] if row.PT in anos_ev.index.get_level_values(0) else pd.Series(dtype=int)
            eventos.append({
                "pt": row.PT, "soc": soc_of.get(row.PT, ""), "n": int(row.a), "esperado": round(row.esperado, 2),
                "n_evento": int(n_event[row.PT]), "grave": int(row.grave), "fatal": int(row.fatal),
                "prr": round(row.prr, 2), "prr_ic": [round(row.prr_lo, 2), round(row.prr_hi, 2)],
                "ror": round(row.ror, 2), "ror_ic": [round(row.ror_lo, 2), round(row.ror_hi, 2)],
                "chi2": round(row.chi2, 1), "ic": round(row.ic, 2), "ic025": round(row.ic025, 2),
                "evans": bool(row.evans), "ror_s": bool(row.ror_s), "bcpnn": bool(row.bcpnn),
                "consenso": int(row.consenso), "sinal": bool(row.sinal),
                "anos": {k: int(v) for k, v in ae.items()},
                **({"termos": termo_par[(drug, row.PT)]} if (drug, row.PT) in termo_par else {}),
            })
        perfil = {
            "anos": dict(sorted(counts(nd.ANO).items())),
            "sexo": counts(nd.SEXO), "idade": faixas(nd.FAIXA), "notificador": counts(nd.NOTIFICADOR, 6),
            "entrada": counts(nd.TIPO_ENTRADA_VIGIMED), "uf": counts(nd.UF, 10),
            "grave": int(gv.grave.sum()), "fatal": int(gv.fatal.sum()),
            "co": {k: int(v) for k, v in co.loc[drug].sort_values(ascending=False).head(8).items()} if drug in co.index.get_level_values(0) else {},
        }
        (OUT / f"{s}.json").write_text(json.dumps({"drug": drug, "n_drug": int(n_drug[drug]), "N": N, "perfil": perfil, "eventos": eventos,
                                                   **({"nomes": nomes_unidos[drug]} if drug in nomes_unidos else {}),
                                                   "anvisa": anvisa.get(drug, [])},
                                                  ensure_ascii=False), encoding="utf-8")
        index.append({"drug": drug, "slug": s, "n": int(n_drug[drug]), "sinais": int(g.sinal.sum()),
                      "fortes": int((g.consenso == 3).sum()), "nomes": [x["nome"] for x in nomes_unidos.get(drug, []) if x["nome"] != drug]})

    slug_of = {i["drug"]: i["slug"] for i in index}
    ruido = pairs.PT.map(soc_of).fillna("").str.contains(RUIDO)
    top_sinais = pairs[(pairs.consenso == 3) & (pairs.a >= 10) & ~ruido].sort_values("ic025", ascending=False).head(25)
    validacao = []
    for drug, pt, ref in VALIDACAO:
        m = pairs[(pairs.DRUG.map(chave) == chave(drug)) & (pairs.PT == pt)]  # 'Isotretinoina' = 'Isotretinoína'
        row = m.iloc[0] if len(m) else None
        validacao.append({"drug": m.DRUG.iloc[0] if len(m) else drug, "slug": slug_of.get(m.DRUG.iloc[0]) if len(m) else slug_of.get(drug), "pt": pt, "ref": ref,
                          "n": int(row.a) if row is not None else 0,
                          "prr": round(row.prr, 2) if row is not None else None,
                          "ic025": round(row.ic025, 2) if row is not None else None,
                          "consenso": int(row.consenso) if row is not None else 0})
    geral = {
        "N": N, "gerado": date.today().isoformat(), "n_pares": int(len(pairs)), "n_sinais": int(pairs.sinal.sum()),
        "n_fortes": int((pairs.consenso == 3).sum()), "sem_suspeito": sem_suspeito,
        "duplicatas_possiveis": duplicatas_possiveis(ids),
        "anos": dict(sorted(counts(n.ANO).items())), "sexo": counts(n.SEXO), "idade": faixas(n.FAIXA),
        "notificador": counts(n.NOTIFICADOR, 6), "uf": counts(n.UF), "entrada": counts(n.TIPO_ENTRADA_VIGIMED),
        "soc": {k: int(v) for k, v in r.merge(soc_of.rename("SOC"), left_on="PT", right_index=True).drop_duplicates(["IDENTIFICACAO_NOTIFICACAO", "SOC"]).SOC.value_counts().head(12).items()},
        "grave": int(notif_grave.grave.sum()), "fatal": int(notif_grave.fatal.sum()),
        "top_sinais": [{"drug": x.DRUG, "slug": slug_of[x.DRUG], "pt": x.PT, "n": int(x.a), "prr": round(x.prr, 1), "ic025": round(x.ic025, 2)}
                       for x in top_sinais.itertuples()],
        "validacao": validacao,
    }
    (OUT / "index.json").write_text(json.dumps({**geral, "drugs": sorted(index, key=lambda x: -x["n"])}, ensure_ascii=False), encoding="utf-8")
    print(f"fora (sem medicamento suspeito): {sem_suspeito}; possíveis duplicatas (não removidas): {geral['duplicatas_possiveis']}")
    print(f"N={N} notificações, {len(index)} medicamentos, {int(pairs.sinal.sum())} sinais (Evans), {geral['n_fortes']} com consenso 3/3")
    for v in validacao:
        print(f"  {v['drug']:14} {v['pt']:28} n={v['n']:3} PRR={v['prr']} IC025={v['ic025']} consenso={v['consenso']}/3")


if __name__ == "__main__":
    main()
