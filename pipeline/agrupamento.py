"""Agrupamento de nomes de medicamento (por princípio ativo) e de termos MedDRA equivalentes."""
import re
import unicodedata

import pandas as pd

# Unidade de análise = princípio ativo, como nas agências. O dicionário nome comercial -> princípio vem do
# VigiMed_Medicamentos.csv; SINONIMOS só complementa produtos que faltam nele. Só entra o que é inequívoco:
# "COVID-19 vaccine" (sem fabricante) e "Vacina COVID-19 (recombinante)" (mais de um fabricante) ficam como estão.
SINONIMOS = {
    # "COVID-19 vaccine NRVV Ad" sozinho fica de fora: NRVV Ad é a plataforma de vetor viral, que também inclui a Janssen
    "Vacina COVID-19 AstraZeneca (ChAdOx1)": ["COVID-19 vaccine AstraZeneca", "AstraZeneca COVID-19 vaccine", "Vaxzevria",
                                               "COVID-19 vaccine NRVV Ad (ChAdOx1 nCoV-19)", "COVID-19 vacuna AstraZeneca"],
    "Vacina COVID-19 Janssen": ["COVID-19 vaccine Janssen", "Janssen COVID-19 vaccine"],
    # sem versão no nome: pode ser a original ou uma adaptada, então o grupo diz isso
    "Comirnaty (Pfizer, versão não especificada)": ["Comirnaty", "Pfizer BioNTech COVID-19 vaccine", "Vacuna COVID-19 Pfizer BioNTech",
                                                    "COVID-19 vaccine mRNA (BNT162b2)"],
    "Comirnaty original (Pfizer)": ["Comirnaty original"],
    "Comirnaty bivalente BA.4/BA.5 (Pfizer)": ["Comirnaty bivalente BA.4/BA.5", "Comirnaty Original/Omicron BA.4-5",
                                               "Comirnaty original & omicron BA.4/BA.5",
                                               "Pfizer BioNTech COVID-19 vaccine, bivalent (original and omicron BA.4/5)"],
    "Comirnaty bivalente BA.1 (Pfizer)": ["Comirnaty Original/Omicron BA.1", "Comirnaty bivalente BA.1"],
    # "Vacina adsorvida COVID-19 (inativada)" fica de fora: a descrição não identifica o fabricante
    "CoronaVac": ["CoronaVac"],
    "Spikevax (Moderna, versão não especificada)": ["Spikevax", "COVID-19 vaccine Moderna"],
    # marcas e nomes em inglês fora do dicionário da Anvisa, de princípio ativo único e inequívoco
    "Semaglutida": ["Wegovy", "Rybelsus", "Semaglutide"],
    "Clozapina": ["Leponex"],
    "Tirzepatida": ["Mounjaro"],
    # o dicionário traz só o dipropionato; a bula (Mantecorp) traz dipropionato + fosfato dissódico
    "Dipropionato de betametasona + fosfato de betametasona": ["Diprospan"],
    "Paclitaxel": ["Taxilan"],
}

# Biossimilar com sufixo do FDA ("Rituximab abbs") ou numerado pelo WHODrug ("Infliximab biosimilar 2") e erro de
# grafia do dicionário ("Docetaxol") voltam ao princípio ativo.
BIOSSIMILAR = re.compile(r"\s+(abbs|pvvr|arrx|dyyb|qbtx|biosimilar\s*\d*)$")
GRAFIAS = {"docetaxol": "docetaxel"}
ALIAS = {nome: canon for canon, nomes in SINONIMOS.items() for nome in nomes}

# PTs do MedDRA que só diferem no nome do local de administração (mesmo HLGT "Reações no local de administração").
# Infusão, punção, incisão etc. ficam separados: são situações clínicas diferentes.
LOCAL_ADM = re.compile(r"\bno local d[ae] (aplicação|applicação|injeção|vacinação|administração)\b")

# Sais e hidratos que não mudam o fármaco ("Varfarina sódica" = "Varfarina", "Dipirona monoidratada" = "Dipirona").
# Ésteres ficam: acetato, valerato, (di)propionato mudam a formulação. Fosfato e succinato também ficam, porque às vezes
# são éster ("fosfato sódico de betametasona") e o nome não permite distinguir do sal.
SAIS = re.compile(r"\b(di)?(cloridrato|bromidrato|sulfato|maleato|mesilato|besilato|fumarato|hemitartarato|tartarato|"
                  r"citrato|s[oó]dic[oa]|dis+[oó]dic[oa]|pot[aá]ssic[oa]|c[aá]lcic[oa]|magn[eé]sic[oa]|"
                  r"(mono|di|tri|sesqui|hemi)?\s?-?\s?h?idrat(ad)?[oa]|anidr[oa]|"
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
        p = BIOSSIMILAR.sub("", p)
        p = GRAFIAS.get(p, p)
        if p:
            partes.append(p)
    partes = sorted(set(partes), key=chave)
    return " + ".join(partes).capitalize() if partes else texto


def ambiguos(med):
    """Nomes comerciais que o VigiMed liga a mais de um princípio ativo, contados depois de tirar sal e grafia
    (assim "Varfarina" e "Varfarina sódica" no mesmo nome não geram aviso). `med`: colunas NOME e PRINCIPIOS do WHODrug."""
    k = med.PRINCIPIOS_ATIVOS_WHODRUG.map(lambda p: raiz(chave(principio(p))))
    n = k.groupby(med.NOME_MEDICAMENTO_WHODRUG.map(chave)).nunique()
    return set(n[n > 1].index)


def unificar_nomes(serie, dicionario, ambiguos=frozenset()):
    """Nome comercial -> princípio ativo (dicionário do VigiMed, depois SINONIMOS; sem entrada, o próprio nome).
    Grafias equivalentes do princípio viram uma só, exibida na forma mais frequente.
    `ambiguos`: chaves de nomes com mais de um princípio no dicionário (vale o mais frequente, e o rótulo avisa).
    Devolve (série agrupada, {nome original: como foi agrupado})."""
    # nome que o dicionário liga a mais de um princípio não é atribuído: sem certeza, fica como veio
    dk = {chave(k): v for k, v in dicionario.items() if chave(k) not in ambiguos}
    # o radical só funde com um princípio conhecido do dicionário (Sertraline -> Sertralina);
    # marcas parecidas entre si (Doren x Dorene, Levozin x Levozine) podem ser fármacos diferentes
    conhecidos = {raiz(chave(principio(v))) for v in dicionario.values} | {raiz(chave(principio(c))) for c in SINONIMOS}
    unicos = pd.Series(serie.unique())
    # sem entrada no dicionário: exibe o nome como veio, mas agrupa sem o sal ("Losartana potássica" = "Losartana")
    alvo = unicos.map(lambda x: ALIAS.get(x) or (principio(dk[chave(x)]) if chave(x) in dk else x))
    exatos = {chave(principio(v)) for v in dicionario.values}
    def chave_grupo(orig, x):
        base = chave(principio(x))
        # ambíguo só entra num grupo se já for o nome exato de um princípio (Dipirona); o radical não o funde (Etoposide)
        if chave(orig) in ambiguos and orig not in ALIAS and base not in exatos:
            return "=" + base  # prefixo: não pode colidir com um radical ("etoposideo" -> "etoposide")
        return raiz(base) if raiz(base) in conhecidos else base
    k = pd.Series([chave_grupo(o, x) for o, x in zip(unicos, alvo)])
    peso = serie.value_counts()
    # rótulo: a grafia mais frequente, preferindo a forma em português (Amiodarona, não Amiodarone)
    rot = pd.DataFrame({"k": k, "alvo": alvo, "w": unicos.map(peso)}).groupby(["k", "alvo"]).w.sum().reset_index()
    rot["ingles"] = rot.alvo.str.lower().str.contains(r"(?:ine|one|ane|ide|ate|ole|ene|in)\b", regex=True)
    exibir = rot.sort_values(["ingles", "w"], ascending=[True, False]).drop_duplicates("k").set_index("k").alvo
    mapa = dict(zip(unicos, k.map(exibir)))
    def como(x):
        if x in ALIAS:
            return "lista revisada"
        if chave(x) in ambiguos and chave(principio(x)) != chave(principio(mapa[x])):
            return "ambíguo no dicionário, não atribuído"
        if chave(x) in dk:
            return "dicionário Anvisa"
        # sem dicionário: só sal/grafia, ou precisou do radical (outra língua ou terminação)?
        return "mesma grafia ou sal" if chave(principio(x)) == chave(principio(mapa[x])) else "nome internacional ou grafia"
    via = {x: como(x) for x in unicos}
    return serie.map(mapa), via


def unificar_termos(pts):
    """Soma os PTs de local de aplicação/injeção/vacinação em 'no local de administração'."""
    return pts.str.replace(LOCAL_ADM, "no local de administração", regex=True)
