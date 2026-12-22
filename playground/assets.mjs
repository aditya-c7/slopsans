import { copyFile, mkdir } from 'node:fs/promises';

await mkdir('public', { recursive: true });
for (const file of [
  'SlopSans.woff2',
  'SlopSans.ttf',
  'OFL.txt',
  'EcoGPT-LICENSE.txt',
  'Spare-Key.mp4',
  'Spare-Key.vtt',
  'poster.jpg',
]) {
  await copyFile('../dist/' + file, 'public/' + file);
}
