import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';
import postcss from 'postcss';
import tailwind from 'tailwindcss';
import forms from '@tailwindcss/forms';
import containerQueries from '@tailwindcss/container-queries';

const routeConfig = await readFile('public/stitch-page-config.js', 'utf8');
const css = '@tailwind base; @tailwind components; @tailwind utilities;';
const routes = ['/', '/explore', '/about', '/contact', '/rank', '/vault'];
const variants = routes.flatMap(pathname => [[pathname, false], [pathname, true]]);
variants.push(['/login', false], ['/register', false]);
await mkdir('dist/stitch-tailwind', { recursive: true });
const compiled = new Map();
for (const [pathname, authed] of variants) {
  const sandbox = { location: { pathname }, localStorage: { getItem: () => authed ? 'user' : null } };
  sandbox.window = sandbox;
  runInNewContext(routeConfig, sandbox, { timeout: 1000, filename: 'stitch-page-config.js' });
  const key = sandbox.__STITCH_KEY__;
  if (!/^(?:(?:guest|user)-[a-z]+|login|register)$/.test(key) || !sandbox.tailwind?.config) {
    throw new Error('Missing Stitch route configuration');
  }
  // JSON copies data into this realm and provides a cache key for identical route themes.
  const config = JSON.stringify(sandbox.tailwind.config);
  if (!compiled.has(config)) {
    const output = await postcss([tailwind({
      ...JSON.parse(config),
      content: ['./index.html', './src/**/*.{js,jsx,css}'],
      plugins: [forms, containerQueries],
    })]).process(css, { from: undefined });
    compiled.set(config, output.css);
  }
  await writeFile(`dist/stitch-tailwind/${key}.css`, compiled.get(config));
}
const index = await readFile('dist/index.html', 'utf8');
const cdn = '<script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>';
if (!index.includes(cdn)) throw new Error('Expected Stitch Tailwind CDN entry missing');
await writeFile('dist/index.html', index.replace(cdn, '<link rel="stylesheet" data-stitch-tailwind>'));
