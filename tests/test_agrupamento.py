import pandas as pd

from pipeline.agrupamento import agrupar, principio, slug, unificar_termos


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
    # Clopin (clopidogrel), Clopine (clozapina), Clopina (incerta): sem princípio registrado, nenhum se funde
    u, _ = agrupar(pd.Series(["Clopin", "Clopina", "Clopine"]), pd.Series([None] * 3))
    assert list(u) == ["Clopin", "Clopina", "Clopine"]


def test_sem_certeza_nao_funde():
    # marcas parecidas fora do dicionário não se fundem pelo radical
    u, _ = agrupar(pd.Series(["Doren", "Dorene", "Levozin", "Levozine"]), pd.Series([None] * 4))
    assert list(u) == ["Doren", "Dorene", "Levozin", "Levozine"]
    # trihidrato é hidrato; combinação com "+" é normalizada por componente
    assert principio("Amoxicilina trihidrato|Clavulanato de potássio") == principio("Amoxicilina tri-hidratada|Clavulanato de potássio")
    assert principio("Betametasona dipropionato + betametasona fosfato disodico") ==         principio("Fosfato dissodico de betametasona + dipropionato de betametasona")




def test_sal_de_mineral_nao_e_removido():
    assert principio("Sulfato de magnesio") != principio("Magnesio citrato")
    assert principio("Sulfato de potássio") == "Sulfato de potássio"


def test_grupo_vem_do_principio_registrado_na_linha():
    nomes = pd.Series(["Taxilan", "Taxilan", "Remicade", "Vancomicina", "Vancomycin", "Meropenem", "Meronem", "Humira"])
    princ = pd.Series(["Paclitaxel", "Perazine dimalonate", "Infliximabe", "Cloridrato de vancomicina", "Vancomycin",
                       "Meropenem sodium carbonate", "Meropeném tri-hidratado", "Adalimumab adaz"])
    u, via = agrupar(nomes, princ)
    assert u[0] != u[1]  # mesmo nome, fármacos diferentes
    assert u[3] == u[4] == "Vancomicina"
    assert u[5] == u[6]
    assert u[7] == "Adalimumab"
    assert set(via) == {"princípio ativo registrado"}


def test_correcao_pela_bula():
    u, via = agrupar(pd.Series(["Dotarem", "Clariscan"]), pd.Series(["Gadobenato de dimeglumina", "Gadobenato de dimeglumina"]))
    assert list(u) == ["Gadoterato de meglumina"] * 2
    assert via[0] == "correção pela bula"


def test_sem_principio_usa_lista_ou_nome():
    u, via = agrupar(pd.Series(["Ozempic", "Semaglutida", "Xpto"]), pd.Series([None, "Semaglutida", None]))
    assert list(u) == ["Semaglutida", "Semaglutida", "Xpto"]
    assert via[0].endswith("lista revisada")


def test_sais_hidratos_e_grafias():
    assert principio("Furosemida sodicá") == "Furosemida"
    assert principio("Ceftriaxona dissódica hemieptaidratada") == "Ceftriaxona"
    assert principio("Metamizol de magnésio") == "Dipirona"
    assert principio("Lithium carbonate") == "Lithium carbonate"
    assert principio("Docetaxol") == principio("Docetaxel tri-hidratado")


def test_aliases_da_reauditoria():
    assert principio("Ketoprofen") == principio("Cetoprofeno")
    assert principio("Metotrexato de sódio") == principio("Metotrexato")
    assert principio("Ácido gadotérico") == "Gadoterato de meglumina"
    # sal que é o próprio fármaco fica; "alfa"/"beta" fazem parte da denominação
    assert principio("Benzoato de sódio") == "Benzoato de sódio"
    assert principio("Aflibercept beta") == "Aflibercept beta"
    assert "alfa" in principio("Daratumumab|Vorhyaluronidase alfa")
