"""Agrupamento de nomes de medicamento (por princípio ativo) e de termos MedDRA equivalentes."""
import re
import unicodedata

import pandas as pd

# Unidade de análise = princípio ativo, como nas agências. Cada linha de medicamento vai para o princípio ativo
# registrado nela pela codificação WHODrug do VigiMed (99,5% das linhas suspeitas têm o campo), não para o que o
# nome comercial costuma ser: assim um mesmo nome usado para fármacos diferentes (Taxilan: paclitaxel e perazina)
# não é forçado num grupo só.

# Codificação do VigiMed comprovadamente errada, corrigida pela bula. Vale sobre o princípio registrado.
CORRECOES = {
    # ácido gadotérico (gadoterato de meglumina), não gadobenato: bula Guerbet e ficha regulatória do Clariscan
    "Dotarem": "Gadoterato de meglumina",
    "Clariscan": "Gadoterato de meglumina",
    # o VigiMed traz só o dipropionato; a bula (Mantecorp) traz dipropionato + fosfato dissódico
    "Diprospan": "Dipropionato de betametasona + fosfato de betametasona",
}

# Linha sem princípio registrado: nomes inequívocos que apontam um único produto.
# "COVID-19 vaccine" (sem fabricante) e "Vacina COVID-19 (recombinante)" (mais de um fabricante) ficam como estão.
SINONIMOS = {
    "Vacina COVID-19 VVNR Ad (ChAdOx1 nCoV-19)": ["COVID-19 vaccine AstraZeneca", "AstraZeneca COVID-19 vaccine", "Vaxzevria",
                                                   "COVID-19 vaccine NRVV Ad (ChAdOx1 nCoV-19)", "COVID-19 vacuna AstraZeneca"],
    "Semaglutida": ["Wegovy", "Rybelsus", "Semaglutide", "Ozempic"],
    "Clozapina": ["Leponex"],
    "Tirzepatida": ["Mounjaro"],
}
ALIAS = {nome: canon for canon, nomes in SINONIMOS.items() for nome in nomes}

# Nome de exibição de princípios cuja denominação técnica não é como o produto é conhecido.
ROTULOS = {
    "Vacina COVID-19 VVNR Ad (ChAdOx1 nCoV-19)": "Vacina COVID-19 AstraZeneca (ChAdOx1)",
    "Vacina COVID-19 inativada (Vero) CZ02": "CoronaVac (vacina COVID-19 inativada)",
    "Vacina COVID-19 VVNR Ad26 (JNJ 78436735)": "Vacina COVID-19 Janssen (Ad26)",
    "Tozinameran": "Comirnaty (tozinamerana, Pfizer)",
}

# Biossimilar com sufixo do FDA ("Rituximab abbs") ou numerado pelo WHODrug ("Infliximab biosimilar 2") e erro de
# grafia do dicionário ("Docetaxol") voltam ao princípio ativo.
BIOSSIMILAR = re.compile(r"\s+(biosimilar\s*\d*)$")
# sufixo de 4 letras do FDA só existe em biológico ("Adalimumab adaz", "Trastuzumab deruxtecan nxki")
SUFIXO_FDA = re.compile(r"(?<=\S)\s+(?!alfa|beta|gama|zeta)[a-z]{4}$")
BIOLOGICO = re.compile(r"ma[bv]e?\b|cept\b|ase\b|ase\s")
GRAFIAS = {"docetaxol": "docetaxel", "propomol": "propofol", "metamizol": "dipirona", "metamizole": "dipirona",
           "metamizol de magnésio": "dipirona", "metamizol de magnesio": "dipirona", "dextrosa": "glicose", "dextrose": "glicose",
           # carbonato de sódio é o tampão do pó para injeção, não um segundo princípio
           "meropenem carbonate": "meropenem",
           "ketoprofen": "cetoprofeno", "metotrexato de sódio": "metotrexato", "metotrexato de sodio": "metotrexato",
           "diclofenaco de sódio": "diclofenaco", "diclofenaco de sodio": "diclofenaco",
           # ácido gadotérico e gadoterato de meglumina são o mesmo contraste (rotulagem Anvisa do Clariscan)
           "ácido gadotérico": "gadoterato de meglumina", "acido gadoterico": "gadoterato de meglumina",
           "gadoteric acid": "gadoterato de meglumina"}
# PTs do MedDRA que só diferem no nome do local de administração (mesmo HLGT "Reações no local de administração").
# Infusão, punção, incisão etc. ficam separados: são situações clínicas diferentes.
LOCAL_ADM = re.compile(r"\bno local d[ae] (aplicação|applicação|injeção|vacinação|administração)\b")

# Sais e hidratos que não mudam o fármaco ("Varfarina sódica" = "Varfarina", "Dipirona monoidratada" = "Dipirona").
# Ésteres ficam: acetato, valerato, (di)propionato mudam a formulação. Fosfato e succinato também ficam, porque às vezes
# são éster ("fosfato sódico de betametasona") e o nome não permite distinguir do sal.
SAIS = re.compile(r"\b(di)?(cloridrato|bromidrato|sulfato|maleato|mesilato|besilato|fumarato|hemitartarato|tartarato|"
                  r"citrato|s[oó]dic[oa]|dis+[oó]dic[oa]|pot[aá]ssic[oa]|c[aá]lcic[oa]|magn[eé]sic[oa]|"
                  r"(mono|di|tri|tetra|penta|hexa|hepta|sesqui|hemi|hemipenta|hemiepta)?\s?-?\s?h?idrat(ad)?[oa]|anidr[oa]|s[oó]dic[aá]|"
                  # os mesmos sais em inglês
                  r"hydrochloride|hydrobromide|sulfate|sulphate|maleate|mesylate|besylate|fumarate|tartrate|citrate|sodium|"
                  r"potassium|(mono|di|tri)?hydrate|anhydrous)\b")


# Palavras que a regra de radical juntaria por engano. "Magnesia" é leite de magnésia (hidróxido), não "Magnésio".
# Clopin é clopidogrel (Aché), Clopine é clozapina (TGA) e Clopina não tem identidade confirmada: nenhum se funde.
NAO_FUNDIR = {"magnesia", "clopin", "clopina", "clopine"}

# Quando o "sal" é o próprio fármaco (cloreto de sódio x cloreto de potássio), tirar o cátion deixaria só o ânion.
SO_ANION = re.compile(r"^(chloride|cloreto|bicarbonate|bicarbonato|carbonate|carbonato|phosphate|fosfato|citrate|"
                      r"lactate|lactato|gluconate|gluconato|iodide|iodeto|acetate|acetato)( de)?$")

# Idem quando sobra só o mineral: sulfato de magnésio e citrato de magnésio são fármacos diferentes.
SO_MINERAL = re.compile(r"^(magnesio|potassio|calcio|sodio|zinco|ferro|litio|magnesium|potassium|calcium|sodium|zinc|"
                        r"iron|lithium)$")

# Éster depois do fármaco ("Betametasona dipropionato") vira a forma usual ("Dipropionato de betametasona").
ESTER_DEPOIS = re.compile(r"^(\S+) (acetato|valerato|dipropionato|propionato|fosfato|succinato|butirato|furoato)$")


def raiz(k):
    """Radical de cada palavra sem a vogal final, para juntar o mesmo fármaco em português, inglês, italiano e espanhol:
    sertraline / sertralina, cefazolin / cefazolina, tramadolo / tramadol, amlodipino / amlodipina.
    Revisado à mão sobre as 358 fusões que isso causa nos dados atuais (só 'magnesia' ficou de fora)."""
    return " ".join(t if t in NAO_FUNDIR else re.sub(r"(?<=[a-z]{4})[aeo]$", "", t) for t in k.split())


def chave(s):
    """Mesma grafia ignorando maiúsculas, acentos e pontuação (ex.: 'Acido Folico' = 'Acido folico')."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def principio(texto):
    """Princípio(s) ativo(s) sem sal, em ordem alfabética: 'Cloridrato de X|Y sódica' -> 'X + Y'."""
    partes = []
    for p in re.split(r"[|+]", texto):
        original = re.sub(r"\s+", " ", p.lower()).strip()
        p = SAIS.sub(" ", p.lower())
        p = re.sub(r"^\s*(de|do|da)\s+", "", re.sub(r"\s+", " ", p).strip())
        if SO_ANION.match(p) or SO_MINERAL.match(chave(p)):
            p = original
        p = ESTER_DEPOIS.sub(r"\2 de \1", p)
        p = BIOSSIMILAR.sub("", p).strip()
        if BIOLOGICO.search(p):
            p = SUFIXO_FDA.sub("", p)
        p = GRAFIAS.get(p, p)
        if p:
            partes.append(p)
    partes = sorted(set(partes), key=chave)
    return " + ".join(partes).capitalize() if partes else texto


def _grupo(p):
    """Chave de agrupamento: princípio sem sal, com radical e grafia internacional (vancomycin = vancomicina)."""
    k = raiz(chave(principio(p)))
    return k if any(w in NAO_FUNDIR for w in k.split()) else re.sub("y", "i", k.replace("ph", "f").replace("th", "t"))


def _ingles(s):
    return s.str.lower().str.contains(r"(?:ine|one|ane|ide|ate|ole|ene|in|um)\b", regex=True)


def agrupar(nomes, principios):
    """Linha a linha: nome comercial e princípio registrado -> grupo (rótulo) e como entrou nele.
    Prioridade: correção revisada > princípio registrado > lista de nomes inequívocos > o próprio nome."""
    p = principios.fillna("").str.strip()
    tem = ~p.isin(["", "None"])
    corr = nomes.map(CORRECOES)
    base = corr.fillna(p.where(tem)).fillna(nomes.map(ALIAS)).fillna(nomes)
    via = pd.Series("princípio ativo registrado", index=nomes.index)
    via[corr.notna()] = "correção pela bula"
    via[corr.isna() & ~tem] = "sem princípio registrado: " + nomes[corr.isna() & ~tem].map(lambda x: "lista revisada" if x in ALIAS else "nome como veio")
    unicos = base.drop_duplicates()
    conhecidos = {_grupo(x) for x in base[tem | corr.notna()].drop_duplicates()}
    # sem princípio registrado, o nome comercial só entra num grupo se for o próprio princípio (Doren x Dorene não se fundem)
    sem = set(base[~tem & corr.isna()])
    k = {x: (_grupo(x) if x not in sem or _grupo(x) in conhecidos else "=" + chave(x)) for x in unicos}
    chaves = base.map(k)
    rotulo = base.map(lambda x: ROTULOS.get(x) or (x if chave(principio(x)) == chave(x) else principio(x)))
    tab = pd.DataFrame({"k": chaves, "r": rotulo}).value_counts().reset_index(name="w")
    tab["en"] = _ingles(tab.r)
    exibir = tab.sort_values(["en", "w"], ascending=[True, False]).drop_duplicates("k").set_index("k").r
    return chaves.map(exibir), via


def unificar_termos(pts):
    """Soma os PTs de local de aplicação/injeção/vacinação em 'no local de administração'."""
    return pts.str.replace(LOCAL_ADM, "no local de administração", regex=True)
