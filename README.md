# Rastro

Detecção de sinais de segurança de medicamentos com os dados abertos do **VigiMed**, o sistema de notificação de eventos adversos da Anvisa.

Para cada par medicamento × evento adverso, o Rastro monta uma tabela 2×2 sobre todas as notificações e calcula três medidas de desproporcionalidade usadas por agências reguladoras: **PRR**, **ROR** e **IC bayesiano (BCPNN)**. O resultado é um site estático onde é possível buscar um medicamento, ver quais eventos aparecem mais do que o esperado e abrir o cálculo de cada sinal.

> Um sinal estatístico é uma hipótese a investigar. Não prova causalidade e não substitui a avaliação da Anvisa.

## Números da base atual

| | |
|---|---|
| Notificações analisadas | 348.571 |
| Medicamentos (agrupados por princípio ativo) | 1.169 |
| Pares com sinal pelo critério de Evans | 34.310 |
| Pares confirmados pelos três métodos | 29.082 |

Os dados são atualizados todo mês por GitHub Actions (`.github/workflows/atualizar.yml`): baixa os CSVs da Anvisa, roda os testes, gera os dados e confere o resultado. Se alguma conferência falhar, nada é publicado e o site fica com os dados do mês anterior.

## Como rodar

Requer Python 3.11 ou mais recente.

```bash
pip install -r requirements-dev.txt
```

**1. Dados.** Baixe os três arquivos do VigiMed no [diretório oficial de dados abertos da Anvisa](https://dados.anvisa.gov.br/dados/) e coloque em `documentos/`:

```
documentos/VigiMed_Notificacoes.csv
documentos/VigiMed_Reacoes.csv
documentos/VigiMed_Medicamentos.csv
```

Os CSVs não estão no repositório: o de notificações passa de 100 MB, o limite do GitHub.

**2. Testes.**

```bash
python -m pytest
```

**3. Gerar os dados do site** (leva alguns minutos):

```bash
python -m pipeline.gerar
```

Os arquivos saem em `site/data/`.

**4. Abrir o site.** Ele lê os JSON por `fetch`, então precisa de um servidor local:

```bash
cd site
python -m http.server 8000
```

Depois abra http://localhost:8000.

## Estrutura

```
pipeline/
  medidas.py       PRR, ROR, qui-quadrado e IC bayesiano: as fórmulas, isoladas
  agrupamento.py   nome comercial -> princípio ativo, sais e termos MedDRA equivalentes
  dados.py         leitura dos CSVs do VigiMed
  gerar.py         monta os JSON do site (ponto de entrada)
tests/             testes das fórmulas e dos agrupamentos
site/              front estático (HTML, CSS e JS, sem build)
logo/              marca em SVG, PNG, PDF e ícones
```

## Método

### Universo

Notificações únicas que têm ao menos um medicamento **suspeito** e uma reação. O papel de cada medicamento vem do `VigiMed_Medicamentos.csv`, uma linha por medicamento. Entra só o papel "Suspeito", o mesmo critério do painel de Farmacovigilância da Anvisa. Interação, concomitantes e medicamentos não administrados ficam de fora. Ficam de fora também as 14.378 notificações sem nenhum medicamento suspeito [6].

### Agrupamentos

**Medicamentos por princípio ativo.** A unidade de análise é o princípio ativo. Sal e éster ficam no nome do grupo quando a notificação os informa. Cada nome citado na notificação entra num grupo por uma destas regras, todas em `pipeline/agrupamento.py`:

| Regra | O que faz | Exemplo |
|---|---|---|
| Dicionário Anvisa | nome comercial → princípio ativo, como registrado no `VigiMed_Medicamentos.csv` | Marevan → Varfarina |
| Ambíguo, não atribuído | o VigiMed liga o nome a mais de um princípio, mesmo depois de tirar sal e grafia; sem certeza, o nome fica como veio e não entra em nenhum grupo, nem pelo radical, a menos que seja o nome exato de um princípio | Alenia, Insulin |
| Mesma grafia ou sal | ignora maiúsculas, acentos, sais e hidratos | Dipirona monoidratada → Dipirona |
| Nome internacional ou grafia | mesmo princípio em outra língua ou terminação, só quando bate com um princípio ativo conhecido do dicionário; marcas parecidas entre si (Doren e Dorene) não se fundem | Sertraline → Sertralina |
| Lista revisada | produtos fora do dicionário, só quando o nome é inequívoco | Wegovy → Semaglutida |

Ésteres **não** são removidos, porque mudam a formulação: dipropionato de betametasona, acetato de betametasona e betametasona são grupos diferentes. Fosfato e succinato também ficam, porque o nome não permite distinguir sal de éster. Vacinas sem versão no nome ("Comirnaty", "Spikevax") viram "versão não especificada". Nome que não identifica o produto com certeza não é atribuído: "COVID-19 vaccine NRVV Ad" sem o vetor, "Vacina adsorvida COVID-19 (inativada)" sem fabricante e marcas parecidas de fármacos diferentes (Clopin é clopidogrel, Clopine é clozapina) ficam como vieram. Quando o sal é o próprio fármaco (cloreto de sódio, cloreto de potássio, sulfato de magnésio), ele não é removido.

**Termos MedDRA (agrupamento analítico).** Termos que só diferem no nome do local (dor no local de aplicação, de injeção ou de vacinação) pertencem ao mesmo HLGT e são somados como "no local de administração", para triagem de reações locais. Os PTs originais e a contagem de cada um ficam visíveis no relatório. Infusão, punção e incisão ficam separados.

O site mostra, em cada medicamento e em cada evento, quais nomes e termos foram agrupados, quantas notificações cada um tem e por qual regra entrou.

### Medidas e critérios de sinal

| Medida | Fórmula | Sinal quando |
|---|---|---|
| PRR | [a/(a+b)] ÷ [c/(c+d)] | PRR ≥ 2, χ² de Yates ≥ 4 e a ≥ 3 (Evans) [1] |
| ROR | (a·d) ÷ (b·c), IC 95% log-normal | limite inferior > 1 [2, 3] |
| IC | log₂[(a+0,5) ÷ (E+0,5)], E = (a+b)(a+c)/N | IC025 > 0, aproximação analítica [4, 5] |

Só entram medicamentos com 20 notificações ou mais e pares com 3 casos ou mais. Pares com célula zero na tabela (b = 0 ou c = 0) ficam de fora, porque PRR e ROR não têm valor definido.

O consenso (0 a 3) é o número de métodos que apontam sinal. "Sinal confirmado" significa 3 de 3.

### Validação

Antes de confiar no método, testamos sinais já conhecidos na literatura e em bula:

| Medicamento | Evento | Casos | Métodos |
|---|---|---|---|
| Semaglutida | Pancreatite | 72 | 3/3 |
| Liraglutida | Pancreatite | 33 | 3/3 |
| Liraglutida | Colelitíase | 21 | 3/3 |
| Semaglutida | Náusea | 413 | 3/3 |
| Isotretinoína | Olho seco | 9 | 3/3 |
| Clozapina | Neutropenia | 8 | 3/3 |
| Varfarina | Hemorragia | 153 | 3/3 |
| Metformina | Diarreia | 120 | 3/3 |
| Dipirona | Agranulocitose | 13 | 3/3 |

Os nove fecham. Essa tabela é conferida a cada atualização mensal: se um destes sinais cair abaixo de 2/3, a atualização é barrada.

## Limitações

- Notificação espontânea tem subnotificação e viés: medicamentos novos ou em evidência na mídia são mais notificados.
- A Anvisa não remove duplicatas da base [6], e o Rastro também não, porque não há como provar que duas notificações são o mesmo caso. A contagem informativa de notificações idênticas em UF, sexo, nascimento, início do evento, medicamentos e reações dá 1.000 (0,3%).
- Os números não servem para calcular taxas nem comparar a segurança de medicamentos, porque não se sabe quantas pessoas usaram cada um [6].
- O papel "suspeito" é a avaliação de quem notificou, não uma confirmação de causalidade.
- O dicionário de princípio ativo cobre cerca de 76% das menções. Nomes sem correspondência e com grafia muito diferente (Methotrexate e Metotrexato, por exemplo) ainda podem dividir um fármaco em mais de um grupo.
- O agrupamento segue o que está escrito. Quando a notificação diz só "Prednisolona", não dá para saber se era acetato de prednisolona. O dicionário da Anvisa também pode estar incompleto. O Diprospan, por exemplo, aparece só como dipropionato de betametasona, e foi corrigido pela bula na lista revisada.
- Fora o local de administração, termos MedDRA parecidos continuam separados.
- O `VigiMed_Reacoes.csv` disponível vai só até 2022 e é usado apenas como dicionário MedDRA. Cerca de 1,4% dos termos não têm correspondência e entram como vieram, sem classe de órgão.

## Referências

1. EVANS, S. J. W.; WALLER, P. C.; DAVIS, S. Use of proportional reporting ratios (PRRs) for signal generation from spontaneous adverse drug reaction reports. **Pharmacoepidemiology and Drug Safety**, v. 10, n. 6, p. 483-486, 2001. DOI: https://doi.org/10.1002/pds.677.
2. ROTHMAN, K. J.; LANES, S.; SACKS, S. T. The reporting odds ratio and its advantages over the proportional reporting ratio. **Pharmacoepidemiology and Drug Safety**, v. 13, n. 8, p. 519-523, 2004. DOI: https://doi.org/10.1002/pds.1001.
3. VAN PUIJENBROEK, E. P. *et al.* A comparison of measures of disproportionality for signal detection in spontaneous reporting systems for adverse drug reactions. **Pharmacoepidemiology and Drug Safety**, v. 11, n. 1, p. 3-10, 2002. DOI: https://doi.org/10.1002/pds.668.
4. BATE, A. *et al.* A Bayesian neural network method for adverse drug reaction signal generation. **European Journal of Clinical Pharmacology**, v. 54, n. 4, p. 315-321, 1998. DOI: https://doi.org/10.1007/s002280050466.
5. NORÉN, G. N.; HOPSTADIUS, J.; BATE, A. Shrinkage observed-to-expected ratios for robust and transparent large-scale pattern discovery. **Statistical Methods in Medical Research**, v. 22, n. 1, p. 57-69, 2013. DOI: https://doi.org/10.1177/0962280211403604.
6. AGÊNCIA NACIONAL DE VIGILÂNCIA SANITÁRIA (Brasil). **Dados abertos: notificações em farmacovigilância**: documentação e dicionário de dados. Versão 1.00. Brasília: Anvisa, set. 2021. Disponível no Portal Brasileiro de Dados Abertos, junto aos arquivos do VigiMed.

## Licença

A definir.
