// Rastro — front estático: só lê os JSON gerados pelo pipeline.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const app = $('#app');
const fmt = x => Number(x).toLocaleString('pt-BR');
const PAINEL_ANVISA = 'https://www.gov.br/anvisa/pt-br/acessoainformacao/dadosabertos/informacoes-analiticas/notificacoes-de-farmacovigilancia';
const pct = (a, b) => b ? Math.round(100 * a / b) + '%' : '—';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const semMov = matchMedia('(prefers-reduced-motion: reduce)').matches;
// cores vêm dos tokens do CSS, para os gráficos seguirem o tema claro/escuro
const tok = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
let VERDE, AMBAR, CINZA, MENTA;
function cores() { VERDE = tok('--text'); AMBAR = tok('--sinal'); CINZA = tok('--dim'); MENTA = tok('--line'); if (window.Chart) Chart.defaults.color = CINZA; }
cores();
document.getElementById('tema').onclick = () => {
  const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('tema', t); } catch {}
  cores(); if (IDX) rotear();
};

let IDX, fuse;
const cache = new Map();
const charts = [];
const dataBR = s => new Date(s + 'T12:00').toLocaleDateString('pt-BR');
const estado = { aba: 'sinais', filtro: 'fortes', ordem: 'graves', soc: '', q: '', limite: 40, ruido: true };

// ---------- transições ----------
function transicao(fn) {
  if (!document.startViewTransition || semMov) return fn();
  return document.startViewTransition(fn);
}

function contar(el) {
  const fim = +el.dataset.contar;
  if (semMov) { el.textContent = fmt(fim); return; }
  let t0, dur = 900;
  const passo = t => {
    t0 ??= t;
    const p = Math.min(1, Math.max(0, (t - t0) / dur)), e = 1 - Math.pow(1 - p, 4);
    el.textContent = fmt(Math.round(fim * e));
    if (p < 1) requestAnimationFrame(passo);
  };
  requestAnimationFrame(passo);
}

// ---------- dados ----------
async function medicamento(slug) {
  if (!cache.has(slug)) cache.set(slug, fetch(`data/${slug}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }));
  return cache.get(slug);
}

// ---------- rotas ----------
const rotas = {
  '': visaoGeral,
  buscar: telaBusca,
  validacao: telaValidacao,
  metodo: telaMetodo,
  m: telaMedicamento,
};

async function rotear() {
  const [, nome = '', arg] = location.hash.split('/');
  const fn = rotas[nome] || visaoGeral;
  fecharGaveta(true);
  const html = await fn(arg ? decodeURIComponent(arg) : undefined);
  const vt = transicao(() => {
    charts.splice(0).forEach(c => c.destroy());
    app.innerHTML = html;
    $$('nav a').forEach(a => a.classList.toggle('on', a.dataset.r === (nome === 'm' ? 'buscar' : nome)));
    montar(nome);
    window.scrollTo({ top: 0 });
  });
  (vt?.finished || Promise.resolve()).then(() => $$('[data-contar]').forEach(contar));
}

function montar(nome) {
  if (nome === 'metodo' && 'IntersectionObserver' in window) {
    const obs = new IntersectionObserver(ents => ents.forEach(en => {
      if (en.isIntersecting) $$('[data-ir]').forEach(a => a.classList.toggle('on', a.dataset.ir === en.target.id));
    }), { rootMargin: '-30% 0px -60% 0px' });
    $$('.met .metodo section').forEach(sec => obs.observe(sec));
  }
  $$('[data-ir]').forEach(a => a.onclick = e => { e.preventDefault(); document.getElementById(a.dataset.ir).scrollIntoView({ behavior: semMov ? 'auto' : 'smooth' }); });
  $$('.busca').forEach(ligarBusca);
  if (nome === '') graficosGerais();
  if (nome === 'm') ligarMedicamento();
}

// ---------- busca ----------
function busca() { return $('#t-busca').innerHTML; }

function ligarBusca(box) {
  const inp = $('input', box), ul = $('.sug', box);
  let sel = 0, res = [];
  const pinta = () => {
    ul.hidden = !res.length;
    ul.innerHTML = res.map((r, i) => {
      const it = r.item, via = r.matches?.find(m => m.key === 'nomes')?.value;
      return `<li role="option" aria-selected="${i === sel}" data-slug="${it.slug}">
        <span><b>${esc(it.drug)}</b>${via && !r.matches.some(m => m.key === 'drug') ? ` <span class="mudo">(${esc(via)})</span>` : ''}</span>
        <span class="mudo">${fmt(it.n)} notificações · ${it.sinais} sinais</span></li>`;
    }).join('');
  };
  inp.addEventListener('input', () => { sel = 0; res = inp.value.trim() ? fuse.search(inp.value.trim(), { limit: 8 }) : []; pinta(); });
  inp.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { sel = Math.min(sel + 1, res.length - 1); pinta(); e.preventDefault(); }
    if (e.key === 'ArrowUp') { sel = Math.max(sel - 1, 0); pinta(); e.preventDefault(); }
    if (e.key === 'Enter' && res[sel]) location.hash = `#/m/${res[sel].item.slug}`;
    if (e.key === 'Escape') { res = []; pinta(); }
  });
  ul.addEventListener('mousedown', e => { const li = e.target.closest('li'); if (li) location.hash = `#/m/${li.dataset.slug}`; });
  inp.addEventListener('blur', () => setTimeout(() => { ul.hidden = true; }, 120));
}

document.addEventListener('keydown', e => {
  if (e.key === '/' && document.activeElement.tagName !== 'INPUT') { const i = $('.busca input'); if (i) { e.preventDefault(); i.focus(); } }
  if (e.key === 'Escape') fecharGaveta();
});

// ---------- visão geral ----------
function visaoGeral() {
  const d = IDX;
  const exemplos = ['Ozempic', 'Varfarina', 'Dipirona', 'Saxenda', 'Clozapina', 'Metformina'];
  return `
  <div class="hero">
    <p class="dominios">Farmacovigilância<i>×</i>Estatística<i>×</i>Dados abertos</p>
    <h1>O que o VigiMed revela sobre cada fármaco</h1>
    <p class="lead">Cruzamos cada fármaco com cada evento adverso em todas as notificações do VigiMed e medimos o que aparece mais do que o esperado, com três métodos usados por agências reguladoras.${cit(1, 2, 4)}</p>
    ${busca()}
    <div class="atalhos">${exemplos.map(x => { const it = d.drugs.find(y => y.drug === x || y.nomes?.includes(x)); return it ? `<a class="chip" href="#/m/${it.slug}">${x}</a>` : ''; }).join('')}</div>
    ${heroPlot(d.top_sinais.slice(0, 8))}
    <div class="leitura">
      <div><b data-contar="${d.N}">0</b><span>notificações analisadas</span></div>
      <div><b data-contar="${d.drugs.length}">0</b><span>fármacos com dados suficientes</span></div>
      <div><b data-contar="${d.n_sinais}">0</b><span>pares com sinal (Evans)</span></div>
      <div class="alerta"><b data-contar="${d.n_fortes}">0</b><span>com concordância 3/3</span></div>
    </div>
  </div>

  <section>
    <span class="idx">01 / Sinais</span>
    <h2>As 10 maiores desproporções clínicas da base.</h2>
    <p class="mudo">Pares com 10 casos ou mais e com concordância dos três métodos, ordenados pelo limite inferior do IC bayesiano. Ficam fora as classes de erro de uso, problemas de produto, procedimentos e circunstâncias sociais.</p>
    <div class="painel" style="margin-top:14px">${forest(d.top_sinais.slice(0, 10).map(x => ({ ...x, prr_ic: null, sinal: true, consenso: 3, rotulo: x.drug, sub: x.pt })), { link: true })}</div>
  </section>

  <section>
    <span class="idx">02 / Notificações</span>
    <h2>Quem notifica, e o quê.</h2>
    <div class="grade">
      <div class="painel largo"><h3>Notificações por ano de entrada no sistema</h3><div class="g"><canvas id="g-anos"></canvas></div></div>
      <div class="painel"><h3>Classes de órgãos mais notificadas</h3><div class="g"><canvas id="g-soc"></canvas></div></div>
      <div class="painel"><h3>Quem notificou</h3><div class="g"><canvas id="g-notif"></canvas></div></div>
      <div class="painel"><h3>Sexo</h3><div class="g"><canvas id="g-sexo"></canvas></div></div>
      <div class="painel"><h3>Faixa etária</h3><div class="g"><canvas id="g-idade"></canvas></div></div>
      <div class="painel"><h3>Estado</h3><div class="g"><canvas id="g-uf"></canvas></div></div>
      <div class="painel"><h3>Tipo de entrada no VigiMed</h3><div class="g"><canvas id="g-entrada"></canvas></div></div>
    </div>
    <p class="mudo" style="margin-top:14px;max-width:none;text-align:center">Uma notificação pode ter mais de um notificador e mais de uma classe de órgão. Por isso, as barras desses dois gráficos somam mais que o total.</p>
    <p class="mudo" style="margin-top:14px;max-width:none;text-align:center">Notificações incluídas no VigiMed até ${dataBR(d.cobertura.inclusao_ate)} · gerado em ${dataBR(d.gerado)} · ${pct(d.grave, d.N)} das notificações têm ao menos um evento grave e ${fmt(d.fatal)} relatam óbito.</p>
  </section>`;
}

function graficosGerais() {
  const d = IDX;
  const anos = Object.entries(d.anos).filter(([a]) => a >= '2015');
  charts.push(new Chart($('#g-anos'), { type: 'bar', data: { labels: rotAnos(anos.map(a => a[0])), datasets: [{ data: anos.map(a => a[1]), backgroundColor: tok('--cyan'), borderRadius: 2 }] }, options: opcBase() }));
  const soc = Object.entries(d.soc).slice(0, 8);
  charts.push(new Chart($('#g-soc'), { type: 'bar', data: { labels: soc.map(s => curto(s[0], LBL)), datasets: [{ data: soc.map(s => s[1]), backgroundColor: VERDE, borderRadius: 3 }] }, options: { ...opcBase(), indexAxis: 'y' } }));
  const nt = Object.entries(d.notificador);
  charts.push(new Chart($('#g-notif'), { type: 'bar', data: { labels: nt.map(s => curto(s[0], LBL)), datasets: [{ data: nt.map(s => s[1]), backgroundColor: CINZA, borderRadius: 3 }] }, options: { ...opcBase(), indexAxis: 'y' } }));
  rosca('#g-sexo', d.sexo);
  barraH('#g-idade', d.idade, CINZA);
  barraH('#g-uf', Object.fromEntries(Object.entries(d.uf).slice(0, 10)), VERDE);
  barraH('#g-entrada', d.entrada || {}, CINZA);
}
const barraH = (id, obj, cor, h = true) => {
  const e = Object.entries(obj);
  charts.push(new Chart($(id), { type: 'bar', data: { labels: e.map(x => curto(x[0], LBL)), datasets: [{ data: e.map(x => x[1]), backgroundColor: cor, borderRadius: 3 }] }, options: { ...opcBase(), indexAxis: h ? 'y' : 'x' } }));
};
const rosca = (id, obj) => {
  const e = Object.entries(obj);
  charts.push(new Chart($(id), { type: 'doughnut', data: { labels: e.map(x => x[0]), datasets: [{ data: e.map(x => x[1]), backgroundColor: [VERDE, AMBAR, MENTA], borderWidth: 0 }] },
    options: { responsive: true, maintainAspectRatio: false, cutout: '68%', animation: semMov ? false : { animateRotate: true, duration: 900 }, plugins: { legend: { position: 'bottom', labels: { boxWidth: 12, padding: 12 } } } } }));
};

function opcBase() {
  return {
    responsive: true, maintainAspectRatio: false,
    animation: semMov ? false : { duration: 900, easing: 'easeOutQuart', delay: c => c.type === 'data' ? c.dataIndex * 35 : 0 },
    plugins: { legend: { display: false }, tooltip: { backgroundColor: '#161d29', padding: 10, cornerRadius: 8, callbacks: { label: c => fmt(c.raw) } } },
    scales: { x: { grid: { display: false }, ticks: { color: CINZA } }, y: { grid: { color: MENTA }, border: { display: false }, ticks: { color: CINZA } } },
  };
}
// no celular o rótulo longo é cortado na borda do gráfico
const LBL = innerWidth < 600 ? 17 : 30;
const curto = (s, n) => s.length > n ? s.slice(0, n - 1) + '…' : s;
// o último ano da base está em andamento: deixar isso explícito no eixo
const rotAnos = anos => anos.map((a, i) => i === anos.length - 1 && a === String(new Date(IDX.gerado).getFullYear()) ? `${a} (parcial)` : a);
const RUIDO = /Lesões, intoxicações|Problemas com produtos|Problemas relacionados ao produto|Circunstâncias sociais|Procedimentos/;
Chart.defaults.font.family = '"IBM Plex Sans", system-ui, sans-serif';
Chart.defaults.color = CINZA;

// gráfico do hero: os sinais mais fortes da base, PRR em escala log a partir da linha do 1
function heroPlot(top) {
  if (!top?.length) return '';
  const W = 420, L = 150, h = 34, H = top.length * h + 24, px = v => L + x(v) / 100 * (W - L);
  return `<figure class="plot"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="As ${top.length} maiores desproporções da base, em PRR">
    <line class="eixo-1" x1="${px(1)}" x2="${px(1)}" y1="0" y2="${H - 18}"/>
    ${[1, 10, 100, 1000].map(t => `<text x="${px(t)}" y="${H - 2}" text-anchor="middle">${t}</text>`).join('')}
    ${top.map((e, i) => { const y = i * h + 14; return `
      <text class="rot" x="0" y="${y + 4}">${esc(curto(e.drug, 20))}</text>
      <line class="haste" style="--i:${i};--x0:${px(1)}px" x1="${px(1)}" x2="${px(e.prr)}" y1="${y}" y2="${y}"/>
      <circle style="--i:${i}" cx="${px(e.prr)}" cy="${y}" r="5"><title>${esc(e.drug)}: ${esc(e.pt)}, PRR ${e.prr}</title></circle>`; }).join('')}
  </svg><figcaption>fig. 1, maiores desproporções (PRR), escala log</figcaption></figure>`;
}

// ---------- forest plot ----------
const LO = 0.5, HI = 10000;
const x = v => (Math.log(Math.min(Math.max(v, LO), HI)) - Math.log(LO)) / (Math.log(HI) - Math.log(LO)) * 100;

function forest(linhas, { link = false, ordenavel = false } = {}) {
  if (!linhas.length) return `<div class="vazio">Nenhum evento corresponde a esses filtros. Experimente mostrar todos os eventos ou limpar a busca.</div>`;
  const ticks = [1, 10, 100, 1000];
  const ord = k => ordenavel ? `<button data-ordem="${k}" class="${estado.ordem === k ? 'on' : ''}">` : '<span>';
  const fimOrd = ordenavel ? '</button>' : '</span>';
  return `<div class="forest">
    <div class="f-cab">${ord('nome')}Evento${fimOrd}${ord('casos')}Casos${fimOrd}${ord('graves')}Graves${fimOrd}
      <div class="eixo">${ticks.map(t => `<span style="left:${x(t)}%">${t}</span>`).join('')}</div>
      ${ord('prr')}PRR${fimOrd}${ordenavel ? `<button data-ordem="forca" class="${estado.ordem === 'forca' ? 'on' : ''}" title="Ordenar por desproporção: limite inferior do IC bayesiano (IC025)">Métodos</button>` : '<span>Métodos</span>'}</div>
    ${linhas.map((e, i) => {
      const lo = e.prr_ic ? e.prr_ic[0] : e.prr, hi = e.prr_ic ? e.prr_ic[1] : e.prr;
      const cls = (e.sinal ? ' sinal' : '') + (e.consenso === 3 ? ' forte' : '');
      const alvo = link ? `href="#/m/${e.slug}"` : `data-pt="${esc(e.pt)}"`;
      return `<a class="f-linha${cls}" ${alvo} style="--i:${i};text-decoration:none" title="${esc(e.rotulo || e.pt)}">
        <span class="pt">${esc(e.rotulo || e.pt)}<small>${esc(e.sub || e.soc || '')}</small></span>
        <span class="n">${fmt(e.n)}</span>
        <span class="n">${e.grave != null ? fmt(e.grave) : '—'}</span>
        <span class="trilho"><span class="um" style="left:${x(1)}%"></span>
          ${e.prr_ic ? `<span class="ic" style="left:${x(lo)}%;width:${Math.max(x(hi) - x(lo), .5)}%"></span>` : ''}
          <span class="pt-est" style="left:${x(e.prr)}%"></span></span>
        <span class="v">${e.prr >= 100 ? fmt(Math.round(e.prr)) : e.prr.toLocaleString('pt-BR')}</span>
        <span class="consenso" aria-label="${e.consenso} de 3 métodos">${[0, 1, 2].map(k => `<i class="${k < e.consenso ? 's' : ''}"></i>`).join('')}</span>
      </a>`;
    }).join('')}
  </div>`;
}

// ---------- busca (tela) ----------
function telaBusca() {
  const top = IDX.drugs.slice(0, 30);
  return `<span class="idx">Buscar</span><h1>Qual fármaco?</h1>
    <p class="lead">Digite o nome comercial ou genérico como aparece nas notificações. A busca tolera erros de digitação.</p>
    ${busca()}
    <section><span class="idx">Mais notificados</span>
      <ol class="ranking">${top.map((d, i) => `<li><a href="#/m/${d.slug}">
        <span class="pos">${String(i + 1).padStart(2, '0')}</span>
        <span class="nome">${esc(d.drug)}</span>
        <span class="qtd">${fmt(d.n)}</span>
        <span class="barra"><i style="width:${(100 * d.n / top[0].n).toFixed(1)}%"></i></span>
      </a></li>`).join('')}</ol>
    </section>`;
}

function conciliacao(d) {
  const v = d.vigimed, menos = x => '−\u2009' + fmt(x), mais = x => '+\u2009' + fmt(x);
  const linha = (rotulo, valor, cls = '', titulo = '') => `<tr class="${cls}"${titulo ? ` title="${esc(titulo)}"` : ''}><td>${rotulo}</td><td>${valor}</td></tr>`;
  return `<section class="conciliacao" aria-label="De onde vem o número">
    <p class="conciliacao-tit">De onde vem o número</p>
    <table class="conciliacao-conta"><tbody>
      ${linha(`Registradas no VigiMed como “${esc(v.principio)}”`, fmt(v.n))}
      ${v.sem_reacao ? linha('Sem reação registrada', menos(v.sem_reacao), 'ajuste') : ''}
      ${v.outro_grupo ? linha('Reatribuídas a outro grupo', menos(v.outro_grupo), 'ajuste') : ''}
      ${v.somadas ? linha(`Outras codificações do mesmo princípio`, mais(v.somadas), 'ajuste', v.outras.map(x => `${x.nome}: ${fmt(x.n)}`).join('\n') + '\nUma notificação com duas codificações aparece nas duas linhas.' + (v.n_outras > v.outras.length ? `\nMostrando ${v.outras.length} de ${v.n_outras} codificações.` : '')) : ''}
      ${v.somadas ? v.outras.slice(0, 3).map(x => linha(esc(x.nome.replaceAll('|', ' + ')), fmt(x.n), 'detalhe')).join('') : ''}
      ${v.somadas && v.n_outras > 3 ? linha(`e mais ${fmt(v.n_outras - 3)}`, '', 'detalhe') : ''}
      ${linha('Analisadas no Rastro', fmt(d.n_drug), 'total')}
    </tbody></table>
    <details class="conciliacao-nota"><summary>Por que o painel da Anvisa pode mostrar outro número</summary><p class="mudo">Conta feita notificação por notificação, com o princípio ativo exatamente como codificado no arquivo aberto, que é o critério do
      <a href="${PAINEL_ANVISA}" target="_blank" rel="noopener">painel da Anvisa ↗</a>. ${v.somadas ? 'Para comparar com o painel, use a primeira linha: lá cada codificação aparece separada, e aqui elas são reunidas. ' : ''}O painel também conta uma vez só o caso com mais de uma notificação, por um ID mundial que não vem no arquivo aberto.</p></details>
  </section>`;
}

// ---------- medicamento ----------
async function telaMedicamento(slug) {
  let d;
  try { d = await medicamento(slug); } catch { return `<a class="voltar" href="#/buscar">Buscar outro fármaco</a><div class="vazio">Não encontramos dados para este fármaco. Volte e escolha um nome da lista de sugestões.</div>`; }
  estado.d = d; estado.limite = 40; estado.soc = ''; estado.q = '';
  const ev = d.eventos, sinais = ev.filter(e => e.sinal), fortes = ev.filter(e => e.consenso === 3 && !RUIDO.test(e.soc));
  const top = fortes.slice().sort((a, b) => b.ic025 - a.ic025).slice(0, 3);
  const p = d.perfil;
  return `
  <a class="voltar" href="#/buscar">Buscar outro fármaco</a>
  <div class="cab-med">
    <div>
      <h1>${esc(d.drug)}</h1>
      ${d.nomes ?`<details class="agrupados"><summary>Agrupa ${d.nomes.length} ${d.nomes.length === 1 ? 'nome' : 'nomes'} das notificações: ${d.nomes.slice(0, 4).map(x => esc(x.nome)).join(', ')}${d.nomes.length > 4 ? '…' : ''}</summary>
        <table class="val"><thead><tr><th>Nome na notificação</th><th class="n">Notificações</th><th>Como foi agrupado</th></tr></thead>
        <tbody>${d.nomes.map(x => `<tr><td>${esc(x.nome)}</td><td class="n">${fmt(x.n)}</td><td class="mudo">${esc(x.via)}</td></tr>`).join('')}</tbody></table>
        <p class="mudo">Uma notificação que cita dois desses nomes conta uma vez para ${esc(d.drug)}, por isso a soma pode passar de ${fmt(d.n_drug)}. <a href="#/metodo">Como agrupamos</a>.</p>
      </details>` : ''}
      <div class="cab-texto"><p class="resumo">${fortes.length
        ? `Em ${fmt(d.n_drug)} notificações, <b>${fortes.length} eventos</b> aparecem mais do que o esperado pelos três métodos. Os de maior desproporção: ${top.map(e => `<b>${esc(e.pt.toLowerCase())}</b> (${e.n} casos)`).join(', ')}.`
        : `Em ${fmt(d.n_drug)} notificações, nenhum evento clínico tem concordância dos três métodos (fora erros de uso e de produto).${sinais.length ? ` ${sinais.length} passam no critério de Evans.` : ''}`}</p>
      <p class="aviso-paciente"><b>Não interrompa nem altere seu tratamento com base nestes números.</b> As notificações não mostram a probabilidade de você ter uma reação, e óbito relatado não significa óbito causado pelo medicamento. Em caso de dúvida, converse com um profissional de saúde.</p></div>
      ${d.vigimed ? conciliacao(d) : ''}
    </div>
  </div>
  <div class="kpis">
    <div><b data-contar="${d.n_drug}">0</b><span>notificações citam o fármaco</span></div>
    <div><b data-contar="${ev.length}">0</b><span>tipos de evento analisados</span></div>
    <div class="alerta"><b data-contar="${fortes.length}">0</b><span>com concordância 3/3</span></div>
    <div><b>${pct(p.grave, d.n_drug)}</b><span>notificações graves</span></div>
    <div><b data-contar="${p.fatal}">0</b><span>com óbito relatado</span></div>
  </div>
  <div class="abas" role="tablist">
    <button data-aba="sinais" class="${estado.aba === 'sinais' ? 'on' : ''}">Sinais</button>
    <button data-aba="perfil" class="${estado.aba === 'perfil' ? 'on' : ''}">Perfil das notificações</button>
  </div>
  <div id="conteudo-aba"></div>`;
}

function ligarMedicamento() {
  $$('.abas button').forEach(b => b.onclick = () => transicao(() => {
    estado.aba = b.dataset.aba;
    $$('.abas button').forEach(x => x.classList.toggle('on', x === b));
    pintarAba();
  }));
  pintarAba();
}

function pintarAba() {
  charts.splice(0).forEach(c => c.destroy());
  const alvo = $('#conteudo-aba');
  if (estado.aba === 'perfil') { alvo.innerHTML = perfilHtml(); graficosPerfil(); return; }
  const socs = [...new Set(estado.d.eventos.map(e => e.soc))].filter(Boolean).sort();
  alvo.innerHTML = `
    <div class="filtros">
      <button class="chip ${estado.filtro === 'fortes' ? 'on' : ''}" data-f="fortes">Concordância 3/3</button>
      <button class="chip ${estado.filtro === 'sinais' ? 'on' : ''}" data-f="sinais">Pelo menos 1 método</button>
      <button class="chip ${estado.filtro === 'todos' ? 'on' : ''}" data-f="todos">Todos os pares analisados</button>
      <label class="mudo" style="display:inline-flex;gap:6px;align-items:center;margin-left:6px"><input type="checkbox" id="f-ruido" ${estado.ruido ? 'checked' : ''}> Esconder erros de uso e de produto</label>
      <select id="f-soc" aria-label="Filtrar por classe de órgão"><option value="">Todas as classes de órgãos</option>${socs.map(s => `<option ${s === estado.soc ? 'selected' : ''}>${esc(s)}</option>`).join('')}</select>
      <input type="search" id="f-q" placeholder="Filtrar evento" value="${esc(estado.q)}" aria-label="Filtrar evento">
      <span class="esp"></span>
      <button class="btn sec" id="csv">Exportar CSV</button>
    </div>
    <div class="como-ler">
      <div><span class="leg-ponto"></span><p><b>PRR</b>Quantas vezes o evento aparece mais em ${esc(estado.d.drug)} do que nos outros fármacos. 10 = dez vezes mais.</p></div>
      <div><span class="leg-ic"></span><p><b>Margem de incerteza</b>Intervalo de 95%. Quanto menos casos, mais larga.</p></div>
      <div><span class="leg-um"></span><p><b>Linha do 1</b>À direita dela, o evento é mais frequente que o esperado.</p></div>
      <div><span class="consenso"><i class="s"></i><i class="s"></i><i class="s"></i></span><p><b>Métodos</b>Quantos dos três métodos estatísticos indicam desproporção.</p></div>
      <p class="leg-nota" id="leg-nota"></p>
    </div>
    <div class="painel" id="lista"></div>`;
  $$('[data-f]').forEach(b => b.onclick = () => { estado.filtro = b.dataset.f; estado.limite = 40; $$('[data-f]').forEach(x => x.classList.toggle('on', x === b)); pintarLista(); });
  $('#f-ruido').onchange = e => { estado.ruido = e.target.checked; pintarLista(); };
  $('#f-soc').onchange = e => { estado.soc = e.target.value; pintarLista(); };
  $('#f-q').oninput = e => { estado.q = e.target.value; pintarLista(); };
  $('#csv').onclick = exportarCsv;
  pintarLista();
}

function filtrados() {
  const q = estado.q.trim().toLowerCase();
  let ev = estado.d.eventos.filter(e =>
    (estado.filtro === 'todos' || (estado.filtro === 'sinais' ? e.consenso >= 1 : e.consenso === 3)) &&
    (!estado.ruido || !RUIDO.test(e.soc)) &&
    (!estado.soc || e.soc === estado.soc) && (!q || e.pt.toLowerCase().includes(q)));
  const NOTA_ORDEM = { graves: 'casos graves', forca: 'desproporção (IC025)', prr: 'PRR', casos: 'número de casos', nome: 'nome do evento' };
  const nota = $('#leg-nota');
  if (nota) nota.innerHTML = `Ordenado por <b>${NOTA_ORDEM[estado.ordem]}</b>. Clique no cabeçalho da tabela para mudar a ordem, e num evento para ver o relatório completo.`;
  const ord = { forca: (a, b) => b.ic025 - a.ic025, prr: (a, b) => b.prr - a.prr, graves: (a, b) => b.grave - a.grave || b.ic025 - a.ic025, casos: (a, b) => b.n - a.n, nome: (a, b) => a.pt.localeCompare(b.pt, 'pt') }[estado.ordem];
  return ev.sort(ord);
}

function pintarLista() {
  const ev = filtrados();
  const lista = $('#lista');
  lista.innerHTML = forest(ev.slice(0, estado.limite), { ordenavel: true }) +
    (ev.length > estado.limite ? `<button class="btn sec mais" id="mais">Mostrar mais ${Math.min(40, ev.length - estado.limite)} de ${ev.length - estado.limite} restantes</button>` : '');
  $$('[data-ordem]', lista).forEach(b => b.onclick = () => transicao(() => { estado.ordem = b.dataset.ordem; pintarLista(); }));
  $$('[data-pt]', lista).forEach(a => a.onclick = () => abrirRelatorio(a.dataset.pt));
  const mais = $('#mais'); if (mais) mais.onclick = () => { estado.limite += 40; pintarLista(); };
}

function exportarCsv() {
  const cols = ['pt', 'soc', 'n', 'esperado', 'prr', 'prr_lo', 'prr_hi', 'ror', 'ror_lo', 'ror_hi', 'chi2', 'ic025', 'consenso', 'grave', 'fatal'];
  const linhas = filtrados().map(e => [e.pt, e.soc, e.n, e.esperado, e.prr, ...e.prr_ic, e.ror, ...e.ror_ic, e.chi2, e.ic025, e.consenso, e.grave, e.fatal]);
  const csv = [cols, ...linhas].map(l => l.map(v => `"${String(v).replace(/"/g, '""')}"`).join(';')).join('\n');
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv' })), download: `rastro_${estado.d.drug}.csv` });
  a.click(); URL.revokeObjectURL(a.href);
}

function perfilHtml() {
  const p = estado.d.perfil;
  const co = Object.entries(p.co);
  return `<div class="grade">
    <div class="painel largo"><h3>Notificações por ano</h3><div class="g"><canvas id="p-anos"></canvas></div></div>
    <div class="painel"><h3>Sexo</h3><div class="g"><canvas id="p-sexo"></canvas></div></div>
    <div class="painel"><h3>Faixa etária</h3><div class="g"><canvas id="p-idade"></canvas></div></div>
    <div class="painel"><h3>Quem notificou</h3><div class="g"><canvas id="p-notif"></canvas></div></div>
    <div class="painel"><h3>Estado</h3><div class="g"><canvas id="p-uf"></canvas></div></div>
    <div class="painel"><h3>Tipo de entrada no VigiMed</h3><div class="g"><canvas id="p-entrada"></canvas></div></div>
    <div class="painel"><h3>Fármacos citados junto</h3>
      ${co.length ? `<table class="metr">${co.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${fmt(v)}</td></tr>`).join('')}</table>` : '<p class="mudo">Nenhum.</p>'}
      <p class="mudo" style="margin-top:10px">Co-notificação alta pode confundir o sinal: o evento pode ser do outro fármaco.</p></div>
  </div>`;
}

function graficosPerfil() {
  const p = estado.d.perfil;
  const pa = Object.entries(p.anos);
  charts.push(new Chart($('#p-anos'), { type: 'bar', data: { labels: rotAnos(pa.map(x => x[0])), datasets: [{ data: pa.map(x => x[1]), backgroundColor: VERDE, borderRadius: 3 }] }, options: opcBase() }));
  rosca('#p-sexo', p.sexo);
  barraH('#p-idade', p.idade, CINZA);
  barraH('#p-notif', p.notificador, CINZA);
  barraH('#p-uf', p.uf, VERDE);
  barraH('#p-entrada', p.entrada, CINZA);
}

// ---------- cálculo passo a passo ----------
const icTxt = e => e.bcpnn && e.ic025 < 0.005 ? 'positivo, abaixo de 0,005' : !e.bcpnn && e.ic025 > -0.005 ? 'zero ou negativo, acima de −0,005' : n2(e.ic025);
const n2 = (v, k = 2) => Number(v).toLocaleString('pt-BR', { maximumFractionDigits: k });
function calculos(a, b, c, d, e, N) {
  const ok = v => v ? '<span class="ok">atende</span>' : '<span class="nao">não atende</span>';
  const sim = v => v ? '<span class="ok">✓</span>' : '<span class="nao">✗</span>';
  const pA = a / (a + b), pC = c / (c + d), prr = pA / pC;
  const yates = N * Math.max(0, Math.abs(a * d - b * c) - N / 2) ** 2 / ((a + b) * (c + d) * (a + c) * (b + d));
  const ror = a * d / (b * c), se = Math.sqrt(1 / a + 1 / b + 1 / c + 1 / d);
  const lo = Math.exp(Math.log(ror) - 1.96 * se), hi = Math.exp(Math.log(ror) + 1.96 * se);
  const E = (a + b) * (a + c) / N, ic = Math.log2((a + .5) / (E + .5));
  const linha = (rot, conta, res) => `<div class="passo"><span>${rot}</span><code>${conta}</code><b>${res}</b></div>`;
  return `
  <details class="calc"><summary><span>Evans: PRR ≥ 2, χ² ≥ 4 e 3+ casos${cit(1)}</span>${ok(e.evans)}</summary>
    ${linha('Proporção com o fármaco', `a / (a + b) = ${fmt(a)} / ${fmt(a + b)}`, n2(pA * 100, 3) + '%')}
    ${linha('Proporção no resto da base', `c / (c + d) = ${fmt(c)} / ${fmt(c + d)}`, n2(pC * 100, 3) + '%')}
    ${linha('PRR', `${n2(pA * 100, 3)}% ÷ ${n2(pC * 100, 3)}%`, n2(prr))}
    ${linha('χ² com correção de Yates', `N (|ad − bc| − N/2)² ÷ [(a+b)(c+d)(a+c)(b+d)]`, n2(yates, 1))}
    <p class="veredito">PRR ${n2(prr)} ≥ 2 ${sim(prr >= 2)} · χ² ${n2(yates, 1)} ≥ 4 ${sim(yates >= 4)} · ${fmt(a)} casos ≥ 3 ${sim(a >= 3)}</p>
  </details>
  <details class="calc"><summary><span>ROR: limite inferior do IC 95% acima de 1${cit(2, 3)}</span>${ok(e.ror_s)}</summary>
    ${linha('ROR', `(a × d) ÷ (b × c) = (${fmt(a)} × ${fmt(d)}) ÷ (${fmt(b)} × ${fmt(c)})`, n2(ror))}
    ${linha('Erro padrão do ln ROR', `√(1/${fmt(a)} + 1/${fmt(b)} + 1/${fmt(c)} + 1/${fmt(d)})`, n2(se, 4))}
    ${linha('IC 95%', `exp(ln ${n2(ror)} ± 1,96 × ${n2(se, 4)})`, `${n2(lo)} a ${n2(hi)}`)}
    <p class="veredito">Limite inferior ${n2(lo)} &gt; 1 ${sim(lo > 1)}</p>
  </details>
  <details class="calc"><summary><span>IC (OMS/UMC): IC025 acima de 0${cit(4, 5)}</span>${ok(e.bcpnn)}</summary>
    ${linha('Casos esperados', `E = (a + b)(a + c) ÷ N = ${fmt(a + b)} × ${fmt(a + c)} ÷ ${fmt(N)}`, n2(E))}
    ${linha('IC', `log₂ [(a + 0,5) ÷ (E + 0,5)] = log₂ (${n2(a + .5, 1)} ÷ ${n2(E + .5)})`, n2(ic))}
    ${linha('IC025', 'limite inferior pela aproximação analítica de Norén', icTxt(e))}
    <p class="veredito">IC025 ${icTxt(e)} &gt; 0 ${sim(e.bcpnn)}</p>
  </details>`;
}

// ---------- relatório de sinal ----------
const gaveta = $('#gaveta'), veu = $('#veu');

function abrirRelatorio(pt) {
  const d = estado.d, e = d.eventos.find(x => x.pt === pt);
  if (!e) return;
  const a = e.n, b = d.n_drug - a, c = e.n_evento - a, dd = d.N - a - b - c;
  const classe = e.consenso === 3 ? ['forte', 'Concordância dos 3 métodos (3/3)'] : e.consenso ? ['forte', `Desproporção em ${e.consenso} de 3 métodos`] : ['fraco', 'Nenhum dos 3 métodos indica desproporção'];
  const ok = v => v ? '<span class="ok">atende</span>' : '<span class="nao">não atende</span>';
  const anoFim = +IDX.gerado.slice(0, 4), anoIni = Math.min(...Object.keys(d.perfil.anos).map(Number));
  const anos = Array.from({ length: anoFim - anoIni + 1 }, (_, i) => String(anoIni + i)).map(y => [y, e.anos[y] || 0]);
  const avaliacao = e.consenso === 3
    ? `O evento <b>${esc(e.pt.toLowerCase())}</b> foi notificado ${fmt(a)} vezes com ${esc(d.drug)}, contra ${e.esperado.toLocaleString('pt-BR')} esperadas se não houvesse associação. A desproporção é consistente entre PRR, ROR e IC bayesiano${e.n < 5 ? ', mas o número de casos é pequeno e o intervalo de confiança é largo' : ''}.`
    : e.sinal ? `Há desproporção pelo critério de Evans, mas ela não se confirma em todos os métodos. Tratar como sinal fraco.`
    : e.consenso ? `Não passa no critério de Evans, mas ${e.consenso === 1 ? 'um método' : `${e.consenso} métodos`} (${[e.ror_s && 'ROR', e.bcpnn && 'IC bayesiano'].filter(Boolean).join(' e ')}) ${e.consenso === 1 ? 'indica' : 'indicam'} desproporção. Tratar como sinal fraco.`
    : `Nenhum dos três métodos indica que o evento aparece com ${esc(d.drug)} mais do que o esperado nesta base${e.prr < 1 ? '. Ele aparece até menos do que o esperado (PRR abaixo de 1), o que também não prova proteção' : ''}.`;
  gaveta.innerHTML = `
    <button class="fechar" aria-label="Fechar relatório">×</button>
    <header class="pdf-topo" hidden>
      <svg width="16" height="16" viewBox="0 0 100 100" aria-hidden="true"><circle cx="13" cy="87" r="9" fill="#0F1B2A" opacity=".35"/><circle cx="36" cy="64" r="13" fill="#0F1B2A" opacity=".7"/><circle cx="69" cy="31" r="25" fill="#D92D3A"/></svg>
      <b>Rastro</b><span>O que o VigiMed revela</span><i>Feito por Jakson B.</i>
    </header>
    <p class="mudo">Relatório de sinal · notificações até ${dataBR(IDX.cobertura.inclusao_ate)}</p>
    <h2 class="rel-tit">${esc(d.drug)} e ${esc(e.pt.toLowerCase())}</h2>
    <p class="mudo">${esc(e.soc)}</p>
    ${e.termos ? `<p class="inclui">Agrupamento analítico dos termos MedDRA: ${e.termos.map(t => `${esc(t.termo)} (${fmt(t.n)})`).join(', ')}.</p>` : ''}
    <span class="selo ${classe[0]}">${classe[1]}</span>

    <div class="rel-sec"><h3>Tabela 2×2${cit(3)}</h3>
      <div class="tab2">
        <div class="c"><small>${esc(d.drug)} com o evento</small><b>${fmt(a)}</b></div><div><small>${esc(d.drug)} com outros eventos</small><b>${fmt(b)}</b></div>
        <div><small>Outros fármacos com o evento</small><b>${fmt(c)}</b></div><div><small>Outros fármacos, outros eventos</small><b>${fmt(dd)}</b></div>
      </div></div>

    <div class="rel-sec"><h3>Medidas de desproporcionalidade</h3>
      <table class="metr">
        <tr><td>Casos observados / esperados</td><td>${fmt(a)} / ${e.esperado.toLocaleString('pt-BR')}</td></tr>
        <tr><td>PRR (IC 95%)${cit(1)}</td><td>${e.prr} (${e.prr_ic[0]}–${e.prr_ic[1]})</td></tr>
        <tr><td>ROR (IC 95%)${cit(2)}</td><td>${e.ror} (${e.ror_ic[0]}–${e.ror_ic[1]})</td></tr>
        <tr><td>Qui-quadrado (Yates)${cit(1)}</td><td>${e.chi2}</td></tr>
        <tr><td>IC bayesiano (IC025)${cit(4, 5)}</td><td>${e.ic} (${e.ic025})</td></tr>
      </table></div>

    <div class="rel-sec"><h3>Critérios</h3>
      <p class="mudo so-tela">Clique em um critério para ver a conta com os números deste par.</p>
      ${calculos(a, b, c, dd, e, d.N)}</div>

    <div class="rel-sec"><h3>Gravidade</h3>
      <p>${fmt(e.grave)} dos ${fmt(a)} casos (${pct(e.grave, a)}) foram classificados como graves${e.fatal ? ` e <b>${fmt(e.fatal)}</b> ${e.fatal === 1 ? 'teve' : 'tiveram'} desfecho fatal` : ''}.${e.fatal ? ' O óbito foi relatado na notificação; isso não significa que o medicamento o causou.' : ''}</p></div>

    ${anos.length > 1 ? `<div class="rel-sec"><h3>Casos por ano</h3><div class="rel-graf" style="height:200px"><canvas id="r-anos"></canvas></div>
      <p class="mudo">Barras: casos deste evento. Linha: todas as notificações de ${esc(d.drug)}. As duas linhas contam notificações, não uso: uma queda pode vir de menos uso ou de menos notificação.</p></div>` : ''}

    <div class="rel-sec"><h3>Avaliação</h3><p>${avaliacao}</p></div>

    <div class="rel-sec"><h3>Próximos passos sugeridos</h3>
      <p>Revisar os casos individuais (tempo até o início, retirada e reintrodução), conferir se o evento já consta em bula, buscar o mesmo par no VigiBase e na literatura, e checar os fármacos citados junto como possíveis fatores de confusão.</p>
      <p class="mudo">Notificação espontânea tem subnotificação e viés de notificação. Este sinal é uma hipótese a investigar, não prova de causalidade.</p></div>

    <div class="acoes"><button class="btn" onclick="print()">Imprimir ou salvar PDF</button><button class="btn sec" data-fechar>Fechar</button></div>
    <footer class="pdf-pe" hidden>jaksonb.dev/rastro · Dados abertos do VigiMed/Anvisa (CC BY). Reações: MedDRA®.</footer>`;
  veu.hidden = false;
  requestAnimationFrame(() => { veu.classList.add('on'); gaveta.classList.add('on'); gaveta.setAttribute('aria-hidden', 'false'); });
  gaveta.scrollTop = 0;
  $$('.fechar, [data-fechar]', gaveta).forEach(b => b.onclick = () => fecharGaveta());
  $('.fechar', gaveta).focus({ preventScroll: true });
  if (anos.length > 1) {
    setTimeout(() => {
      const o = opcBase();
      o.scales.y2 = { position: 'right', grid: { display: false }, border: { display: false }, ticks: { color: CINZA } };
      o.plugins.tooltip.callbacks.label = c => `${c.dataset.label}: ${fmt(c.raw)}`;
      const g = new Chart($('#r-anos'), { data: { labels: rotAnos(anos.map(x => x[0])), datasets: [
        { type: 'bar', label: 'Casos do evento', data: anos.map(x => x[1]), backgroundColor: AMBAR, borderRadius: 3, yAxisID: 'y' },
        { type: 'line', label: 'Notificações do fármaco', data: anos.map(x => d.perfil.anos[x[0]] || 0), borderColor: CINZA, borderWidth: 1.5, pointRadius: 2, tension: .25, yAxisID: 'y2' },
      ] }, options: o });
      gaveta._chart = g;
    }, semMov ? 0 : 250);
  }
}

function fecharGaveta(imediato) {
  if (!gaveta.classList.contains('on')) return;
  gaveta.classList.remove('on'); veu.classList.remove('on'); gaveta.setAttribute('aria-hidden', 'true');
  setTimeout(() => { veu.hidden = true; gaveta._chart?.destroy(); }, imediato ? 0 : 400);
}
veu.onclick = () => fecharGaveta();

// ---------- validação ----------
function telaValidacao() {
  const v = IDX.validacao;
  const achou = v.filter(x => x.consenso === 3).length;
  return `<span class="idx">Validação</span><h1>O método encontra o que já se sabe.</h1>
    <p class="lead">Testamos o Rastro com associações já estabelecidas na literatura e nas bulas. ${achou} de ${v.length} têm concordância dos três métodos.</p>
    <section class="painel" style="margin-top:28px;overflow-x:auto">
      <table class="val"><thead><tr><th>Fármaco</th><th>Evento esperado</th><th>Referência</th><th class="n">Casos</th><th class="n">PRR</th><th class="n">IC025</th><th>Métodos</th></tr></thead>
      <tbody>${v.map(x => `<tr>
        <td>${x.slug ? `<a href="#/m/${x.slug}">${esc(x.drug)}</a>` : esc(x.drug)}</td><td>${esc(x.pt)}</td><td class="mudo">${esc(x.ref)}</td>
        <td class="n">${fmt(x.n)}</td><td class="n">${x.prr ?? '—'}</td><td class="n">${x.ic025 ?? '—'}</td>
        <td><span class="consenso">${[0, 1, 2].map(k => `<i class="${k < x.consenso ? 's' : ''}"></i>`).join('')}</span></td></tr>`).join('')}</tbody></table>
    </section>
    <section class="metodo">
      <h2>Conferido a cada geração dos dados</h2>
      <p>Esta tabela é recalculada sempre que os dados são gerados de novo, e um teste automatizado do projeto confere se estes sinais continuam aparecendo.</p>
    </section>
    <section class="metodo">
      <h2>Comparado com o painel da Anvisa</h2>
      <p>Em 21/12/2026, comparamos 3.605 princípios ativos, como registrados no arquivo aberto, com o <a href="${PAINEL_ANVISA}" target="_blank" rel="noopener">painel da Anvisa ↗</a>: 3.265 (90,57%) têm número idêntico e 3.527 (97,84%) têm diferença de até 1% ou 2 notificações. A comparação é feita antes dos agrupamentos do Rastro, e a divergência absoluta ponderada é de 0,65%.</p>
      <p>Cruzamos as notificações dos 340 princípios com número diferente. Em 326, a diferença vem inteiramente de casos com mais de uma notificação, que o painel conta uma vez por uma identificação mundial ausente do arquivo aberto. Nos outros 14, há também notificações com princípio ativo diferente entre as duas fontes ou que não aparecem na contagem do painel.</p>
    </section>`;
}

// ---------- referências (DOIs conferidos em doi.org) ----------
const REFS = [
  ['EVANS, S. J. W.; WALLER, P. C.; DAVIS, S. Use of proportional reporting ratios (PRRs) for signal generation from spontaneous adverse drug reaction reports. <b>Pharmacoepidemiology and Drug Safety</b>, v. 10, n. 6, p. 483-486, 2001.', '10.1002/pds.677'],
  ['ROTHMAN, K. J.; LANES, S.; SACKS, S. T. The reporting odds ratio and its advantages over the proportional reporting ratio. <b>Pharmacoepidemiology and Drug Safety</b>, v. 13, n. 8, p. 519-523, 2004.', '10.1002/pds.1001'],
  ['VAN PUIJENBROEK, E. P. <i>et al.</i> A comparison of measures of disproportionality for signal detection in spontaneous reporting systems for adverse drug reactions. <b>Pharmacoepidemiology and Drug Safety</b>, v. 11, n. 1, p. 3-10, 2002.', '10.1002/pds.668'],
  ['BATE, A. <i>et al.</i> A Bayesian neural network method for adverse drug reaction signal generation. <b>European Journal of Clinical Pharmacology</b>, v. 54, n. 4, p. 315-321, 1998.', '10.1007/s002280050466'],
  ['NORÉN, G. N.; HOPSTADIUS, J.; BATE, A. Shrinkage observed-to-expected ratios for robust and transparent large-scale pattern discovery. <b>Statistical Methods in Medical Research</b>, v. 22, n. 1, p. 57-69, 2013.', '10.1177/0962280211403604'],
  ['AGÊNCIA NACIONAL DE VIGILÂNCIA SANITÁRIA (Brasil). <b>Dados abertos: notificações em farmacovigilância</b>: documentação e dicionário de dados. Versão 1.00. Brasília: Anvisa, set. 2021. Disponível no Portal Brasileiro de Dados Abertos, junto aos arquivos do VigiMed.', ''],
];
const semTags = t => t.replace(/<[^>]+>/g, '');
const cit = (...n) => `<sup class="cit">${n.map(i => `<button type="button" data-ref="${i}" aria-label="Referência ${i}">${i}</button>`).join(',')}</sup>`;

const pop = Object.assign(document.createElement('div'), { className: 'ref-pop', role: 'dialog', hidden: true });
document.body.append(pop);
function abrirRef(btn) {
  const i = +btn.dataset.ref, [t, doi] = REFS[i - 1];
  pop.innerHTML = `<span class="idx">Referência ${i}</span><p>${t}</p>${doi ? `<a href="https://doi.org/${doi}" target="_blank" rel="noopener">https://doi.org/${doi}</a>` : ''}`;
  pop.hidden = false;
  const r = btn.getBoundingClientRect(), w = Math.min(380, innerWidth - 32);
  pop.style.width = w + 'px';
  pop.style.left = Math.max(16, Math.min(r.left - 20, innerWidth - w - 16)) + 'px';
  const h = pop.offsetHeight, abaixo = r.bottom + 10 + h < innerHeight;
  pop.style.top = (abaixo ? r.bottom + 10 : r.top - h - 10) + 'px';
  pop._de = btn;
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-ref]');
  if (b) { e.preventDefault(); e.stopPropagation(); pop._de === b && !pop.hidden ? (pop.hidden = true) : abrirRef(b); return; }
  if (!e.target.closest('.ref-pop')) pop.hidden = true;
}, true);
addEventListener('scroll', () => { pop.hidden = true; }, true);
document.addEventListener('keydown', e => { if (e.key === 'Escape') pop.hidden = true; });

// ---------- método ----------
function telaMetodo() {
  const passos = [['dados', 'Os dados'], ['tabela', 'A tabela 2×2'], ['medidas', 'As três medidas'], ['consenso', 'Quando chamamos de sinal'], ['limites', 'Limitações'], ['creditos', 'Créditos'], ['refs', 'Referências']];
  return `<span class="idx">Método</span><h1>Como calculamos.</h1>
  <p class="lead">Cinco passos, do dado bruto ao sinal. Cada medida segue o artigo que a definiu, citado ao lado.</p>
  <div class="met">
    <nav class="met-indice" aria-label="Passos do método">${passos.map(([id, t]) => `<a href="#/metodo" data-ir="${id}">${t}</a>`).join('')}</nav>
    <div class="metodo">
      <section id="dados"><span class="idx">01 / Dados</span><h2>Os dados</h2>
        <p>Usamos as ${fmt(IDX.N)} notificações do VigiMed, o sistema de notificação de eventos adversos da Anvisa, publicadas no Portal Brasileiro de Dados Abertos. Entram as notificações que têm ao menos um medicamento suspeito e uma reação.${cit(6)} Medicamentos concomitantes e não administrados não entram. Das ${fmt(IDX.exclusoes.total_arquivo)} notificações do arquivo, ficam de fora ${fmt(IDX.exclusoes.sem_suspeito)} sem medicamento suspeito, ${fmt(IDX.exclusoes.suspeito_sem_identificacao)} com suspeito sem nome nem princípio ativo e ${fmt(IDX.exclusoes.sem_reacao)} sem reação registrada. Cada reação é um termo preferido (PT) do MedDRA, o dicionário médico padrão da área. Os termos de local de aplicação, injeção e vacinação são somados num grupo analítico, e três termos sem correspondência no dicionário entram como vieram.</p>
        <p><b>Medicamentos por princípio ativo.</b> O mesmo fármaco aparece com vários nomes (Ozempic e semaglutida, Marevan e varfarina, Vancomycin e vancomicina). Cada linha de medicamento entra no grupo por uma destas regras, mostradas na página de cada fármaco:</p>
        <ul class="lista">
          <li><b>Princípio ativo registrado:</b> o princípio que o próprio VigiMed codificou naquela linha (WHODrug), presente em 99,5% das linhas de medicamento suspeito. Ignoramos maiúsculas, acentos, sais, hidratos, sufixos de biossimilar e a língua (vancomycin = vancomicina). Ésteres e formulações de depósito ficam separados, porque mudam o comportamento do fármaco. A exceção são poucos pró-fármacos de mesmo efeito, numa lista revisada (fosfato de clindamicina = clindamicina). Formulações lipossomais ficam em grupo próprio. Um nome comercial usado para dois fármacos vai para cada um conforme a linha.</li>
          <li><b>Correção pela bula:</b> marcas que o VigiMed codificou com outro fármaco, conferidas em bula ou pelo fabricante, via e indicação das próprias notificações. São ${fmt(IDX.n_corrigidas)} notificações, todas listadas abaixo.</li>
          <li><b>Sem princípio registrado:</b> o nome entra num grupo só se for inequívoco (lista revisada, como Wegovy → semaglutida); senão fica como veio.</li>
        </ul>
        <details class="agrupados"><summary>Ver as ${IDX.correcoes.length} correções de codificação</summary>
          <table class="val"><thead><tr><th>Nome na notificação</th><th>Registrado no VigiMed</th><th>Usado no Rastro</th><th class="n">Notificações</th></tr></thead>
          <tbody>${IDX.correcoes.map(x => `<tr><td>${esc(x.nome)}</td><td class="mudo">${esc(x.registrado.replaceAll('|', ' + '))}</td><td>${esc(x.corrigido)}</td><td class="n">${fmt(x.n)}</td></tr>`).join('')}</tbody></table></details>
        <p><b>Local de administração (agrupamento analítico).</b> Termos que só mudam o nome do local (dor no local de aplicação, de injeção ou de vacinação) pertencem ao mesmo grupo do MedDRA e foram somados como "no local de administração", para triagem de reações locais. Os termos originais continuam visíveis em cada relatório. Infusão, punção e incisão ficam separados.</p>
        <p><b>Gravidade e óbito.</b> Vêm da tabela de reações do VigiMed, reação por reação. Em ${fmt(IDX.exclusoes.aproveitadas_pela_notificacao)} notificações sem termo nessa tabela, usamos a lista de reações e a gravidade da própria notificação.</p></section>

      <section id="tabela"><span class="idx">02 / Tabela 2×2</span><h2>A tabela 2×2</h2>
        <p>Para cada par fármaco × evento, contamos as notificações em quatro grupos.${cit(3)}</p>
        <table class="t22"><thead><tr><th></th><th>Com o evento</th><th>Sem o evento</th></tr></thead>
          <tbody><tr><th>Com o fármaco</th><td class="c"><b>a</b></td><td><b>b</b></td></tr>
          <tr><th>Sem o fármaco</th><td><b>c</b></td><td><b>d</b></td></tr></tbody></table>
        <p>Se o fármaco não tivesse relação com o evento, a proporção a / (a + b) seria parecida com c / (c + d). As três medidas abaixo são formas diferentes de medir o quanto ela foge disso.</p>
        <p><b>Mínimo para entrar.</b> Analisamos fármacos com 20 notificações ou mais e pares com 3 casos ou mais. Outros ${fmt(IDX.pares_sem_comparacao)} pares ficam de fora porque o evento só aparece com aquele fármaco (c = 0), e sem comparação o PRR e o ROR não têm valor definido.</p></section>

      <section id="medidas"><span class="idx">03 / Medidas</span><h2>As três medidas</h2>
        <div class="medidas">
          <article><h3>PRR</h3><p class="nome">Razão de notificação proporcional</p>
            <div class="formula">PRR = [a / (a + b)] ÷ [c / (c + d)]</div>
            <p>Quantas vezes o evento é mais frequente nas notificações do fármaco do que no resto da base.</p>
            <p class="crit"><b>Sinal:</b> PRR ≥ 2, χ² ≥ 4 e 3 casos ou mais (critério de Evans).${cit(1)}</p></article>
          <article><h3>ROR</h3><p class="nome">Razão de chances de notificação</p>
            <div class="formula">ROR = (a × d) ÷ (b × c)<br>IC 95% = exp(ln ROR ± 1,96 × √(1/a + 1/b + 1/c + 1/d))</div>
            <p>A mesma pergunta em forma de razão de chances, com intervalo de confiança.</p>
            <p class="crit"><b>Sinal:</b> limite inferior do IC 95% acima de 1.${cit(2, 3)}</p></article>
          <article><h3>IC</h3><p class="nome">Componente de informação (IC), do método BCPNN</p>
            <div class="formula">IC = log₂ [(a + 0,5) ÷ (E + 0,5)]<br>E = (a + b)(a + c) ÷ N</div>
            <p>Medida usada pelo Uppsala Monitoring Centre (OMS) no VigiBase. Calculamos o IC com a correção +0,5 e o intervalo pela aproximação analítica de Norén, não a versão bayesiana completa do BCPNN. O +0,5 puxa para perto de zero os resultados com poucos casos.</p>
            <p class="crit"><b>Sinal:</b> limite inferior IC025 acima de 0, pela aproximação analítica de Norén.${cit(4, 5)}</p></article>
        </div></section>

      <section id="consenso"><span class="idx">04 / Consenso</span><h2>Quando chamamos de sinal</h2>
        <p>Cada par recebe de 0 a 3 pontos, um por método que aponta sinal. No site isso aparece como três bolinhas.</p>
        <ul class="niveis">
          <li><span class="consenso"><i class="s"></i><i class="s"></i><i class="s"></i></span><div><b>Concordância 3/3</b><br>Os três métodos concordam. Ainda é hipótese, não confirmação clínica. É o que mostramos por padrão.</div></li>
          <li><span class="consenso"><i class="s"></i><i></i><i></i></span><div><b>Sinal fraco</b><br>Um ou dois dos três métodos indicam desproporção.</div></li>
          <li><span class="consenso"><i></i><i></i><i></i></span><div><b>Sem sinal</b><br>Nenhum dos três métodos indica que o evento aparece mais do que o esperado.</div></li>
        </ul>
        <p>Comparar os métodos lado a lado mostra que eles concordam na maior parte dos sinais e divergem justamente quando há poucos casos.${cit(3)} Os três analisam os mesmos dados com critérios estatísticos diferentes: a concordância não equivale a três confirmações independentes nem comprova que o medicamento causou o evento.</p></section>

      <section id="limites"><span class="idx">05 / Limitações</span><h2>Limitações</h2>
        <ul class="lista">
          <li>Notificação espontânea tem subnotificação: a maioria dos eventos nunca é notificada.</li>
          <li>Medicamentos novos ou em evidência na mídia tendem a ser mais notificados, o que pode aumentar o sinal.</li>
          <li>Só entram medicamentos marcados como suspeitos por quem notificou. Essa marcação é uma avaliação do notificador, não uma confirmação de causalidade.</li>
          <li>Fora o local de administração, termos parecidos do MedDRA continuam separados. Por exemplo, neutropenia e agranulocitose.</li>
          <li>O agrupamento parte da codificação do VigiMed. Corrigimos os erros identificados, listados em Os dados.</li>
          <li>Em consultas ao painel da Anvisa, encontramos casos com mais de uma notificação e o mesmo ID mundial contados uma vez. Esse ID não vem no arquivo aberto, então o Rastro conta notificações e pode ficar acima do painel, como no Infliximabe. Não removemos duplicatas por semelhança, porque só o ID mundial identifica o mesmo caso com segurança. Notificações idênticas em UF, sexo, nascimento, início do evento, medicamentos e reações somam ${fmt(IDX.duplicatas_possiveis)} (${(100 * IDX.duplicatas_possiveis / IDX.N).toFixed(1).replace('.', ',')}% da base). Em 21/12/2026, medimos o efeito: sem elas, 104 dos 29.357 pares com concordância 3/3 deixariam de tê-la (0,35%). O efeito das repetições que só o ID mundial revela pode ser maior em alguns fármacos.</li>
          <li>Os números não servem para calcular taxas nem comparar a segurança de fármacos, porque não se sabe quantas pessoas usaram cada um.${cit(6)}</li>
          <li>Um sinal estatístico é uma hipótese a investigar. Não prova causalidade e não substitui a avaliação da Anvisa.</li>
        </ul></section>

      <section id="creditos"><h2>Créditos</h2>
        <ul class="lista">
          <li><b>Dados:</b> <a href="https://dados.gov.br/dados/conjuntos-dados/notificacoes-em-farmacovigilancia" target="_blank" rel="noopener">Notificações em Farmacovigilância</a>, VigiMed/Anvisa, publicados no Portal Brasileiro de Dados Abertos com licença Creative Commons Attribution. O Rastro agrupa nomes, corrige codificações e calcula as medidas a partir deles.</li>
          <li><b>Reações:</b> termos do MedDRA®, como constam nos dados da Anvisa. MedDRA® é a terminologia médica internacional desenvolvida no âmbito do ICH, que detém o registro da marca.</li>
          <li><b>Medicamentos:</b> codificados pela Anvisa com o WHODrug, do Uppsala Monitoring Centre.</li>
          <li>Projeto independente e gratuito, sem vínculo com essas instituições.</li>
        </ul></section>

      <section id="refs"><h2>Referências</h2>
        <ol class="refs">${REFS.map(([t, doi]) => `<li>${t}${doi ? ` DOI: <a href="https://doi.org/${doi}" target="_blank" rel="noopener">https://doi.org/${doi}</a>.` : ''}</li>`).join('')}</ol></section>
    </div>
  </div>`;
}

// ---------- início ----------
app.innerHTML = `<div class="esq" style="height:52px;width:60%"></div><div class="esq" style="height:60px;margin-top:28px;max-width:680px"></div><div class="esq" style="height:320px;margin-top:56px"></div>`;
fetch('data/index.json').then(r => r.json()).then(d => {
  IDX = d;
  fuse = new Fuse(d.drugs, { keys: ['drug', 'nomes'], threshold: 0.34, ignoreLocation: true, includeMatches: true });
  addEventListener('hashchange', rotear);
  rotear();
}).catch(err => {
  console.error(err);
  const dica = location.protocol === 'file:'
    ? 'A página foi aberta direto do arquivo. Abra pelo servidor: <code>http://localhost:8000</code>.'
    : `Erro: <code>${esc(err.message)}</code>. Recarregue com Ctrl+F5.`;
  app.innerHTML = `<div class="vazio">Não foi possível carregar os dados. ${dica}</div>`;
});
