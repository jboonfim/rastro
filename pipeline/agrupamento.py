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

# Erro de codificação só em parte das linhas da marca: corrige apenas o par (nome, princípio registrado errado).
_FERRO_EV = "Sacarato de óxido férrico"
_ESCOPOLAMINA = "Bromidrato de hiosciamina"
CORRECOES_PAR = {
    ("Noripurum ev", "Hidróxido férrico polimaltose"): _FERRO_EV,
    ("Sacarato de hidroxido ferrico interlabo", "Hidróxido férrico polimaltose"): _FERRO_EV,
    ("Sucrofer", "Complexo succinil-proteína de ferro"): _FERRO_EV,
    ("Tazocin", "Azitromicina"): "Piperacilina|Tazobactam",
    ("Alenia", "Esomeprazol magnésico"): "Budesonida|Formoterol",
    ("Avastin", "Sinvastatina"): "Bevacizumabe",
    ("Avastin", "Atorvastatina cálcica"): "Bevacizumabe",
    ("Tylex", "Paracetamol"): "Fosfato de codeína|Paracetamol",
    ("Tylex", "Maleato de carbinoxamina|Paracetamol|Cloridrato de fenilefrina"): "Fosfato de codeína|Paracetamol",
    ("Prysma", "Omeprazol"): "Eszopiclona",
    ("Gencix", "Carica papaya leaf|Pumice"): "Gencitabina",
    # escopolamina e hiosciamina são fármacos diferentes
    **{(n, _ESCOPOLAMINA): "Escopolamina" for n in ("Escopolamina", "Escopolamina Llorens", "Scopolamin", "Scopolamine", "Hioscina")},
}

# Formulações que não são intercambiáveis com a convencional e que o VigiMed mistura.
_DOXO_LIPO, _ANFO_CL = "Doxorrubicina lipossomal", "Anfotericina B complexo lipídico"
CORRECOES.update({n: _DOXO_LIPO for n in ("Doxopeg", "Clorhidrato de doxorrubicina liposomal")})
CORRECOES.update({n: _ANFO_CL for n in ("Abelcet", "Ampholip", "Anfotericina b complejo lipidico", "Anfotericina b complejo lipidico imedic")})

# Marcas brasileiras com parte das linhas (ou todas) codificadas com outro fármaco no VigiMed. Conferidas em bula ou pelo
# fabricante, via e indicação das próprias notificações. Vale para a marca inteira.
CORRECOES.update({
    "Tridil": "Nitroglicerina", "Aramin": "Metaraminol", "Neozine": "Levomepromazina", "Levozine": "Levomepromazina",
    "Allegra": "Fexofenadina", "Tapazol": "Metimazol", "Rubidox": "Doxorrubicina", "Taxilan": "Paclitaxel",
    "Flusan": "Fluoruracila", "Evolox": "Ifosfamida", "Oxa": "Oxaliplatina", "Exodus": "Escitalopram", "Deller": "Desvenlafaxina",
    "Dual": "Duloxetina", "Revoc": "Fluvoxamina", "Luvox": "Fluvoxamina", "Paxil": "Paroxetina", "Zetron": "Bupropiona",
    "Lorax": "Lorazepam", "Antara": "Levetiracetam", "Neural": "Lamotrigina", "Neurontin": "Gabapentina", "Riss": "Risperidona",
    "Cinetol": "Biperideno", "Stalevo": "Carbidopa|Entacapona|Levodopa", "Clenil": "Dipropionato de beclometasona",
    "Corus": "Losartana", "Clopin": "Clopidogrel", "Trezor": "Rosuvastatina", "Diamicron": "Gliclazida", "Rapilin": "Insulina asparte",
    "Zavesca": "Miglustate", "Sumax": "Sumatriptana", "Fastfen": "Sufentanila", "Morfin": "Morfina", "Ketamin": "Escetamina",
    "Bextra": "Parecoxibe", "Revange": "Paracetamol|Tramadol", "Foxis": "Celecoxibe", "Alivium": "Ibuprofeno", "Advil": "Ibuprofeno",
    "Flanax": "Naproxeno", "Novalgin": "Dipirona", "Colchis": "Colchicina", "Duoflam": "Dipropionato de betametasona + fosfato de betametasona",
    "Maxcef": "Cefepima", "Clocef": "Cefepima", "Keflin": "Cefalotina", "Mefex": "Axetil cefuroxima", "Vancomin": "Vancomicina",
    "Vancomic": "Vancomicina", "Spox": "Polimixina B", "Unasyn": "Ampicilina|Sulbactam", "Novamox": "Amoxicilina|Clavulanato de potássio",
    "Benzetacil": "Benzilpenicilina benzatina", "Pantozol": "Pantoprazol", "Digesan": "Bromoprida", "Digestina": "Bromoprida",
    "Floratil": "Saccharomyces boulardii", "Proctyl": "Cinchocaína|Policresuleno", "Flebogamma": "Imunoglobulina humana",
    "Timoglobulina": "Imunoglobulina de coelho anti-timócitos humanos", "Dysport": "Toxina botulínica a",
    "Daflon": "Diosmina|Hesperidina", "Diosmin": "Diosmina|Hesperidina", "Perivasc": "Diosmina|Hesperidina",
    "Selene": "Acetato de ciproterona|Etinilestradiol", "Ocupress": "Dorzolamida", "Doss": "Colecalciferol", "Biomag": "Sibutramina",
    "Parinex": "Heparina", "Varivax": "Vacina varicela-zóster atenuada (Oka/Merck)",
    "Blue patente v": "Patent blue v ci 42051 e131", "Patent blue v": "Patent blue v ci 42051 e131",
    # nome genérico no campo do medicamento, princípio registrado com um componente a mais ou trocado
    "Levotiroxina": "Levotiroxina", "Iohexol": "Ioexol", "Midodrine": "Midodrina",
    "Albecet": _ANFO_CL, "Ambisom": "Anfotericina B liposomal",
})
# Flagyl existe com e sem nistatina (creme vaginal): só corrige quando a apresentação informada é oral ou injetável
CORRECOES_PAR["Flagyl", "Metronidazol|Nistatina"] = "Metronidazol"
EXIGE_APRESENTACAO = {("Flagyl", "Metronidazol|Nistatina"): re.compile(
    r"^(?!.*(?:vagin|creme|cream)).*(?:comprim|tablet|\boral\b|\binj|bolsa|endoven|intraven|\b[ei]v\b|500 ?mg/100 ?ml)", re.I | re.S)}
CORRECOES_PAR["Benadryl", "Acrivastine"] = "Difenidramina"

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
# Sais, variantes de grafia e pró-fármacos revisados à mão que contam como o mesmo fármaco. Lista explícita: uma regra
# genérica juntaria o que não deve (benzoato de sódio, decanoato de haloperidol, palmitato de paliperidona).
UNIR = {
    # grafia
    "oxacilina": ["oxacillin"], "bupivacaína": ["bupivacaine"], "risanquizumabe": ["risankizumab"], "lisdexanfetamina": ["lisdexamfetamine"],
    "hidroxicloroquina": ["hydroxychloroquine"], "piperacilina": ["piperacillin"], "vimblastina": ["vinblastine"],
    "varfarina": ["warfarin"], "certolizumabe pegol": ["certolizumab"], "anlodipino": ["amlodipine"],
    "levofloxacino": ["levofloxacino , levofloxacino"], "formoterol": ["formoterol , de formoterol"],
    "benzilpenicilina benzatina": ["benzilpenicilina benzatina, penicilina g benzatina"],
    "anfotericina b": ["amfotericina b", "amphotericin b deoxycholate"],
    "doxorrubicina lipossomal": ["pegylated liposomal doxorubicin", "liposomal doxorubicin", "doxorrubicina lipossomal peguilado"],
    "isavuconazônio": ["isavuconazole"], "clavulanato de potássio": ["ácido clavulânico"], "salbutamol": ["salbutamol micronizado"],
    "condroitina": ["condroitina de sódio"], "vacina pneumocócica conjugada 10v": ["vacina pneumocócica 10v"],
    # escetamina e dextrocetamina são dois nomes do isômero S(+)
    "escetamina": ["dextrocetamina"], "goserrelina": ["acetato de gosserrelina"],
    # o sal faz parte do nome do fármaco
    "fumarato de dimetila": ["dimetila"], "sulfato ferroso": ["ferroso"],
    "sulfato de magnésio": ["sulfato de magnésio heptaidratado"], "folinato de cálcio": ["ácido folínico"],
    # sais
    "ribociclibe": ["succinato de ribociclibe"], "quetiapina": ["hemifumarato de quetiapina", "quetiapine"],
    "primaquina": ["fosfato de primaquina"], "cloroquina": ["difosfato de cloroquina"],
    "ciprofloxacino": ["lactato de ciprofloxacino"], "clopidogrel": ["bissulfato de clopidogrel"],
    "metoprolol": ["succinato de metoprolol"], "escitalopram": ["oxalato de escitalopram"],
    "milrinona": ["lactato de milrinona"], "haloperidol": ["haloperidol lactate"],
    "claritromicina": ["clarithromycin lactobionate"], "niraparibe": ["tosilato de niraparibe"],
    "ruxolitinibe": ["fosfato de ruxolitinibe"], "desvenlafaxina": ["succinato de desvenlafaxina"],
    "sorafenibe": ["tosilato de sorafenibe"], "nintedanibe": ["esilato de nintedanibe"],
    "oseltamivir": ["fosfato de oseltamivir"], "palbociclibe": ["palbociclib isethionate"],
    "rivastigmina": ["hidrogenotartarato de rivastigmina"], "dapagliflozina": ["dapagliflozina propanodiol"],
    "bisoprolol": ["hemifumarato de bisoprolol"], "metaraminol": ["bitartarato de metaraminol"],
    "darunavir": ["etanolato de darunavir", "propilenoglicolato de darunavir"], "trametinibe": ["dimetilsulfóxido de trametinibe"],
    "cabozantinibe": ["cabozantinibe s-malato"], "eltrombopague": ["eltrombopague olamina"],
    "edoxabana": ["tosilato de edoxabana"], "sunitinibe": ["malato de sunitinibe"], "tafenoquina": ["succinato de tafenoquina"],
    "siponimode": ["ácido fumárico siponimode"], "lapatinibe": ["ditosilato de lapatinibe"],
    "alogliptina": ["benzoato de alogliptina"], "cobimetinibe": ["hemifumarato de cobimetinibe"],
    "talazoparibe": ["tosilato de talazoparibe"], "sitagliptina": ["fosfato de sitagliptina"],
    "sumatriptana": ["succinato de sumatriptana"], "solifenacina": ["succinato de solifenacina"],
    "rizatriptana": ["benzoato de rizatriptana"], "perindopril": ["perindopril arginina", "perindopril erbumina"],
    "montelucaste": ["montelucaste de sódio"], "biperideno": ["lactato de biperideno"],
    "nafazolina": ["nitrato de nafazolina"], "clorexidina": ["gliconato de clorexidina"], "doxiciclina": ["hiclato de doxiciclina"],
    "tofacitinibe": ["tofacitinib aspartate"], "vortioxetina": ["vortioxetine lactate"], "periciazina": ["periciazine mesilate"],
    "tafamidis": ["tafamidis meglumina"], "cetorolaco": ["trometamol cetorolaco"], "sultamicilina": ["tosilato de sultamicilina"],
    "diclofenaco": ["diclofenaco , diclofenaco de potássio", "diclofenaco de potássio", "diclofenaco dietilamônio",
                    "resinato de diclofenaco", "diclofenaco colestiramina", "diclofenaco epolamina"],
    "octreotida": ["acetato de octreotida"], "lanreotida": ["acetato de lanreotida"], "icatibanto": ["acetato de icatibanto"],
    "degarelix": ["acetato de degarelix"], "leuprorrelina": ["acetato de leuprorrelina"],
    "terlipressina": ["acetato de terlipressina"], "glatirâmer": ["acetato de glatirâmer"], "caspofungina": ["acetato de caspofungina"],
    # pró-fármacos de mesmo efeito; corticoides de depósito e os demais ésteres continuam separados
    "clindamicina": ["fosfato de clindamicina", "palmitato de clindamicina"], "dexametasona": ["fosfato de dexametasona"],
    "metronidazol": ["benzoilmetronidazol"], "etoposídeo": ["fosfato de etoposídeo"],
    "abiraterona": ["acetato de abiraterona"], "fludarabina": ["fosfato de fludarabina"],
}
# Excipientes que o WHODrug lista junto do princípio, e glicose que só torna a bupivacaína hiperbárica.
SO_EXCIPIENTE = {"iobitridol": {"calcium edetate", "trometamol", "edetato de cálcio"}, "gadoteridol": {"calteridol calcium", "calteridol", "trometamol"},
                 "bupivacaína": {"glicose"}}

# PTs do MedDRA que só diferem no nome do local de administração (mesmo HLGT "Reações no local de administração").
# Infusão, punção, incisão etc. ficam separados: são situações clínicas diferentes.
LOCAL_ADM = re.compile(r"\bno local d[ae] (aplicação|applicação|injeção|vacinação|administração)\b")

# Sais e hidratos que não mudam o fármaco ("Varfarina sódica" = "Varfarina", "Dipirona monoidratada" = "Dipirona").
# Ésteres ficam: acetato, valerato, (di)propionato mudam a formulação. Fosfato, succinato e outros só saem quando estão
# em UNIR, porque às vezes são éster ("fosfato sódico de betametasona") e o nome não permite distinguir do sal.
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


def _dobra(p):
    """Radical com grafia internacional: vancomycin = vancomicina, phenytoin = fenitoina."""
    k = raiz(chave(p))
    return k if any(w in NAO_FUNDIR for w in k.split()) else re.sub("y", "i", k.replace("ph", "f").replace("th", "t"))


_UNIR = {_dobra(v): canon for canon, vs in UNIR.items() for v in [canon, *vs]}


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
        if SO_ANION.match(p) or SO_MINERAL.match(chave(p)) or original in ("fumarato ferroso", "ferrous fumarate"):
            p = original
        p = ESTER_DEPOIS.sub(r"\2 de \1", p)
        p = BIOSSIMILAR.sub("", p).strip()
        if BIOLOGICO.search(p):
            p = SUFIXO_FDA.sub("", p)
        p = GRAFIAS.get(p, p)
        p = _UNIR.get(_dobra(p), p)
        if p:
            partes.append(p)
    partes = sorted(set(partes), key=chave)
    for farmaco, extras in SO_EXCIPIENTE.items():
        if farmaco in partes and all(x == farmaco or x in extras for x in partes):
            partes = [farmaco]
    return " + ".join(partes).capitalize() if partes else texto


def _grupo(p):
    """Chave de agrupamento: princípio sem sal, com radical e grafia internacional (vancomycin = vancomicina)."""
    return _dobra(principio(p))


def _ingles(s):
    return s.str.lower().str.contains(r"(?:ine|one|ane|ide|ate|ole|ene|in|um)\b", regex=True)


def agrupar(nomes, principios, apresentacoes=None):
    """Linha a linha: nome comercial e princípio registrado -> grupo (rótulo) e como entrou nele.
    Prioridade: correção revisada > princípio registrado > lista de nomes inequívocos > o próprio nome.
    apresentacoes: forma, via e concentração da linha, usadas nas correções de EXIGE_APRESENTACAO."""
    p = principios.fillna("").str.strip()
    tem = ~p.isin(["", "None"])
    corr = nomes.map(CORRECOES)
    ap = [""] * len(nomes) if apresentacoes is None else apresentacoes.fillna("")
    par = [CORRECOES_PAR.get(x) if x not in EXIGE_APRESENTACAO or EXIGE_APRESENTACAO[x].search(a) else None
           for x, a in zip(zip(nomes, p), ap)]
    corr = corr.where(corr.notna(), pd.Series(par, index=nomes.index, dtype=object))
    # onde o registro já está certo não há correção a contar
    pares = {(c, x) for c, x in zip(corr[corr.notna()], p[corr.notna()])}
    iguais = {(c, x) for c, x in pares if x not in ("", "None") and _grupo(c) == _grupo(x)}
    corr = corr.where(pd.Series([(c, x) not in iguais for c, x in zip(corr, p)], index=nomes.index))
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
    rotulo = base.map(lambda x: ROTULOS.get(x) or (x if "|" not in x and chave(principio(x)) == chave(x) else principio(x)))
    tab = pd.DataFrame({"k": chaves, "r": rotulo}).value_counts().reset_index(name="w")
    tab["en"] = _ingles(tab.r)
    exibir = tab.sort_values(["en", "w"], ascending=[True, False]).drop_duplicates("k").set_index("k").r
    exibir = exibir.replace({"Anfotericina b": "Anfotericina B", "Anfotericina b complexo lipídico": _ANFO_CL})
    return chaves.map(exibir), via


def unificar_termos(pts):
    """Soma os PTs de local de aplicação/injeção/vacinação em 'no local de administração'."""
    return pts.str.replace(LOCAL_ADM, "no local de administração", regex=True)
