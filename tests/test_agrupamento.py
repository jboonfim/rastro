import pandas as pd

from pipeline.agrupamento import ambiguos, principio, slug, unificar_nomes, unificar_termos


def test_principio_tira_sal_e_hidrato():
    assert principio("Cloridrato de ondansetrona") == "Ondansetrona"
    assert principio("Varfarina sódica") == "Varfarina"
    assert principio("Dipirona monoidratada") == "Dipirona"
    assert principio("Dipirona mono-hidratada") == "Dipirona"
    assert principio("Clavulanato de potássio|Amoxicilina tri-hidratada") == "Amoxicilina + clavulanato de potássio"


def test_principio_preserva_ester():
    # éster muda a formulação: não pode virar o mesmo grupo do fármaco base
    assert principio("Fosfato sódico de betametasona") == "Fosfato de betametasona"
    assert principio("Dipropionato de betametasona") == "Dipropionato de betametasona"
    assert principio("Acetato de betametasona") == "Acetato de betametasona"
    assert len({principio(x) for x in ["Betametasona", "Fosfato sódico de betametasona",
                                       "Dipropionato de betametasona", "Acetato de betametasona"]}) == 4


def test_ambiguidade_depois_da_normalizacao():
    med = pd.DataFrame({"NOME_MEDICAMENTO_WHODRUG": ["Marevan", "Marevan", "Celestone", "Celestone"],
                        "PRINCIPIOS_ATIVOS_WHODRUG": ["Varfarina sódica", "Varfarina", "Betametasona", "Acetato de betametasona"]})
    assert ambiguos(med) == {"celestone"}  # Marevan: só grafia/sal diferente, não é ambíguo
    u, via = unificar_nomes(pd.Series(["Celestone", "Marevan"]), pd.Series({"Celestone": "Betametasona", "Marevan": "Varfarina"}), ambiguos(med))
    assert list(u) == ["Celestone", "Varfarina"]  # ambíguo: sem certeza, não é atribuído
    assert via["Marevan"] == "dicionário Anvisa"


def test_nome_internacional():
    nomes = pd.Series(["Sertralina", "Sertralina", "Sertraline", "Amlodipino", "Amlodipina", "Amlodipina", "Tramadol", "Tramadol",
                       "Tramadolo", "Zolpidem tartrate", "Zolpidem", "Magnésio", "Magnesia"])
    dic = pd.Series({"X": "Sertralina", "Y": "Amlodipina", "Z": "Tramadol", "W": "Magnésio"})
    u, via = unificar_nomes(nomes, dic)
    assert list(u) == ["Sertralina"] * 3 + ["Amlodipina"] * 3 + ["Tramadol"] * 3 + ["Zolpidem"] * 2 + ["Magnésio", "Magnesia"]
    assert via["Sertraline"] == "nome internacional ou grafia"
    assert via["Zolpidem tartrate"] == "mesma grafia ou sal"


def test_vacinas_sem_versao_e_plataforma():
    u, _ = unificar_nomes(pd.Series(["Comirnaty", "Comirnaty original", "Spikevax", "COVID-19 vaccine NRVV Ad",
                                     "COVID-19 vaccine NRVV Ad (ChAdOx1 nCoV-19)", "Semaglutide"]), pd.Series(dtype=str))
    assert list(u) == ["Comirnaty (Pfizer, versão não especificada)", "Comirnaty original (Pfizer)",
                       "Spikevax (Moderna, versão não especificada)", "COVID-19 vaccine NRVV Ad",
                       "Vacina COVID-19 AstraZeneca (ChAdOx1)", "Semaglutida"]


def test_unificar_nomes():
    dic = pd.Series({"Marevan": "Varfarina sódica", "Ozempic": "Semaglutida"})
    nomes = pd.Series(["Marevan", "Varfarina", "Ozempic", "Acido Folico", "Acido folico", "Acido folico",
                       "Vaxzevria", "COVID-19 vaccine AstraZeneca", "COVID-19 vaccine"])
    u, via = unificar_nomes(nomes, dic)
    assert list(u) == ["Varfarina"] * 2 + ["Semaglutida"] + ["Acido folico"] * 3 \
        + ["Vacina COVID-19 AstraZeneca (ChAdOx1)"] * 2 + ["COVID-19 vaccine"]
    assert via["Marevan"] == "dicionário Anvisa"
    assert via["Vaxzevria"] == "lista revisada"
    assert via["Acido Folico"] == "mesma grafia ou sal"


def test_nome_sem_fabricante_nao_e_agrupado():
    u, _ = unificar_nomes(pd.Series(["COVID-19 vaccine", "Vacina COVID-19 (recombinante)"]), pd.Series(dtype=str))
    assert list(u) == ["COVID-19 vaccine", "Vacina COVID-19 (recombinante)"]


def test_local_de_administracao():
    ts = unificar_termos(pd.Series(["Dor no local de aplicação", "Dor no local de injeção", "Eritema no local de vacinação",
                                    "Dor no local de infusão"]))
    assert list(ts) == ["Dor no local de administração", "Dor no local de administração",
                        "Eritema no local de administração", "Dor no local de infusão"]


def test_slug():
    assert slug("Ácido Valproico 500mg") == "acido-valproico-500mg"


def test_auditoria_cega():
    # sal que é o próprio fármaco não pode virar só o ânion
    assert principio("Sodium chloride") != principio("Potassium chloride")
    # dissódico é sal; éster depois do fármaco vira a forma usual
    assert principio("Fosfato Dissodico de Betametasona") == "Fosfato de betametasona"
    assert principio("Betametasona dipropionato") == "Dipropionato de betametasona"
    # Clopin (clopidogrel), Clopine (clozapina), Clopina (incerta): nenhum se funde
    u, _ = unificar_nomes(pd.Series(["Clopin", "Clopina", "Clopine"]), pd.Series(dtype=str))
    assert list(u) == ["Clopin", "Clopina", "Clopine"]
    # vacina inativada sem fabricante não é atribuída
    u, _ = unificar_nomes(pd.Series(["Vacina adsorvida COVID-19 (inativada)"]), pd.Series(dtype=str))
    assert list(u) == ["Vacina adsorvida COVID-19 (inativada)"]


def test_sem_certeza_nao_funde():
    # marcas parecidas fora do dicionário não se fundem pelo radical
    u, _ = unificar_nomes(pd.Series(["Doren", "Dorene", "Levozin", "Levozine"]), pd.Series(dtype=str))
    assert list(u) == ["Doren", "Dorene", "Levozin", "Levozine"]
    # trihidrato é hidrato; combinação com "+" é normalizada por componente
    assert principio("Amoxicilina trihidrato|Clavulanato de potássio") == principio("Amoxicilina tri-hidratada|Clavulanato de potássio")
    assert principio("Betametasona dipropionato + betametasona fosfato disodico") ==         principio("Fosfato dissodico de betametasona + dipropionato de betametasona")


def test_ambiguo_nao_funde_pelo_radical():
    med = pd.DataFrame({"NOME_MEDICAMENTO_WHODRUG": ["Etoposide", "Etoposide", "Dipirona", "Dipirona"],
                        "PRINCIPIOS_ATIVOS_WHODRUG": ["Fosfato de etoposídeo", "Etoposídeo", "Dipirona", "Cafeína|Dipirona"]})
    dic = pd.Series({"Etoposide": "Fosfato de etoposídeo", "Vepesid": "Etoposídeo", "Dipirona": "Dipirona", "Novalgina": "Dipirona"})
    u, _ = unificar_nomes(pd.Series(["Etoposide", "Vepesid", "Dipirona", "Novalgina"]), dic, ambiguos(med))
    assert list(u) == ["Etoposide", "Etoposídeo", "Dipirona", "Dipirona"]


def test_sal_de_mineral_nao_e_removido():
    assert principio("Sulfato de magnesio") != principio("Magnesio citrato")
    assert principio("Sulfato de potássio") == "Sulfato de potássio"
