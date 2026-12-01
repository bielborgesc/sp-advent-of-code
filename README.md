# 🎄 sp-advent-of-code

Minhas soluções do [Advent of Code](https://adventofcode.com) em **TypeScript** e um terminal
gamificado em **Python** que baixa enunciados, roda as soluções e submete respostas. É o mesmo
código todo ano.

```
./aoc
```

## Como funciona

```
                 ┌──────────────────────── ./aoc (Python) ────────────────────────┐
 adventofcode ◄──┤ client.py   GET enunciado/input · POST resposta (cookie .env)  │
     .com        │ parsing.py  HTML → puzzle.md · lê "too high", "wait 5m"…        │
                 │ state.py    estrelas, tentativas, cooldowns  (.aoc/state.json)  │
                 │ game.py     XP, níveis, sequência, conquistas                   │
                 │ ui.py/app   árvore de estrelas, menus, celebração               │
                 └───────────────┬────────────────────────────────────────────────┘
                                 │ bun runner/run.ts <ano> <dia> <parte> <arquivo>
                                 ▼
                  2026/day01/solution.ts  →  part1(input) / part2(input)
```

## Primeira vez

1. Requisitos: Python 3.11+ e [Bun](https://bun.sh). Na primeira execução, o `./aoc` cria o
   `.venv` e instala as dependências.
2. `bun install` (opcional, só para ter os tipos do Bun no editor).
3. Rode `./aoc`. Sem sessão configurada, ele mostra como copiar o cookie `session` do navegador
   (F12 → Application → Cookies) e salva no `.env`.

## Fluxo de um dia

1. 🎯 **Puzzle de hoje**: na primeira visita, baixa `puzzle.md`, `input.txt` e `example.txt` e cria o `solution.ts`.
2. 📜 **Ler enunciado** e 💻 **Abrir no VS Code**.
3. Implemente `part1()` e preencha `expected.part1` com a resposta do exemplo.
4. 🧪 **Testar com o exemplo** mostra ✅ ou ❌ comparando com `expected`.
5. ▶️ **Rodar com o input**, depois 🚀 **Submeter**. Ao acertar, o CLI baixa a parte 2 sozinho.

Se o exemplo da parte 2 for diferente, salve-o em `example2.txt`.

### Proteções antes de submeter

Errar gera espera no site. Por isso, o CLI **não envia** respostas que ele já sabe que estão
erradas: ele bloqueia as repetidas, as que ficam fora do intervalo indicado por "too high" ou
"too low" e as enviadas durante um cooldown. Ele também espera 3 s entre requisições e se
identifica pelo User-Agent, seguindo as
[regras de automação do AoC](https://www.reddit.com/r/adventofcode/wiki/faqs/automation).

## Gamificação

| | |
|---|---|
| ⭐ XP | 100 por estrela · +50 se acertar de primeira · +25 se resolver nas primeiras 24h |
| 🎖️ Níveis | de *Elfo Estagiário* a *Braço Direito do Papai Noel* |
| 🔥 Sequência | dias completos seguidos |
| 🏆 Conquistas | Coruja, Turbo (< 10 ms), Cabeça-Dura, Árvore Acesa… |

## O que vai e o que não vai para o Git

O AoC pede que **inputs e textos dos puzzles não sejam redistribuídos**, por isso `input.txt`,
`puzzle.md` e `example*.txt` ficam no `.gitignore`. O `.env` também, porque o cookie dá acesso à
conta. O progresso local (`.aoc/`) fica só na máquina. Vai para o Git: as soluções, o CLI e os configs.

## Testes do CLI

```
.venv/bin/pip install pytest
PYTHONPATH=cli .venv/bin/python -m pytest cli/tests
```
