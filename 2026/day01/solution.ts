/**
 * Advent of Code 2026 — Dia 1: Dusty Shed
 * https://adventofcode.com/2026/day/1
 *
 * `input` chega como string, sem a quebra de linha final.
 * Retorne `undefined` enquanto a parte não estiver pronta.
 */
import type { Answer } from "../../runner/types";

/** Respostas do example.txt (copie do enunciado) — o CLI confere pra você. */
export const expected: { part1?: Answer; part2?: Answer } = {
  part1: 186276,
  part2: 193050,
};

type Entry = [id: number, count: number];

/*
 * Padrão Strategy
 * ---------------
 * As duas partes seguem o mesmo fluxo; só muda a regra de ordenação.
 * Em vez de duplicar o fluxo, a regra que muda (a "estratégia") vira um
 * parâmetro, e o resto do código fica igual:
 *
 *   part1 ──┐
 *           ├──► solve(input, compare) ──► countIds ──► rankByCount(compare) ──► topWithTies ──► ×
 *   part2 ──┘     mostCommonFirst / leastCommonFirst
 *
 * Para um novo critério (ex.: desempatar pelo menor ID), basta criar outra
 * CompareFn. `solve` não muda: aberto para extensão, fechado para modificação.
 */

/** Regra de comparação do sort: negativo = `a` vem antes, positivo = `b` vem antes. */
type CompareFn = (a: Entry, b: Entry) => number;

const mostCommonFirst: CompareFn = ([, countA], [, countB]) => countB - countA; // decrescente
const leastCommonFirst: CompareFn = ([, countA], [, countB]) => countA - countB; // crescente

/** Etapa 1 — conta quantas vezes cada ID aparece, numa passada só. */
function countIds(input: string): Map<number, number> {
  const counts = new Map<number, number>();
  for (const line of input.split("\n")) {
    const id = Number(line.trim());
    // Na primeira vez que vemos o ID, get() devolve undefined → começa do 0.
    counts.set(id, (counts.get(id) ?? 0) + 1);
  }
  return counts;
}

/** Etapa 2 — pares [id, contagem] ordenados pela regra recebida. */
function rankByCount(counts: Map<number, number>, compare: CompareFn): Entry[] {
  return [...counts.entries()].sort(compare);
}

/**
 * Etapa 3 — pega os N primeiros do ranking; se houver empate na fronteira,
 * continua pegando enquanto a contagem for igual à do N-ésimo.
 * Ex.: contagens A=9 B=7 C=5 D=5 → top 3 = A, B, C e D.
 * Funciona nas duas direções porque compara por igualdade, não por ≥ ou ≤.
 */
function topWithTies(ranking: Entry[], n: number): Entry[] {
  if (ranking.length <= n) return ranking;
  const cutoff = ranking[n - 1][1]; // contagem do N-ésimo colocado
  let end = n;
  while (end < ranking.length && ranking[end][1] === cutoff) end++;
  return ranking.slice(0, end);
}

/** Fluxo comum às duas partes: conta, ordena, pega o top 3 e multiplica os IDs. */
function solve(input: string, compare: CompareFn): number {
  const ranking = rankByCount(countIds(input), compare);

  // Verificação da fronteira: se o 3º e o 4º empatarem, o top terá mais de 3 IDs.
  console.log("top 4 [id, contagem]:", ranking.slice(0, 4));

  return topWithTies(ranking, 3).reduce((product, [id]) => product * id, 1);
}

export function part1(input: string): Answer {
  return solve(input, mostCommonFirst);
}

export function part2(input: string): Answer {
  return solve(input, leastCommonFirst);
}
