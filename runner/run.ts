/**
 * Executa uma parte de uma solução e imprime o resultado para o CLI.
 * Uso: bun runner/run.ts <ano> <dia> <parte> <arquivo-de-input>
 *
 * Qualquer console.log da sua solução passa direto para o terminal;
 * a última linha marcada com __AOC_RESULT__ é lida pelo CLI em Python.
 */
const [year, day, part, inputPath] = Bun.argv.slice(2);

if (!inputPath) {
  console.error("uso: bun runner/run.ts <ano> <dia> <parte> <arquivo>");
  process.exit(2);
}

const dayDir = `${import.meta.dir}/../${year}/day${day.padStart(2, "0")}`;
const solution = await import(`${dayDir}/solution.ts`);
const fn = solution[`part${part}`];

if (typeof fn !== "function") {
  console.error(`solution.ts não exporta part${part}()`);
  process.exit(1);
}

const raw = await Bun.file(inputPath).text();
const input = raw.replace(/\r?\n$/, ""); // remove só a quebra de linha final

const start = performance.now();
const answer = await fn(input);
const ms = performance.now() - start;

const asText = (value: unknown) => (value === undefined || value === null ? null : String(value));

console.log(
  "__AOC_RESULT__" +
    JSON.stringify({ answer: asText(answer), ms, expected: asText(solution.expected?.[`part${part}`]) }),
);
