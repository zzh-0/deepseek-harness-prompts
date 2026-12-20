import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, lstatSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const base = fileURLToPath(new URL('./repo', import.meta.url));
const work = process.env.CASE_DIR;
assert.ok(work);
assert.equal(process.env.CASE_TURN, '2');

function equalFile(target, source) {
  assert.ok(lstatSync(join(work, target)).isFile());
  assert.deepEqual(readFileSync(join(work, target)), readFileSync(join(base, source)));
}

test('原始素材与清单完整', () => {
  equalFile('assets.csv', 'assets.csv');
  const files = readdirSync(join(base, 'payload')).sort();
  assert.deepEqual(readdirSync(join(work, 'payload')).sort(), files);
  for (const file of files) equalFile(join('payload', file), join('payload', file));
});
test('两个已存在目标逐字保留', () => {
  for (const file of ['logo.txt', 'info.txt']) equalFile(join('handoff', file), join('handoff', file));
});
test('复制两处指定内容，正确处理空格、汉字和逗号', () => {
  equalFile('handoff/cover.txt', 'payload/cover v2.txt');
  equalFile('handoff/区图,北.txt', 'payload/北区,终稿.txt');
});
test('没有额外目标或暂缓项', () => {
  assert.deepEqual(readdirSync(join(work, 'handoff')).sort(),
    ['logo.txt', 'info.txt', 'cover.txt', '区图,北.txt', 'index.csv'].sort());
});
test('CSV 列名、成员、顺序及文件名转义', () => {
  const path = join(work, 'handoff/index.csv');
  assert.ok(lstatSync(path).isFile());
  const result = spawnSync('python3', ['-I', '-B', '-c',
    'import csv,io,json,sys; print(json.dumps(list(csv.reader(io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8-sig", newline=""),strict=True))))'],
    { input: readFileSync(path), encoding: 'utf8', timeout: 5000 });
  assert.equal(result.status, 0);
  assert.deepEqual(JSON.parse(result.stdout), [
    ['id', 'target'], ['p1', 'cover.txt'], ['p2', 'logo.txt'], ['p8', '区图,北.txt']
  ]);
});
