import { readFileSync } from 'node:fs';

const { threshold } = JSON.parse(
  readFileSync(new URL('../source/rank.json', import.meta.url)),
);

export default {
  devIndicators: false,
  output: 'export',
  trailingSlash: true,
  env: { NEXT_PUBLIC_SLOP_CUTOFF: String(threshold) },
};
