// Philidor - API publicada (Netlify Functions + Neon)
// Responde as mesmas rotas do servidor local (web/servidor.py).
import { neon } from '@neondatabase/serverless';

const sql = neon(process.env.DATABASE_URL || process.env.NETLIFY_DATABASE_URL);
const HOJE = "(now() AT TIME ZONE 'America/Sao_Paulo')::date";

const json = (dados, status = 200) => new Response(JSON.stringify(dados), {
  status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' },
});

// Consultas do painel (geradas a partir de web/servidor.py)
const PAINEL = {
  geral: { um: true, usaDias: true, sql: "SELECT count(*) AS partidas, count(*) FILTER (WHERE resultado = 'vitoria') AS vitorias, count(*) FILTER (WHERE resultado = 'derrota') AS derrotas, count(*) FILTER (WHERE resultado = 'empate') AS empates, round(avg(precisao), 1) AS precisao, round(avg(erros_graves), 1) AS graves_por_partida FROM partidas p WHERE p.data >= now() - make_interval(days => $1)" },
  por_cor: { um: false, usaDias: true, sql: "SELECT cor, count(*) AS n, round(100 * avg((resultado = 'vitoria')::int)) AS vit, round(avg(precisao), 1) AS prec FROM partidas p WHERE p.data >= now() - make_interval(days => $1) GROUP BY cor" },
  rating_atual: { um: true, usaDias: false, sql: "SELECT meu_rating, data FROM partidas p WHERE ritmo = 'blitz' ORDER BY data DESC LIMIT 1" },
  rating_inicio: { um: true, usaDias: true, sql: "SELECT meu_rating FROM partidas p WHERE ritmo = 'blitz' AND p.data >= now() - make_interval(days => $1) ORDER BY data ASC LIMIT 1" },
  por_dia: { um: false, usaDias: true, sql: "SELECT to_char((p.data AT TIME ZONE 'America/Sao_Paulo')::date, 'YYYY-MM-DD') AS dia, count(*) AS n, round(avg(precisao), 1) AS prec, round(100 * avg((resultado = 'vitoria')::int)) AS vit FROM partidas p WHERE p.data >= now() - make_interval(days => $1) GROUP BY 1 ORDER BY 1" },
  fases: { um: false, usaDias: true, sql: "SELECT l.fase, round(avg(l.precisao), 1) AS prec, count(*) FILTER (WHERE l.tipo = 'erro grave') AS graves, count(*) AS lances FROM lances l JOIN partidas p ON p.url = l.partida_url WHERE p.data >= now() - make_interval(days => $1) GROUP BY 1" },
  relogio: { um: false, usaDias: true, sql: "SELECT l.pouco_tempo, count(*) AS lances, count(*) FILTER (WHERE l.tipo = 'erro grave') AS graves FROM lances l JOIN partidas p ON p.url = l.partida_url WHERE p.data >= now() - make_interval(days => $1) GROUP BY 1" },
  tilt: { um: true, usaDias: true, sql: "WITH o AS (SELECT resultado, lag(resultado) OVER (ORDER BY data) AS ant, lag(resultado, 2) OVER (ORDER BY data) AS ant2 FROM partidas p WHERE p.data >= now() - make_interval(days => $1)) SELECT count(*) FILTER (WHERE ant = 'vitoria') AS n_vitoria, round(100 * avg((resultado = 'vitoria')::int) FILTER (WHERE ant = 'vitoria')) AS vit_vitoria, count(*) FILTER (WHERE ant = 'derrota') AS n_derrota, round(100 * avg((resultado = 'vitoria')::int) FILTER (WHERE ant = 'derrota')) AS vit_derrota, count(*) FILTER (WHERE ant = 'derrota' AND ant2 = 'derrota') AS n_2derrotas, round(100 * avg((resultado = 'vitoria')::int) FILTER (WHERE ant = 'derrota' AND ant2 = 'derrota')) AS vit_2derrotas FROM o" },
  horario: { um: false, usaDias: true, sql: "SELECT faixa, ordem, count(*) AS n, round(100 * avg((resultado = 'vitoria')::int)) AS vit, round(avg(precisao), 1) AS prec FROM (SELECT CASE WHEN h < 6 THEN 'Madrugada' WHEN h < 12 THEN 'Manhã' WHEN h < 18 THEN 'Tarde' ELSE 'Noite' END AS faixa, CASE WHEN h < 6 THEN 1 WHEN h < 12 THEN 2 WHEN h < 18 THEN 3 ELSE 4 END AS ordem, resultado, precisao FROM (SELECT extract(hour FROM p.data AT TIME ZONE 'America/Sao_Paulo') AS h, resultado, precisao FROM partidas p WHERE p.data >= now() - make_interval(days => $1)) x) y GROUP BY faixa, ordem ORDER BY ordem" },
  piores: { um: false, usaDias: true, sql: "SELECT e.lance_jogado, e.melhor_lance, e.fase, e.perda, e.lance_n, e.relogio, p.url, p.data, p.cor, p.adversario, p.abertura_familia FROM erros e JOIN partidas p ON p.url = e.partida_url WHERE p.data >= now() - make_interval(days => $1) ORDER BY e.perda DESC LIMIT 5" },
  aberturas: { um: false, usaDias: true, sql: "SELECT abertura_familia AS familia, cor, count(*) AS n, round(100 * avg((resultado = 'vitoria')::int)) AS vit, round(avg(precisao), 1) AS prec, round(avg(erros_graves), 1) AS graves FROM partidas p WHERE p.data >= now() - make_interval(days => $1) GROUP BY 1, 2 ORDER BY 3 DESC" },
  treino: { um: true, usaDias: false, sql: "SELECT count(*) AS tentativas, count(*) FILTER (WHERE acertou) AS acertos, count(DISTINCT erro_id) AS puzzles FROM tentativas" },
  treino_dias: { um: false, usaDias: false, sql: "SELECT to_char((quando AT TIME ZONE 'America/Sao_Paulo')::date, 'YYYY-MM-DD') AS dia, count(*) AS feitos, count(*) FILTER (WHERE acertou) AS acertos FROM tentativas WHERE quando >= now() - interval '120 days' GROUP BY 1 ORDER BY 1 DESC" }
};

async function resumo() {
  const [r] = await sql.query(`
    SELECT
      (SELECT count(*) FROM tentativas
        WHERE (quando AT TIME ZONE 'America/Sao_Paulo')::date = ${HOJE}) AS feitos_hoje,
      (SELECT count(*) FROM tentativas
        WHERE (quando AT TIME ZONE 'America/Sao_Paulo')::date = ${HOJE} AND acertou) AS acertos_hoje,
      (SELECT count(*) FROM treino
        WHERE proxima_revisao <= ${HOJE}
          AND (ultima_tentativa IS NULL
               OR (ultima_tentativa AT TIME ZONE 'America/Sao_Paulo')::date < ${HOJE})) AS faltam_hoje,
      (SELECT count(*) FROM treino) AS total`);
  return r;
}

async function proximoPuzzle() {
  const [p] = await sql.query(`
    SELECT e.id, e.fen, e.tipo, e.lance_jogado, e.melhor_lance, e.melhor_uci, e.cor,
           e.fase, e.lance_n, e.perda, e.relogio, e.legais, e.capturas, e.explicacao,
           p.url, p.data, p.adversario, p.rating_adversario, p.abertura_familia,
           t.tentativas, t.acertos
    FROM treino t
    JOIN erros e ON e.id = t.erro_id
    JOIN partidas p ON p.url = e.partida_url
    WHERE t.proxima_revisao <= ${HOJE}
      AND (t.ultima_tentativa IS NULL
           OR (t.ultima_tentativa AT TIME ZONE 'America/Sao_Paulo')::date < ${HOJE})
      AND e.melhor_uci IS NOT NULL
    ORDER BY (e.fase = 'meio-jogo') DESC, (e.tipo = 'erro grave') DESC, random()
    LIMIT 1`);
  return p || null;
}

async function registrar(erroId, acertou, usouDica) {
  const [atual] = await sql.query('SELECT intervalo_dias FROM treino WHERE erro_id = $1', [erroId]);
  if (!atual) return null;
  const intervalo = Number(atual.intervalo_dias);
  // Repetição espaçada: acertou -> volta em 3, 6, 12... dias; errou -> volta amanhã
  const novo = acertou ? (intervalo === 0 ? 3 : intervalo * 2) : 1;
  await sql.query(`
    UPDATE treino SET tentativas = tentativas + 1, acertos = acertos + $1,
                      intervalo_dias = $2, proxima_revisao = ${HOJE} + $2::int, ultima_tentativa = now()
    WHERE erro_id = $3`, [acertou ? 1 : 0, novo, erroId]);
  await sql.query('INSERT INTO tentativas (erro_id, acertou, usou_dica) VALUES ($1, $2, $3)',
    [erroId, acertou, usouDica]);
  return novo;
}

async function painel(dias) {
  const saida = { dias };
  for (const [nome, c] of Object.entries(PAINEL)) {
    const linhas = await sql.query(c.sql, c.usaDias ? [dias] : []);
    saida[nome] = c.um ? (linhas[0] || null) : linhas;
  }
  return saida;
}

export default async (req) => {
  const chave = process.env.PHILIDOR_CHAVE;
  if (chave && req.headers.get('x-chave') !== chave) return json({ erro: 'chave inválida' }, 401);

  const url = new URL(req.url);
  const rota = url.pathname.replace(/\/+$/, '');
  try {
    if (req.method === 'GET') {
      if (rota === '/api/proximo') return json({ puzzle: await proximoPuzzle(), resumo: await resumo() });
      if (rota === '/api/resumo') return json(await resumo());
      if (rota === '/api/painel') {
        const dias = Math.max(1, Math.min(parseInt(url.searchParams.get('dias'), 10) || 7, 3650));
        return json(await painel(dias));
      }
      if (rota === '/api/armadilhas/progresso')
        return json(await sql.query('SELECT id, tentativas, sem_erro, ultima FROM armadilhas_progresso'));
    }
    if (req.method === 'POST') {
      const d = await req.json().catch(() => ({}));
      if (rota === '/api/resposta') {
        const dias = await registrar(parseInt(d.erro_id, 10), !!d.acertou, !!d.usou_dica);
        return json({ volta_em_dias: dias, resumo: await resumo() });
      }
      if (rota === '/api/armadilhas/progresso') {
        await sql.query(`
          INSERT INTO armadilhas_progresso (id, tentativas, sem_erro, ultima)
          VALUES ($1, 1, $2, now())
          ON CONFLICT (id) DO UPDATE SET tentativas = armadilhas_progresso.tentativas + 1,
            sem_erro = armadilhas_progresso.sem_erro + EXCLUDED.sem_erro, ultima = now()`,
          [String(d.id || '').slice(0, 80), d.sem_erro ? 1 : 0]);
        return json({ ok: true });
      }
    }
    return json({ erro: 'não encontrado' }, 404);
  } catch (e) {
    console.error(e);
    return json({ erro: String(e.message || e) }, 500);
  }
};

export const config = { path: '/api/*' };
