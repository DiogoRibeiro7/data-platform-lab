/**
 * Transitional adapter to the reviewed dashboard's existing provider contracts.
 * Execute only against an independently pinned checkout. Baseline mode is offline;
 * explicit refresh mode invokes the reviewed release-aware provider acquisition.
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';

const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const [checkout, expectedCommit, output, mode = 'baseline'] = process.argv.slice(2);
if (!['baseline', 'refresh'].includes(mode)) throw new Error('Invalid bundle mode');
if (!checkout || !output || !/^[a-f0-9]{40}$/.test(expectedCommit || '')) throw new Error('Expected checkout, commit, output');
const root = path.resolve(checkout);
const commit = execFileSync('git', ['-C', root, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
if (commit !== expectedCommit) throw new Error('Unexpected dashboard checkout');
if (execFileSync('git', ['-C', root, 'status', '--porcelain', '--untracked-files=no'], { encoding: 'utf8' }).trim()) {
  throw new Error('Dashboard checkout must contain only reviewed tracked bytes');
}
const { fullTargets, targetKey } = await import(pathToFileURL(path.join(root, 'scripts/snapshot-targets.js')));
const { readVerifiedVintage } = await import(pathToFileURL(path.join(root, 'scripts/download-data.js')));
if (mode === 'refresh') {
  // Reuse the pinned release policy and parsers, never unreviewed branch code.
  // Refresh only the disposable checkout; platform publication follows verification.
  execFileSync(process.execPath, [path.join(root, 'scripts/download-data.js'), '--require-complete'], {
    cwd: root, stdio: ['ignore', process.stderr, process.stderr]
  });
}
const inventory = [];
const destination = path.resolve(output);
await fs.mkdir(destination, { recursive: false });
for (const target of fullTargets()) {
  const vintage = await readVerifiedVintage(path.join(root, 'data/csv'), target);
  const key = targetKey(target);
  const csv = Buffer.from(vintage.csv), sidecar = Buffer.from(vintage.metadataText);
  for (const [suffix, bytes] of [['.csv', csv], ['.csv.meta.json', sidecar]]) {
    const name = key + suffix;
    const filename = path.join(destination, name);
    await fs.mkdir(path.dirname(filename), { recursive: true });
    await fs.writeFile(filename, bytes, { flag: 'wx' });
    inventory.push({ path: name, sha256: sha(bytes), size: bytes.length });
  }
}
const manifest = { schemaVersion: 1, sourceRepository: 'DiogoRibeiro7/portugal-econ-dashboard',
  sourceCommit: commit, seriesCount: inventory.length / 2, files: inventory };
const bytes = Buffer.from(JSON.stringify(manifest, null, 2) + '\n');
await fs.writeFile(path.join(destination, 'manifest.json'), bytes, { flag: 'wx' });
console.log(JSON.stringify({ seriesCount: manifest.seriesCount, manifestSha256: sha(bytes) }));
