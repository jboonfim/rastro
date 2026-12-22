"""Gera os JSON do site a partir dos CSVs do VigiMed.

Uso, na raiz do projeto:  python -m pipeline.gerar
"""
import json
import shutil
from datetime import date

import pandas as pd

from .agrupamento import agrupar, chave, slug, unificar_termos
from .dados import ARQUIVOS, RAIZ, dicionario_meddra, ler, linhas_fisicas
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
VAZIO = ["", "None", "Desconhecido", "Não Informado", "Não informado"]


def faixa_etaria(idade):
    """Idade no momento da reação -> faixa, como no painel da Anvisa."""
    a = pd.to_numeric(idade, errors="coerce").mask(lambda x: (x < 0) | (x > 120))
    return pd.cut(a, [-1, 0.999, 11.999, 17.999, 44.999, 64.999, 120], labels=FAIXAS[:-1]).astype(str).replace("nan", "Não informado")


def faixas(s):
    v = s.value_counts()
    return {k: int(v.get(k, 0)) for k in FAIXAS}


def counts(s, top=None):
    """Notificações por categoria. Campo com vários valores ('|') conta cada categoria uma vez por notificação."""
    v = s.fillna("").str.split("|").map(lambda xs: list(dict.fromkeys(x.strip() for x in xs))).explode()
    v = v.mask(v.isin(VAZIO), "Não informado").value_counts()
    return {k: int(x) for k, x in (v.head(top) if top else v).items()}


def data_br(s):
    return pd.to_datetime(s.str[:10], format="%m/%d/%Y", errors="coerce")


def duplicatas_possiveis(ids):
    """Só informativo, nada é removido: notificações idênticas em UF, sexo, nascimento, início do evento,
    medicamentos e reações (com nascimento e início preenchidos). A Anvisa não remove duplicatas da base."""
    campos = ["UF", "SEXO", "DATA_NASCIMENTO", "DATA_INICIO_HORA", "NOME_MEDICAMENTO_WHODRUG", "REACAO_EVENTO_ADVERSO_MEDDRA"]
    d = ler("VigiMed_Notificacoes.csv", ["IDENTIFICACAO_NOTIFICACAO", *campos]).drop_duplicates("IDENTIFICACAO_NOTIFICACAO")
    d = d[d.IDENTIFICACAO_NOTIFICACAO.isin(ids)].dropna(subset=campos)
    return int(d.duplicated(campos).sum())


def reacoes(ids_validos):
    """Uma linha por notificação e PT, com gravidade e óbito do próprio evento (VigiMed_Reacoes.csv).
    As poucas notificações ausentes dessa tabela usam a lista de reações e a gravidade agregada da notificação."""
    llt2pt, soc_of = dicionario_meddra()
    rx = ler("VigiMed_Reacoes.csv", ["IDENTIFICACAO_NOTIFICACAO", "REACAO_EVTO_ADVERSO_MEDDRA_LLT", "PT", "GRAVE", "DESFECHO"])
    rx = rx[rx.IDENTIFICACAO_NOTIFICACAO.isin(ids_validos)]
    rx["PT"] = rx.PT.fillna(rx.REACAO_EVTO_ADVERSO_MEDDRA_LLT.map(llt2pt)).fillna(rx.REACAO_EVTO_ADVERSO_MEDDRA_LLT)
    rx["grave"] = rx.GRAVE.eq("Sim")
    rx["fatal"] = rx.DESFECHO.fillna("").str.contains("Fatal")
    # gravidade da notificação conta também linhas de reação que vieram sem termo MedDRA
    notif_grave = rx.groupby("IDENTIFICACAO_NOTIFICACAO")[["grave", "fatal"]].max()
    rx = rx.dropna(subset=["PT"])[["IDENTIFICACAO_NOTIFICACAO", "PT", "grave", "fatal"]]

    faltam = set(ids_validos) - set(rx.IDENTIFICACAO_NOTIFICACAO)
    rn = ler("VigiMed_Notificacoes.csv", ["IDENTIFICACAO_NOTIFICACAO", "REACAO_EVENTO_ADVERSO_MEDDRA", "GRAVE", "DESFECHO"])
    rn = rn[rn.IDENTIFICACAO_NOTIFICACAO.isin(faltam)].dropna(subset=["REACAO_EVENTO_ADVERSO_MEDDRA"])
    rn = rn.drop_duplicates("IDENTIFICACAO_NOTIFICACAO")
    rn["grave"] = rn.GRAVE.fillna("").str.contains("Sim")
    rn["fatal"] = rn.DESFECHO.fillna("").str.contains("Fatal")
    rn = rn.assign(LLT=rn.REACAO_EVENTO_ADVERSO_MEDDRA.str.split("|")).explode("LLT")
    rn["LLT"] = rn.LLT.str.strip()
    rn = rn[rn.LLT.ne("")]
    rn["PT"] = rn.LLT.map(llt2pt).fillna(rn.LLT)
    fallback = {"sem_termo_na_tabela": len(faltam), "aproveitadas_pela_notificacao": int(rn.IDENTIFICACAO_NOTIFICACAO.nunique())}
    r = pd.concat([rx, rn[["IDENTIFICACAO_NOTIFICACAO", "PT", "grave", "fatal"]]], ignore_index=True)

    r["PT_ORIG"] = r.PT
    r["PT"] = unificar_termos(r.PT)
    # termo renomeado herda a classe de órgão do termo original (são todos do mesmo HLGT e SOC)
    novos = r.loc[r.PT != r.PT_ORIG, ["PT", "PT_ORIG"]].drop_duplicates("PT")
    soc_of = pd.concat([soc_of, pd.Series(novos.PT_ORIG.map(soc_of).values, index=novos.PT.values)])
    soc_of = soc_of[~soc_of.index.duplicated()].dropna()
    agrupados = r.groupby("PT").PT_ORIG.nunique()
    agrupados = set(agrupados[agrupados > 1].index)
    r_orig = r.loc[r.PT.isin(agrupados), ["IDENTIFICACAO_NOTIFICACAO", "PT", "PT_ORIG"]].drop_duplicates()
    r = r.groupby(["IDENTIFICACAO_NOTIFICACAO", "PT"], as_index=False)[["grave", "fatal"]].max()
    notif_grave = pd.concat([notif_grave, r.groupby("IDENTIFICACAO_NOTIFICACAO")[["grave", "fatal"]].max()]).groupby(level=0).max()
    return r, r_orig, soc_of, fallback, notif_grave


def conciliacao(drugs_todos, ids_universo, grupos_ids):
    """Para cada grupo, o número 'como o VigiMed registra' (princípio exatamente como codificado, sem agrupar,
    critério do painel da Anvisa) e, notificação por notificação, de onde vem a diferença para o grupo do Rastro."""
    por_p = drugs_todos.groupby("PRINCIPIOS_ATIVOS_WHODRUG").IDENTIFICACAO_NOTIFICACAO.agg(set)
    principal = drugs_todos[drugs_todos.IDENTIFICACAO_NOTIFICACAO.isin(ids_universo)] \
        .groupby(["DRUG", "PRINCIPIOS_ATIVOS_WHODRUG"]).IDENTIFICACAO_NOTIFICACAO.nunique() \
        .sort_values(ascending=False).reset_index().drop_duplicates("DRUG").set_index("DRUG").PRINCIPIOS_ATIVOS_WHODRUG
    out = {}
    for grupo, G in grupos_ids.items():
        if grupo not in principal.index:
            continue
        p0 = principal[grupo]
        A = por_p[p0]
        fora = A - ids_universo
        outro = (A & ids_universo) - G
        somadas = G - A
        outras = drugs_todos[drugs_todos.IDENTIFICACAO_NOTIFICACAO.isin(somadas) & (drugs_todos.DRUG == grupo)] \
            .groupby(drugs_todos.PRINCIPIOS_ATIVOS_WHODRUG.fillna("(sem princípio registrado)")).IDENTIFICACAO_NOTIFICACAO.nunique() \
            .sort_values(ascending=False)
        out[grupo] = {"principio": p0, "n": len(A), "sem_reacao": len(fora), "outro_grupo": len(outro), "somadas": len(somadas),
                      "outras": [{"nome": k, "n": int(v)} for k, v in outras.head(8).items()], "n_outras": len(outras)}
        assert len(A) - len(fora) - len(outro) + len(somadas) == len(G), grupo
    return out


def validar(pasta):
    """Confere a saída antes de publicar: arquivos completos, conta do universo fechando e controles positivos 2/3+."""
    idx = json.loads((pasta / "index.json").read_text(encoding="utf-8"))
    ex = idx["exclusoes"]
    erros = []
    if ex["total_arquivo"] - ex["sem_suspeito"] - ex["suspeito_sem_identificacao"] - ex["sem_reacao"] != idx["N"]:
        erros.append("exclusões não fecham com N")
    faltando = [x["slug"] for x in idx["drugs"] if not (pasta / f"{x['slug']}.json").exists()]
    if faltando:
        erros.append(f"{len(faltando)} medicamentos sem arquivo")
    fracos = [f"{v['drug']}–{v['pt']}" for v in idx["validacao"] if v["consenso"] < 2]
    if fracos:
        erros.append(f"controles positivos abaixo de 2/3: {fracos}")
    if erros:
        raise SystemExit("Dados novos não publicados: " + "; ".join(erros) + f". Eles ficaram em {pasta}.")


def main():
    n = ler("VigiMed_Notificacoes.csv", ["IDENTIFICACAO_NOTIFICACAO", "DATA_INCLUSAO_SISTEMA", "DATA_ULTIMA_ATUALIZACAO",
                                         "SEXO", "IDADE_MOMENTO_REACAO", "NOTIFICADOR", "TIPO_ENTRADA_VIGIMED", "UF"])
    n = n.dropna(subset=["IDENTIFICACAO_NOTIFICACAO"]).drop_duplicates("IDENTIFICACAO_NOTIFICACAO")
    n["ANO"] = n.DATA_INCLUSAO_SISTEMA.str[6:10]
    n["FAIXA"] = faixa_etaria(n.IDADE_MOMENTO_REACAO)
    ids_n = set(n.IDENTIFICACAO_NOTIFICACAO)

    med = ler("VigiMed_Medicamentos.csv", ["IDENTIFICACAO_NOTIFICACAO", "RELACAO_MEDICAMENTO_EVENTO", "NOME_MEDICAMENTO_WHODRUG",
                                              "PRINCIPIOS_ATIVOS_WHODRUG", "FORMA_FARMACEUTICA", "VIA_ADMINISTRACAO", "CONCENTRACAO"])
    for nome in ARQUIVOS:
        lidos = len(med) if nome == "VigiMed_Medicamentos.csv" else len(ler(nome, ["IDENTIFICACAO_NOTIFICACAO"]))
        if lidos != linhas_fisicas(nome):
            raise SystemExit(f"{nome}: {lidos} registros lidos para {linhas_fisicas(nome)} linhas. Leitura corrompida.")
    sus = med[med.RELACAO_MEDICAMENTO_EVENTO.isin(PAPEIS_SUSPEITOS) & med.IDENTIFICACAO_NOTIFICACAO.isin(ids_n)].copy()
    sus["ORIG"] = sus.NOME_MEDICAMENTO_WHODRUG.str.strip().replace({"None": None, "": None})
    sus["PRINCIPIOS_ATIVOS_WHODRUG"] = sus.PRINCIPIOS_ATIVOS_WHODRUG.str.strip().replace({"None": None, "": None})
    com_suspeito = set(sus.IDENTIFICACAO_NOTIFICACAO)
    drugs = sus[sus.ORIG.notna() | sus.PRINCIPIOS_ATIVOS_WHODRUG.notna()].copy()
    drugs["ORIG"] = drugs.ORIG.fillna(drugs.PRINCIPIOS_ATIVOS_WHODRUG)
    drugs["DRUG"], drugs["VIA"] = agrupar(
        drugs.ORIG, drugs.PRINCIPIOS_ATIVOS_WHODRUG,
        drugs[["FORMA_FARMACEUTICA", "VIA_ADMINISTRACAO", "CONCENTRACAO"]].fillna("").agg(" ".join, axis=1))
    identificados = set(drugs.IDENTIFICACAO_NOTIFICACAO)

    r, r_orig, soc_of, fallback, notif_grave = reacoes(identificados)
    ids = identificados & set(r.IDENTIFICACAO_NOTIFICACAO)  # universo: notificação com medicamento suspeito E reação
    exclusoes = {"total_arquivo": len(ids_n), "sem_suspeito": len(ids_n - com_suspeito),
                 "suspeito_sem_identificacao": len(com_suspeito - identificados), "sem_reacao": len(identificados - ids),
                 **fallback}

    drugs_todos = drugs
    drugs = drugs[drugs.IDENTIFICACAO_NOTIFICACAO.isin(ids)]
    # quais nomes originais formam cada grupo, com quantas notificações cada um
    por_nome = drugs.groupby(["DRUG", "ORIG"]).agg(n=("IDENTIFICACAO_NOTIFICACAO", "nunique"), via=("VIA", lambda v: v.mode().iloc[0]))
    corrigidas = drugs[drugs.VIA == "correção pela bula"].fillna({"PRINCIPIOS_ATIVOS_WHODRUG": "(vazio)"})
    correcoes = [{"nome": o, "registrado": p, "corrigido": g, "n": int(n)} for (o, p, g), n in
                 corrigidas.groupby(["ORIG", "PRINCIPIOS_ATIVOS_WHODRUG", "DRUG"]).IDENTIFICACAO_NOTIFICACAO.nunique().sort_values(ascending=False).items()]
    n_corrigidas = int(corrigidas.IDENTIFICACAO_NOTIFICACAO.nunique())
    nomes_unidos = {}
    for (grupo, orig), row in por_nome.iterrows():
        nomes_unidos.setdefault(grupo, []).append({"nome": orig, "n": int(row.n), "via": row.via})
    nomes_unidos = {g: sorted(v, key=lambda x: -x["n"]) for g, v in nomes_unidos.items() if len(v) > 1 or v[0]["nome"] != g}
    drugs = drugs[["IDENTIFICACAO_NOTIFICACAO", "DRUG"]].drop_duplicates()  # duas grafias na mesma notificação contam uma vez
    grupos_ids = drugs.groupby("DRUG").IDENTIFICACAO_NOTIFICACAO.agg(set)
    r = r[r.IDENTIFICACAO_NOTIFICACAO.isin(ids)]
    r_orig = r_orig[r_orig.IDENTIFICACAO_NOTIFICACAO.isin(ids)]
    n = n[n.IDENTIFICACAO_NOTIFICACAO.isin(ids)].set_index("IDENTIFICACAO_NOTIFICACAO")
    N = len(ids)
    notif_grave = notif_grave.loc[sorted(ids)]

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
    # c = 0: o evento só aparece com este medicamento e PRR/ROR não existem; fica de fora e é contado
    ok = (b > 0) & (c > 0)
    sem_comparacao = int((~ok).sum())
    pairs = pairs[ok].copy()
    for k, v in signals(a[ok], b[ok], c[ok], d[ok]).items():
        pairs[k] = v
    pairs["evans"], pairs["ror_s"], pairs["bcpnn"], pairs["consenso"] = criterios(pairs.prr, pairs.chi2, pairs.a, pairs.ror_lo, pairs.ic025)
    pairs["sinal"] = pairs.evans

    joined = joined.join(n.ANO, on="IDENTIFICACAO_NOTIFICACAO")
    ano_par = joined.groupby(["DRUG", "PT", "ANO"]).size()
    termo_par = dk.merge(r_orig, on="IDENTIFICACAO_NOTIFICACAO").groupby(["DRUG", "PT", "PT_ORIG"]).IDENTIFICACAO_NOTIFICACAO.nunique()
    termo_par = {k: [{"termo": t, "n": int(q)} for t, q in v.droplevel([0, 1]).sort_values(ascending=False).items()]
                 for k, v in termo_par.groupby(level=[0, 1])}
    conc = conciliacao(drugs_todos, ids, grupos_ids)

    # grava num diretório novo e só troca no fim: uma falha no meio não apaga os dados publicados
    tmp = OUT.with_name("data.novo")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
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
                "ror": round(row.ror, 2), "ror_ic": [round(row.ror_lo, 3), round(row.ror_hi, 2)],
                "chi2": round(row.chi2, 1), "ic": round(row.ic, 3), "ic025": round(row.ic025, 3),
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
        (tmp / f"{s}.json").write_text(json.dumps({"drug": drug, "n_drug": int(n_drug[drug]), "N": N, "perfil": perfil, "eventos": eventos,
                                                   **({"nomes": nomes_unidos[drug]} if drug in nomes_unidos else {}),
                                                   **({"vigimed": conc[drug]} if drug in conc else {})},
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
                          "ic025": round(row.ic025, 3) if row is not None else None,
                          "consenso": int(row.consenso) if row is not None else 0})
    inclusao, atualizacao = data_br(n.DATA_INCLUSAO_SISTEMA), data_br(n.DATA_ULTIMA_ATUALIZACAO)
    geral = {
        "N": N, "gerado": date.today().isoformat(),
        "cobertura": {"inclusao_ate": inclusao.max().date().isoformat(), "atualizacao_ate": atualizacao.max().date().isoformat()},
        "n_pares": int(len(pairs)), "n_sinais": int(pairs.sinal.sum()), "n_fortes": int((pairs.consenso == 3).sum()),
        "pares_sem_comparacao": sem_comparacao, "exclusoes": exclusoes, "correcoes": correcoes, "n_corrigidas": n_corrigidas, "sem_suspeito": exclusoes["sem_suspeito"],
        "duplicatas_possiveis": duplicatas_possiveis(ids),
        "anos": dict(sorted(counts(n.ANO).items())), "sexo": counts(n.SEXO), "idade": faixas(n.FAIXA),
        "notificador": counts(n.NOTIFICADOR, 6), "uf": counts(n.UF), "entrada": counts(n.TIPO_ENTRADA_VIGIMED),
        "soc": {k: int(v) for k, v in r.merge(soc_of.rename("SOC"), left_on="PT", right_index=True).drop_duplicates(["IDENTIFICACAO_NOTIFICACAO", "SOC"]).SOC.value_counts().head(12).items()},
        "grave": int(notif_grave.grave.sum()), "fatal": int(notif_grave.fatal.sum()),
        "top_sinais": [{"drug": x.DRUG, "slug": slug_of[x.DRUG], "pt": x.PT, "n": int(x.a), "grave": int(x.grave), "prr": round(x.prr, 1), "ic025": round(x.ic025, 3)}
                       for x in top_sinais.itertuples()],
        "validacao": validacao,
    }
    (tmp / "index.json").write_text(json.dumps({**geral, "drugs": sorted(index, key=lambda x: -x["n"])}, ensure_ascii=False), encoding="utf-8")
    validar(tmp)
    antigo = OUT.with_name("data.antigo")
    shutil.rmtree(antigo, ignore_errors=True)
    if OUT.exists():
        OUT.rename(antigo)
    try:
        tmp.rename(OUT)
    except OSError:
        if antigo.exists():
            antigo.rename(OUT)  # devolve os dados anteriores
        raise
    shutil.rmtree(antigo, ignore_errors=True)

    print(f"exclusões: {exclusoes}; pares sem comparação (c=0): {sem_comparacao}; possíveis duplicatas: {geral['duplicatas_possiveis']}")
    print(f"N={N} notificações, {len(index)} medicamentos, {int(pairs.sinal.sum())} sinais (Evans), {geral['n_fortes']} com consenso 3/3")
    print(f"graves {geral['grave']}, óbitos {geral['fatal']}; cobertura {geral['cobertura']}")
    for v in validacao:
        print(f"  {v['drug']:14} {v['pt']:28} n={v['n']:3} PRR={v['prr']} IC025={v['ic025']} consenso={v['consenso']}/3")


if __name__ == "__main__":
    main()
