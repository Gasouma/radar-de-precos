// Radar de Preços — lê docs/data/precos.json (gerado pelo coletor) e monta o painel.
// Ajuste o CONTATO antes de publicar.
const CONTATO = {
  whatsapp: "",   // ex.: "5511999999999" (só números, com DDI e DDD)
  email: "",      // ex.: "voce@exemplo.com"
  repositorio: "https://github.com/Gasouma/radar-de-precos"
};

const $ = (s) => document.querySelector(s);
const estado = { dados: null, loja: "Todas", selecionado: null };

const fmtMoeda = (v, moeda) => {
  if (v == null || isNaN(v)) return "—";
  try { return new Intl.NumberFormat("pt-BR", { style: "currency", currency: moeda || "BRL" }).format(v); }
  catch { return v.toFixed(2); }
};
const fmtPct = (v) => (v == null || isNaN(v)) ? "—" :
  (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + "%";
const fmtData = (iso, comHora) => {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  return d.toLocaleString("pt-BR", comHora
    ? { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "2-digit" });
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Só conta quedas relevantes (padrão 3%), para não inflar o número com oscilações mínimas.
const QUEDA_RELEVANTE_PCT = 3;
function contarQuedas(produtos) {
  let n = 0;
  for (const p of produtos) {
    const lim = p.limite_alerta_pct ?? QUEDA_RELEVANTE_PCT;
    const h = p.historico || [];
    for (let i = 1; i < h.length; i++) {
      if (h[i - 1].preco > 0 && (h[i - 1].preco - h[i].preco) / h[i - 1].preco * 100 >= lim) n++;
    }
  }
  return n;
}

function diasPeriodo(produtos) {
  const datas = produtos.flatMap((p) => (p.historico || []).map((x) => new Date(x.data).getTime())).filter((t) => !isNaN(t));
  if (!datas.length) return 0;
  return Math.max(1, Math.round((Math.max(...datas) - Math.min(...datas)) / 864e5) + 1);
}

function maiorQueda(produtos) {
  // maior queda entre o máximo do período e o preço atual
  let melhor = null;
  for (const p of produtos) {
    if (!p.maximo || p.preco_atual == null) continue;
    const pct = (p.preco_atual - p.maximo) / p.maximo * 100;
    if (melhor == null || pct < melhor) melhor = pct;
  }
  return melhor;
}

function sparkline(hist, w = 120, h = 32) {
  const pts = (hist || []).map((x) => x.preco).filter((v) => v != null);
  if (pts.length < 2) return "";
  const min = Math.min(...pts), max = Math.max(...pts), amp = max - min || 1;
  const xy = pts.map((v, i) => [i / (pts.length - 1) * (w - 4) + 2, h - 3 - (v - min) / amp * (h - 6)]);
  const d = xy.map(([x, y], i) => (i ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1)).join(" ");
  const fim = xy[xy.length - 1];
  const cor = pts[pts.length - 1] < pts[0] ? "var(--queda)" : pts[pts.length - 1] > pts[0] ? "var(--alta)" : "var(--texto-3)";
  return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">
    <path d="${d}" fill="none" stroke="${cor}" stroke-width="1.5"/>
    <circle cx="${fim[0]}" cy="${fim[1]}" r="2.5" fill="${cor}"/></svg>`;
}

function renderResumo(d) {
  const ps = d.produtos || [];
  const quedas = contarQuedas(ps);
  const dias = diasPeriodo(ps);
  $("#num-quedas").textContent = quedas.toLocaleString("pt-BR");
  $("#txt-quedas").textContent = `quedas de preço relevantes (${QUEDA_RELEVANTE_PCT}% ou mais) detectadas em ${dias} ${dias === 1 ? "dia" : "dias"} de monitoramento`;
  $("#k-produtos").textContent = ps.length;
  $("#k-lojas").textContent = new Set(ps.map((p) => p.loja)).size;
  const mq = maiorQueda(ps);
  $("#k-maior").textContent = mq == null || mq >= 0 ? "—" : "▼ " + fmtPct(mq);
  $("#k-coleta").textContent = fmtData(d.gerado_em, true);

  const algumSimulado = d.historico_simulado_ate || ps.some((p) => p.simulado);
  if (algumSimulado) {
    const av = $("#aviso-demo");
    av.hidden = false;
    av.textContent = d.historico_simulado_ate
      ? `Dados de demonstração: o histórico até ${fmtData(d.historico_simulado_ate)} é simulado a partir do preço real; depois disso, as coletas são reais.`
      : "Dados de demonstração: parte do histórico é simulada a partir do preço real.";
  }
}

function renderFiltros(d) {
  const lojas = ["Todas", ...new Set((d.produtos || []).map((p) => p.loja))];
  $("#filtros").innerHTML = lojas.map((l) =>
    `<button type="button" aria-pressed="${l === estado.loja}" data-loja="${esc(l)}">${esc(l)}</button>`).join("");
  $("#filtros").onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    estado.loja = b.dataset.loja;
    renderFiltros(d); renderTabela(d);
  };
}

function renderTabela(d) {
  const ps = (d.produtos || []).filter((p) => estado.loja === "Todas" || p.loja === estado.loja)
    .slice().sort((a, b) => (b.alerta - a.alerta) || ((a.variacao_pct ?? 0) - (b.variacao_pct ?? 0)));
  $("#linhas").innerHTML = ps.map((p) => {
    const v = p.variacao_pct;
    const cls = v == null || v === 0 ? "igual" : v < 0 ? "queda" : "alta";
    const seta = cls === "queda" ? "▼ " : cls === "alta" ? "▲ " : "";
    const classes = [p.alerta ? "alerta" : "", estado.selecionado === p.id ? "ativo" : ""].join(" ");
    return `<tr class="${classes}" data-id="${esc(p.id)}" tabindex="0">
      <td><span class="prod-nome">${esc(p.nome)}${p.alerta ? '<span class="selo-alerta">Alerta</span>' : ""}</span>
          <span class="prod-loja">${esc(p.loja)}</span></td>
      <td class="num preco">${fmtMoeda(p.preco_atual, p.moeda)}</td>
      <td class="num var ${cls}">${seta}${fmtPct(v)}</td>
      <td class="num minmax ocultar-m">${fmtMoeda(p.minimo, p.moeda)} · ${fmtMoeda(p.maximo, p.moeda)}</td>
      <td class="ocultar-m">${sparkline(p.historico)}</td></tr>`;
  }).join("") || `<tr><td colspan="5">Nenhum produto nesta loja.</td></tr>`;

  const escolher = (tr) => { if (!tr) return; estado.selecionado = tr.dataset.id; renderTabela(d); renderGrafico(d); };
  $("#linhas").onclick = (e) => escolher(e.target.closest("tr[data-id]"));
  $("#linhas").onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); escolher(e.target.closest("tr[data-id]")); } };
}

function renderGrafico(d) {
  const p = (d.produtos || []).find((x) => x.id === estado.selecionado);
  if (!p) return;
  $("#hist-nome").textContent = `${p.nome} — ${p.loja}`;
  const h = (p.historico || []).filter((x) => x.preco != null);
  const W = 960, H = 300, m = { t: 16, r: 16, b: 32, l: 72 };
  if (h.length < 2) { $("#grafico").innerHTML = `<p class="nota">Histórico insuficiente (precisa de 2 coletas ou mais).</p>`; return; }

  const vals = h.map((x) => x.preco);
  let min = Math.min(...vals), max = Math.max(...vals);
  const folga = (max - min) * 0.15 || max * 0.05; min -= folga; max += folga;
  const X = (i) => m.l + i / (h.length - 1) * (W - m.l - m.r);
  const Y = (v) => m.t + (1 - (v - min) / (max - min)) * (H - m.t - m.b);

  const linha = h.map((x, i) => (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(x.preco).toFixed(1)).join(" ");
  const area = linha + ` L${X(h.length - 1).toFixed(1)} ${H - m.b} L${m.l} ${H - m.b} Z`;
  const ticks = [0, 1, 2, 3].map((k) => min + (max - min) * k / 3);
  const iMin = vals.indexOf(Math.min(...vals));
  const passo = Math.max(1, Math.ceil(h.length / 6));
  const media = p.media ?? vals.reduce((a, b) => a + b, 0) / vals.length;

  $("#grafico").innerHTML = `<svg viewBox="0 0 ${W} ${H}">
    ${ticks.map((t) => `<line class="eixo" x1="${m.l}" x2="${W - m.r}" y1="${Y(t)}" y2="${Y(t)}"/>
      <text class="rotulo" x="${m.l - 10}" y="${Y(t) + 4}" text-anchor="end">${fmtMoeda(t, p.moeda)}</text>`).join("")}
    ${(() => { const vistos = new Set(); return h.map((x, i) => {
      const r = fmtData(x.data);
      if (!(i % passo === 0 || i === h.length - 1) || vistos.has(r)) return "";
      vistos.add(r);
      return `<text class="rotulo" x="${X(i)}" y="${H - 10}" text-anchor="middle">${r}</text>`;
    }).join(""); })()}
    <line class="guia" x1="${m.l}" x2="${W - m.r}" y1="${Y(media)}" y2="${Y(media)}"/>
    <text class="rotulo" x="${W - m.r}" y="${Y(media) - 6}" text-anchor="end">média</text>
    <path class="area" d="${area}"/><path class="linha" d="${linha}"/>
    <circle class="ponto-min" cx="${X(iMin)}" cy="${Y(vals[iMin])}" r="4.5"/>
    <circle class="ponto-fim" cx="${X(h.length - 1)}" cy="${Y(vals[vals.length - 1])}" r="5"/>
  </svg>`;
  $("#grafico").setAttribute("aria-label", `Histórico de ${p.nome}: de ${fmtMoeda(vals[0], p.moeda)} para ${fmtMoeda(vals[vals.length - 1], p.moeda)}`);

  $("#hist-dados").innerHTML = [
    ["Atual", fmtMoeda(p.preco_atual, p.moeda)],
    ["Mínimo", fmtMoeda(p.minimo, p.moeda)],
    ["Média", fmtMoeda(media, p.moeda)],
    ["Máximo", fmtMoeda(p.maximo, p.moeda)],
  ].map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
}

function configurarContato() {
  let href = "#contato";
  if (CONTATO.whatsapp) href = `https://wa.me/${CONTATO.whatsapp}?text=${encodeURIComponent("Olá! Vi o Radar de Preços e quero um monitor para o meu negócio.")}`;
  else if (CONTATO.email) href = `mailto:${CONTATO.email}?subject=${encodeURIComponent("Monitor de preços")}`;
  document.querySelectorAll("[data-cta]").forEach((a) => { a.href = href; if (href.startsWith("http")) a.target = "_blank"; });
  if (CONTATO.repositorio) $("#link-repo").href = CONTATO.repositorio; else $("#link-repo").hidden = true;
}

async function iniciar() {
  configurarContato();
  try {
    const r = await fetch("data/precos.json", { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    estado.dados = d;
    const ps = d.produtos || [];
    estado.selecionado = (ps.find((p) => p.alerta) || ps[0] || {}).id;
    renderResumo(d); renderFiltros(d); renderTabela(d); renderGrafico(d);
  } catch (e) {
    $("#linhas").innerHTML = `<tr><td colspan="5">Não foi possível carregar os dados (${esc(e.message)}). Abra pelo GitHub Pages ou por um servidor local.</td></tr>`;
  }
}
iniciar();
