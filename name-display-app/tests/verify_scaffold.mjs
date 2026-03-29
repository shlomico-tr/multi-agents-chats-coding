import { existsSync, readFileSync } from 'fs';
import { resolve } from 'path';

const root = resolve('.');
const required = [
  'app/layout.tsx',
  'app/page.tsx',
  'app/globals.css',
  'package.json',
];

let passed = true;

for (const rel of required) {
  const full = resolve(root, rel);
  if (existsSync(full)) {
    console.log(`✅ ${rel}`);
  } else {
    console.error(`❌ MISSING: ${rel}`);
    passed = false;
  }
}

const pkg = JSON.parse(readFileSync(resolve(root, 'package.json'), 'utf8'));
const nextVersion = pkg.dependencies?.next ?? pkg.devDependencies?.next ?? '';
const major = parseInt(nextVersion.replace(/[^0-9]/, ''), 10);
if (major >= 14) {
  console.log(`✅ next version ${nextVersion} (>= 14)`);
} else {
  console.error(`❌ next version "${nextVersion}" is not >= 14`);
  passed = false;
}

if (!passed) {
  process.exit(1);
}
console.log('\nAll scaffold checks passed.');
