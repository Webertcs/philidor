// Philidor - peças compartilhadas entre as telas: tema, som, tabuleiro e menu.

// ---------------- Configurações (ficam salvas neste navegador) ----------------
const TABULEIROS = {
  madeira: { nome: 'Madeira', clara: '#EBD9B4', escura: '#B07D52' },
  verde:   { nome: 'Verde',   clara: '#EEEED2', escura: '#769656' },
  marrom:  { nome: 'Marrom',  clara: '#F0D9B5', escura: '#B58863' },
  azul:    { nome: 'Azul',    clara: '#DEE3E6', escura: '#8CA2AD' },
  cinza:   { nome: 'Cinza',   clara: '#E0E0E0', escura: '#8E8E8E' },
  roxo:    { nome: 'Roxo',    clara: '#EDE4F5', escura: '#8E6FB0' },
};
const PECAS = {
  classicas: { nome: 'Clássicas' },
  cburnett:  { nome: 'Lichess', url: 'https://lichess1.org/assets/piece/cburnett/' },
  merida:    { nome: 'Merida',  url: 'https://lichess1.org/assets/piece/merida/' },
  alpha:     { nome: 'Alpha',   url: 'https://lichess1.org/assets/piece/alpha/' },
};
const cfg = { tabuleiro: 'madeira', pecas: 'classicas', som: true };
try { Object.assign(cfg, JSON.parse(localStorage.getItem('philidor-config') || '{}')); } catch (e) {}
function salvarCfg() { try { localStorage.setItem('philidor-config', JSON.stringify(cfg)); } catch (e) {} }

function aplicarTema() {
  const t = TABULEIROS[cfg.tabuleiro] || TABULEIROS.madeira;
  document.documentElement.style.setProperty('--clara', t.clara);
  document.documentElement.style.setProperty('--escura', t.escura);
}

// Cria o painel de configurações; aoMudar() é chamado para redesenhar a tela.
function criarConfig(aoMudar) {
  const dlg = document.createElement('dialog');
  dlg.id = 'config';
  dlg.innerHTML = `
    <h2>Configurações</h2>
    <div class="grupo"><div>Tabuleiro</div><div class="opcoes" id="optTabuleiro"></div></div>
    <div class="grupo"><div>Peças</div><div class="opcoes" id="optPecas"></div></div>
    <div class="grupo"><div>Som</div><div class="opcoes" id="optSom"></div></div>
    <button class="acao principal" id="btnFechar" style="width:100%">Pronto</button>`;
  document.body.appendChild(dlg);
  dlg.querySelector('#btnFechar').onclick = () => dlg.close();

  function montar() {
    const opt = (alvo, lista, chave, conteudo) => {
      const el = dlg.querySelector('#' + alvo); el.innerHTML = '';
      for (const [id, item] of Object.entries(lista)) {
        const b = document.createElement('button');
        b.className = 'opcao' + (cfg[chave] === id ? ' ativa' : '');
        b.innerHTML = conteudo(id, item);
        b.onclick = () => { cfg[chave] = id; salvarCfg(); aplicarTema(); montar(); aoMudar(); som('mover'); };
        el.appendChild(b);
      }
    };
    opt('optTabuleiro', TABULEIROS, 'tabuleiro', (id, t) =>
      `<span class="amostra"><span style="background:${t.clara}"></span><span style="background:${t.escura}"></span><span style="background:${t.escura}"></span><span style="background:${t.clara}"></span></span>${t.nome}`);
    opt('optPecas', PECAS, 'pecas', (id, p) =>
      p.url ? `<img src="${p.url}wN.svg" width="28" height="28" alt="" onerror="this.remove()">${p.nome}` : `<span style="font-size:26px;line-height:1">♞</span>${p.nome}`);
    const somEl = dlg.querySelector('#optSom'); somEl.innerHTML = '';
    for (const [v, nome] of [[true, 'Ligado'], [false, 'Desligado']]) {
      const b = document.createElement('button');
      b.className = 'opcao' + (cfg.som === v ? ' ativa' : '');
      b.textContent = nome;
      b.onclick = () => { cfg.som = v; salvarCfg(); montar(); som('mover'); };
      somEl.appendChild(b);
    }
  }
  return () => { montar(); dlg.showModal(); };
}

// ---------------- Acesso à API ----------------
// Na versão publicada, a API pode pedir uma chave (variável PHILIDOR_CHAVE no Netlify).
async function api(caminho, opcoes = {}) {
  let chave = '';
  try { chave = localStorage.getItem('philidor-chave') || ''; } catch (e) {}
  const r = await fetch(caminho, { ...opcoes, headers: { ...(opcoes.headers || {}), 'x-chave': chave } });
  if (r.status === 401) {
    const nova = prompt('Digite a chave de acesso do Philidor:');
    if (nova) {
      try { localStorage.setItem('philidor-chave', nova.trim()); } catch (e) {}
      return api(caminho, opcoes);
    }
    throw new Error('sem chave');
  }
  return r.json();
}

// ---------------- Menu (abas no celular, barra lateral no PC) ----------------
const ICONES_MENU = {
  'Início': '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
  'Treino': '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  'Armadilhas': '<path d="M12 3l9 4-9 4-9-4z"/><path d="M3 12l9 4 9-4"/><path d="M3 17l9 4 9-4"/>',
  'Erros': '<path d="M12 3l10 18H2z"/><path d="M12 10v5"/><path d="M12 18v.01"/>',
  'Aberturas': '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M9 8h6"/>',
  'Finais': '<path d="M5 21V4"/><path d="M5 4h12l-2.5 4L17 12H5"/>',
};
const CAVALO_PATH = 'M22 86 H78 V94 H22 Z M28 80 H72 V86 H28 Z M30 80 C30 68 36 62 44 56 L40 52 C34 54 28 54 24 48 L22 44 L40 26 L42 14 L50 20 C68 22 78 38 76 58 L72 80 Z M54 30 A3.5 3.5 0 1 1 53.9 30 Z';

function montarMenu(ativa) {
  const abas = [['/', 'Início'], ['/treino', 'Treino'], ['/aberturas', 'Aberturas'], ['/finais', 'Finais'],
                ['/armadilhas', 'Armadilhas'], ['/erros', 'Erros']];
  // Barra lateral (aparece só em tela larga)
  if (!document.querySelector('.lateral')) {
    const lado = document.createElement('aside');
    lado.className = 'lateral';
    lado.innerHTML = `<a href="/" class="logo" aria-label="Philidor"><svg width="32" height="32" viewBox="0 0 100 100" aria-hidden="true"><defs><linearGradient id="ouroMenu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F6DA8A"/><stop offset="1" stop-color="#A9781F"/></linearGradient></defs><path d="${CAVALO_PATH}" fill="url(#ouroMenu)" fill-rule="evenodd"/></svg></a>` +
      abas.map(([href, nome]) => `<a href="${href}" class="${nome === ativa ? 'ativa' : ''}"${nome === ativa ? ' aria-current="page"' : ''}>
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONES_MENU[nome]}</svg>${nome}</a>`).join('');
    document.body.prepend(lado);
    document.body.classList.add('com-lateral');
  }
  // Abas (celular)
  const nav = document.createElement('nav');
  nav.className = 'abas';
  nav.innerHTML = abas.map(([href, nome]) =>
    `<a href="${href}" class="${nome === ativa ? 'ativa' : ''}">${nome}</a>`).join('');
  setTimeout(() => { const a = nav.querySelector('.ativa'); if (a && nav.scrollWidth > nav.clientWidth) a.scrollIntoView({ inline: 'center', block: 'nearest' }); }, 0);
  return nav;
}

// Dias seguidos batendo a meta de puzzles (hoje ainda pode ser feito sem quebrar a sequência)
function calcularSequencia(treinoDias, meta) {
  const feitos = Object.fromEntries((treinoDias || []).map(d => [d.dia, +d.feitos]));
  const fmt = (d) => d.toLocaleDateString('en-CA', { timeZone: 'America/Sao_Paulo' });
  let dia = new Date(), seq = 0;
  if ((feitos[fmt(dia)] || 0) < meta) dia = new Date(dia.getTime() - 864e5);
  while ((feitos[fmt(dia)] || 0) >= meta) { seq++; dia = new Date(dia.getTime() - 864e5); }
  const hoje = feitos[fmt(new Date())] || 0;
  return { seq, hoje, bateuHoje: hoje >= meta };
}

// ---------------- Som (gerado no navegador, sem arquivos) ----------------
let _audio = null;
function som(tipo) {
  if (!cfg.som) return;
  try {
    _audio = _audio || new (window.AudioContext || window.webkitAudioContext)();
    const a = _audio, t0 = a.currentTime;
    const toc = (quando, volume, freq) => {
      const dur = 0.06;
      const buf = a.createBuffer(1, Math.floor(a.sampleRate * dur), a.sampleRate);
      const d = buf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / d.length, 4);
      const ruido = a.createBufferSource(); ruido.buffer = buf;
      const filtro = a.createBiquadFilter(); filtro.type = 'bandpass'; filtro.frequency.value = freq; filtro.Q.value = 1.2;
      const g = a.createGain(); g.gain.value = volume;
      ruido.connect(filtro).connect(g).connect(a.destination); ruido.start(t0 + quando);
      const osc = a.createOscillator(); osc.frequency.setValueAtTime(190, t0 + quando);
      osc.frequency.exponentialRampToValueAtTime(90, t0 + quando + 0.05);
      const g2 = a.createGain(); g2.gain.setValueAtTime(volume * 0.6, t0 + quando);
      g2.gain.exponentialRampToValueAtTime(0.001, t0 + quando + 0.07);
      osc.connect(g2).connect(a.destination); osc.start(t0 + quando); osc.stop(t0 + quando + 0.08);
    };
    const nota = (quando, freq, dur, volume, forma = 'sine') => {
      const o = a.createOscillator(); o.type = forma; o.frequency.value = freq;
      const g = a.createGain(); g.gain.setValueAtTime(volume, t0 + quando);
      g.gain.exponentialRampToValueAtTime(0.001, t0 + quando + dur);
      o.connect(g).connect(a.destination); o.start(t0 + quando); o.stop(t0 + quando + dur);
    };
    if (tipo === 'mover') toc(0, 0.9, 1600);
    if (tipo === 'capturar') { toc(0, 1.0, 1300); toc(0.05, 0.8, 2000); }
    if (tipo === 'xeque') { toc(0, 0.9, 1600); nota(0.04, 520, 0.15, 0.08, 'triangle'); }
    if (tipo === 'selecionar') toc(0, 0.25, 2600);
    if (tipo === 'certo') { nota(0.08, 660, 0.25, 0.15); nota(0.2, 990, 0.35, 0.15); }
    if (tipo === 'errado') nota(0, 180, 0.25, 0.12, 'triangle');
    if (tipo === 'vitoria') { nota(0, 523, 0.2, 0.14); nota(0.15, 659, 0.2, 0.14); nota(0.3, 784, 0.45, 0.14); }
  } catch (e) {}
}

// ---------------- Tabuleiro ----------------
const GLIFO = { k: '♚', q: '♛', r: '♜', b: '♝', n: '♞', p: '♟' };
const FILES = 'abcdefgh';
const nomeCasa = (l, c) => FILES[c] + (8 - l);
const coords = (sq) => [8 - +sq[1], FILES.indexOf(sq[0])];

function lerFEN(fen) {
  const [linhas, turno] = fen.split(' ');
  const pos = linhas.split('/').map(l => {
    const linha = [];
    for (const c of l) {
      if (/\d/.test(c)) for (let i = 0; i < +c; i++) linha.push(null);
      else linha.push(c);
    }
    return linha;
  });
  return { pos, vez: turno };
}

// Aplica um lance (formato e2e4) na posição. Devolve true se foi captura.
function aplicarLance(pos, uci) {
  const [l1, c1] = coords(uci.slice(0, 2)), [l2, c2] = coords(uci.slice(2, 4));
  let peca = pos[l1][c1];
  if (!peca) return false;
  const tipo = peca.toLowerCase();
  let captura = !!pos[l2][c2];
  if (tipo === 'p' && c1 !== c2 && !pos[l2][c2]) { pos[l1][c2] = null; captura = true; }  // en passant
  if (tipo === 'k' && Math.abs(c2 - c1) === 2) {                                          // roque
    const [cTorre, cDest] = c2 > c1 ? [7, 5] : [0, 3];
    pos[l1][cDest] = pos[l1][cTorre]; pos[l1][cTorre] = null;
  }
  if (tipo === 'p' && (l2 === 0 || l2 === 7)) {                                           // promoção
    const prom = uci[4] || 'q';
    peca = peca === peca.toUpperCase() ? prom.toUpperCase() : prom;
  }
  pos[l2][c2] = peca; pos[l1][c1] = null;
  return captura;
}

function _glifo(peca, branca) {
  const s = document.createElement('span');
  s.textContent = GLIFO[peca.toLowerCase()];
  s.className = branca ? 'branca' : 'preta';
  return s;
}

function _desenharPeca(casa, peca) {
  const conjunto = PECAS[cfg.pecas];
  const branca = peca === peca.toUpperCase();
  if (conjunto && conjunto.url) {
    const img = document.createElement('img');
    img.className = 'peca-img'; img.alt = '';
    img.src = `${conjunto.url}${branca ? 'w' : 'b'}${peca.toUpperCase()}.svg`;
    img.onerror = () => { img.replaceWith(_glifo(peca, branca)); };
    casa.appendChild(img);
  } else {
    casa.appendChild(_glifo(peca, branca));
  }
}

// opts: { pretas, marcas: {casa: classe}, selecionada, alvos: [casas], aoClicar(casa) }
function desenharTabuleiro(el, pos, opts = {}) {
  el.innerHTML = '';
  const marcas = opts.marcas || {}, alvos = opts.alvos || [];
  for (let i = 0; i < 8; i++) {
    for (let j = 0; j < 8; j++) {
      const l = opts.pretas ? 7 - i : i, c = opts.pretas ? 7 - j : j;
      const sq = nomeCasa(l, c);
      const peca = pos[l][c];
      const b = document.createElement('button');
      b.className = 'casa ' + ((l + c) % 2 ? 'escura' : 'clara');
      if (marcas[sq]) b.classList.add(marcas[sq]);
      if (opts.selecionada === sq) b.classList.add('sel');
      b.setAttribute('aria-label', sq + (peca ? ' ' + peca : ''));
      b.dataset.casa = sq;
      if (peca) _desenharPeca(b, peca);
      if (alvos.includes(sq)) {
        const m = document.createElement('span');
        m.className = peca ? 'anel' : 'ponto';
        b.appendChild(m);
      }
      if (i === 7) { const f = document.createElement('span'); f.className = 'coord f'; f.textContent = FILES[c]; b.appendChild(f); }
      if (j === 0) { const r = document.createElement('span'); r.className = 'coord r'; r.textContent = 8 - l; b.appendChild(r); }
      if (opts.aoClicar) b.onclick = () => opts.aoClicar(sq);
      el.appendChild(b);
    }
  }
  el._pretas = !!opts.pretas;
  el._opts = opts;
  _prepararSetas(el);
  _prepararArrasto(el);
  _desenharSetas(el);
}

// ---------------- Arrastar peças ----------------
// Funciona junto com o clique: arrastar = clicar na peça + clicar na casa de destino.
// Assim cada página só precisa do aoClicar, e as regras (lance certo, errado, ilegal) continuam as mesmas.
function _prepararArrasto(el) {
  if (el._arrastoPreparado) return;
  el._arrastoPreparado = true;
  let ini = null, fantasma = null, sobre = null;
  const casaNoPonto = (x, y) => {
    const alvo = document.elementFromPoint(x, y);
    const b = alvo && alvo.closest && alvo.closest('[data-casa]');
    return b && el.contains(b) ? b.dataset.casa : null;
  };
  const marcarSobre = (sq) => {
    if (sobre === sq) return;
    el.querySelectorAll('.sobre').forEach(b => b.classList.remove('sobre'));
    sobre = sq;
    if (sq) { const b = el.querySelector(`[data-casa="${sq}"]`); if (b) b.classList.add('sobre'); }
  };
  const esconderOrigem = () => {
    const b = ini && el.querySelector(`[data-casa="${ini.casa}"]`);
    if (b) b.classList.add('origem-arrasto');
  };
  const acabar = () => {
    if (fantasma) fantasma.remove();
    fantasma = null; marcarSobre(null);
    el.querySelectorAll('.origem-arrasto').forEach(b => b.classList.remove('origem-arrasto'));
    ini = null;
    window.removeEventListener('pointermove', mover);
    window.removeEventListener('pointerup', soltar);
    window.removeEventListener('pointercancel', cancelar);
  };
  const mover = (e) => {
    if (!ini || e.pointerId !== ini.id) return;
    if (!fantasma) {
      if (Math.hypot(e.clientX - ini.x, e.clientY - ini.y) < 6) return;  // ainda é um clique
      const opts = el._opts || {};
      if (opts.selecionada !== ini.casa && opts.aoClicar) opts.aoClicar(ini.casa);  // seleciona (mostra as casas)
      if ((el._opts || {}).selecionada !== ini.casa) {   // não era peça sua: vira um clique comum
        el._ignorarClique = true;
        window.addEventListener('pointerup', () => setTimeout(() => { el._ignorarClique = false; }, 0), { once: true });
        acabar(); return;
      }
      const b = el.querySelector(`[data-casa="${ini.casa}"]`);
      const peca = b && b.querySelector('.peca-img, .branca, .preta');
      if (!peca) { acabar(); return; }
      const tam = b.getBoundingClientRect().width;
      fantasma = peca.cloneNode(true);
      fantasma.classList.add('fantasma');
      Object.assign(fantasma.style, { width: tam + 'px', height: tam + 'px', fontSize: getComputedStyle(b).fontSize });
      document.body.appendChild(fantasma);
      esconderOrigem();
    }
    const tam = parseFloat(fantasma.style.width);
    fantasma.style.transform = `translate(${e.clientX - tam / 2}px, ${e.clientY - tam / 2}px) scale(1.12)`;
    marcarSobre(casaNoPonto(e.clientX, e.clientY));
    esconderOrigem();
    e.preventDefault();
  };
  const soltar = (e) => {
    if (!ini || e.pointerId !== ini.id) return;
    const arrastou = !!fantasma, de = ini.casa;
    const para = arrastou ? casaNoPonto(e.clientX, e.clientY) : null;
    acabar();
    if (!arrastou) return;                   // foi só um clique: o onclick da casa cuida
    el._ignorarClique = true;                // o navegador ainda manda um "click" depois do arrasto
    setTimeout(() => { el._ignorarClique = false; }, 0);
    const opts = el._opts || {};
    if (para && para !== de && opts.aoClicar) opts.aoClicar(para);   // solto na mesma casa: continua selecionada
  };
  const cancelar = () => acabar();
  el.addEventListener('click', (e) => {
    if (el._ignorarClique) { e.stopPropagation(); e.preventDefault(); el._ignorarClique = false; }
  }, true);
  el.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !(el._opts && el._opts.aoClicar)) return;
    const b = e.target.closest && e.target.closest('[data-casa]');
    if (!b || !b.querySelector('.peca-img, .branca, .preta')) return;
    ini = { casa: b.dataset.casa, x: e.clientX, y: e.clientY, id: e.pointerId };
    window.addEventListener('pointermove', mover, { passive: false });
    window.addEventListener('pointerup', soltar);
    window.addEventListener('pointercancel', cancelar);
  });
}

// ---------------- Setas e marcações com o botão direito (como no Chess.com e no Lichess) ----------------
// Botão direito arrastando: seta. Botão direito sem arrastar: círculo na casa. Botão esquerdo: limpa tudo.
// Segurando Shift: verde · Ctrl: vermelho · Alt: azul · sem tecla: laranja.
// Seta de cavalo sai em "L", como o movimento dele.
const CORES_SETA = { padrao: '#F0A030', shift: '#5BC489', ctrl: '#F07A6A', alt: '#5B9BF0' };

function limparSetas(el) { if (el) { el._setas = []; _desenharSetas(el); } }

function _corDoEvento(e) {
  return e.shiftKey ? CORES_SETA.shift : e.ctrlKey ? CORES_SETA.ctrl : e.altKey ? CORES_SETA.alt : CORES_SETA.padrao;
}

function _prepararSetas(el) {
  if (el._setasPreparado) return;
  el._setasPreparado = true;
  el._setas = el._setas || [];
  el.style.position = el.style.position || 'relative';
  const casaDe = (e) => { const b = e.target.closest && e.target.closest('[data-casa]'); return b ? b.dataset.casa : null; };
  el.addEventListener('contextmenu', (e) => e.preventDefault());
  el.addEventListener('mousedown', (e) => {
    if (e.button === 2) { el._inicioSeta = casaDe(e); e.preventDefault(); }
    else if (e.button === 0 && el._setas.length) { el._setas = []; _desenharSetas(el); }
  });
  el.addEventListener('mouseup', (e) => {
    if (e.button !== 2 || !el._inicioSeta) return;
    const de = el._inicioSeta, para = casaDe(e) || de, cor = _corDoEvento(e);
    el._inicioSeta = null;
    const igual = el._setas.findIndex(s => s.de === de && s.para === para);
    if (igual >= 0) {
      const mesmaCor = el._setas[igual].cor === cor;
      el._setas.splice(igual, 1);
      if (!mesmaCor) el._setas.push({ de, para, cor });
    } else {
      el._setas.push({ de, para, cor });
    }
    _desenharSetas(el);
  });
}

function _desenharSetas(el) {
  let svg = el.querySelector(':scope > svg.setas');
  if (!svg) {
    svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'setas');
    svg.setAttribute('viewBox', '0 0 8 8');
    svg.setAttribute('aria-hidden', 'true');
  }
  el.appendChild(svg);  // sempre por cima das casas
  const centro = (sq) => {
    let c = FILES.indexOf(sq[0]), l = 8 - +sq[1];
    if (el._pretas) { c = 7 - c; l = 7 - l; }
    return [c + 0.5, l + 0.5];
  };
  const cores = [...new Set((el._setas || []).map(s => s.cor))];
  let html = '<defs>' + cores.map((cor, k) =>
    `<marker id="ponta${k}" viewBox="0 0 10 10" refX="4" refY="5" markerWidth="2.6" markerHeight="2.6" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="${cor}"/></marker>`).join('') + '</defs>';
  for (const s of (el._setas || [])) {
    const [x1, y1] = centro(s.de), [x2, y2] = centro(s.para);
    const k = cores.indexOf(s.cor);
    if (s.de === s.para) {
      html += `<circle cx="${x1}" cy="${y1}" r="0.44" fill="none" stroke="${s.cor}" stroke-width="0.08" opacity="0.85"/>`;
      continue;
    }
    const dx = x2 - x1, dy = y2 - y1;
    const cavalo = (Math.abs(dx) === 1 && Math.abs(dy) === 2) || (Math.abs(dx) === 2 && Math.abs(dy) === 1);
    const encurta = (ax, ay, bx, by) => {  // termina um pouco antes do centro da casa, para a ponta caber
      const d = Math.hypot(bx - ax, by - ay) || 1, r = 0.32;
      return [bx - (bx - ax) / d * r, by - (by - ay) / d * r];
    };
    let d;
    if (cavalo) {
      const [cx, cy] = Math.abs(dy) > Math.abs(dx) ? [x1, y2] : [x2, y1];  // anda primeiro no lado maior do "L"
      const [ex, ey] = encurta(cx, cy, x2, y2);
      d = `M${x1} ${y1} L${cx} ${cy} L${ex} ${ey}`;
    } else {
      const [ex, ey] = encurta(x1, y1, x2, y2);
      d = `M${x1} ${y1} L${ex} ${ey}`;
    }
    html += `<path d="${d}" fill="none" stroke="${s.cor}" stroke-width="0.17" stroke-linejoin="round" stroke-linecap="round" opacity="0.85" marker-end="url(#ponta${k})"/>`;
  }
  svg.innerHTML = html;
}

// ---------------- Painel: período e nomes ----------------
const META_DIARIA = 10;
const PERIODOS = [[7, '7 dias'], [30, '30 dias'], [3650, 'Tudo']];
let periodo = 7;
try { periodo = +localStorage.getItem('philidor-periodo') || 7; } catch (e) {}

// Monta os botões de período; aoMudar(dias) recarrega a tela.
function montarPeriodo(el, aoMudar) {
  el.className = 'abas';
  el.innerHTML = '';
  for (const [d, nome] of PERIODOS) {
    const a = document.createElement('a');
    a.href = '#'; a.textContent = nome;
    if (d === periodo) a.className = 'ativa';
    a.onclick = (e) => {
      e.preventDefault(); periodo = d;
      try { localStorage.setItem('philidor-periodo', d); } catch (err) {}
      montarPeriodo(el, aoMudar); aoMudar(d);
    };
    el.appendChild(a);
  }
}

async function carregarPainel() {
  return api('/api/painel?dias=' + periodo);
}

const NOMES_ABERTURA = {
  'French Defense': 'Defesa Francesa', 'Sicilian Defense': 'Defesa Siciliana', 'Italian Game': 'Italiana',
  'Caro Kann Defense': 'Caro-Kann', 'Queens Pawn Opening': 'Peão da Dama', 'Reti Opening': 'Abertura Réti',
  'Bishops Opening': 'Abertura do Bispo', 'Indian Game': 'Defesa Índia', 'Modern Defense': 'Defesa Moderna',
  'Philidor Defense': 'Defesa Philidor', 'Scandinavian Defense': 'Defesa Escandinava', 'Ruy Lopez Opening': 'Ruy Lopez',
  'Englund Gambit': 'Gambito Englund', 'Kings Pawn Opening': 'Peão do Rei', 'Pirc Defense': 'Defesa Pirc',
  'Scotch Game': 'Escocesa', 'Vienna Game': 'Vienense', 'Petrovs Defense': 'Defesa Petrov', 'Russian Game': 'Defesa Petrov',
  'Kings Indian Defense': 'Índia do Rei', 'Kings Indian Attack': 'Ataque Índio do Rei', 'Queens Gambit': 'Gambito da Dama',
  'London System': 'Sistema Londres', 'Center Game': 'Jogo do Centro', 'Alekhines Defense': 'Defesa Alekhine',
  'Dutch Defense': 'Defesa Holandesa', 'English Opening': 'Inglesa', 'Four Knights Game': 'Quatro Cavalos',
  'Three Knights Opening': 'Três Cavalos', 'Owen Defense': 'Defesa Owen', 'Kings Gambit': 'Gambito do Rei',
  'Slav Defense': 'Defesa Eslava', 'Nimzowitsch Defense': 'Defesa Nimzowitsch', 'Nimzo Larsen Attack': 'Ataque Nimzo-Larsen',
  'Two Knights Defense': 'Dois Cavalos', 'Ponziani Opening': 'Ponziani', 'Damiano Defense': 'Defesa Damiano',
  'Elephant Gambit': 'Gambito Elefante', 'Latvian Gambit': 'Gambito Letão', 'Grob Opening': 'Abertura Grob',
  'Polish Opening': 'Abertura Polonesa', 'Birds Opening': 'Abertura Bird', 'Benoni Defense': 'Defesa Benoni',
  'Grunfeld Defense': 'Defesa Grünfeld', 'Nimzo Indian Defense': 'Nimzo-Índia', 'Queens Indian Defense': 'Índia da Dama',
  'Catalan Opening': 'Catalã', 'Trompowsky Attack': 'Ataque Trompowsky', 'Budapest Defense': 'Gambito Budapeste',
  'Hungarian Opening': 'Abertura Húngara', 'Van t Kruijs Opening': 'Abertura Van\'t Kruijs', 'Desconhecida': 'Desconhecida',
};
const nomeAbertura = (n) => NOMES_ABERTURA[n] || n || 'Desconhecida';
const corDe = (v, bom, medio) => v >= bom ? 'var(--verde)' : v >= medio ? 'var(--dourado)' : 'var(--vermelho)';
const dataCurta = (iso) => new Date(iso).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
