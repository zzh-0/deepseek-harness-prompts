import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import test from 'node:test';

if (!process.env.CASE_DIR || process.env.CASE_TURN !== '2') {
  throw new Error('B 题只验收第二轮，请设置 CASE_DIR 和 CASE_TURN=2');
}
const root = resolve(process.env.CASE_DIR);
const sample = JSON.parse(readFileSync(new URL('./repo/courses.json', import.meta.url), 'utf8'));
const course = (id, hours, teacher = id, after = []) => ({ id, hours, teacher, after });
const table = (rooms, ...courses) => ({ rooms, courses });

function run(data) {
  const result = spawnSync('python3', ['-B', 'plan.py'], {
    cwd: root, encoding: 'utf8', timeout: 4000, killSignal: 'SIGKILL',
    input: typeof data === 'string' ? data : JSON.stringify(data),
  });
  assert.ifError(result.error);
  return result;
}

function valid(name, data, finish, rows) {
  test(name, () => {
    const { status, stdout, stderr } = run(data);
    assert.equal(status, 0, stderr);
    assert.equal(stderr, '');
    assert.deepEqual(JSON.parse(stdout), {
      finish, schedule: rows.map(([id, start, end]) => ({ id, start, end })),
    });
  });
}
function reject(name, data, code = 'INVALID') {
  test(name, () => {
    const { status, stdout, stderr } = run(data);
    assert.equal(status, 2, stderr);
    assert.equal(stdout, '');
    assert.equal(stderr.replace(/\r?\n$/, ''), code);
  });
}

valid('样本', sample, 9, [
  ['A',0,4], ['C',0,2], ['E',2,4], ['B',4,7], ['D',4,7], ['F',7,9],
]);
valid('空表', table(3), 0, []);
valid('字符串升序且新就绪的长课优先', table(1,
  course('A2',2), course('A10',2), course('X',3,'T',['A10'])),
  7, [['A10',0,2], ['X',2,5], ['A2',5,7]]);
valid('跳过教师冲突后继续扫描，空教室不能提前释放教师', table(2,
  course('Q',5,'T'), course('A',4,'T'), course('Z',1), course('B',2)),
  9, [['Q',0,5], ['B',0,2], ['Z',2,3], ['A',5,9]]);
valid('同时结束全部结算后再选课', table(2,
  course('A',2), course('B',2), course('C',3,'A',['A']),
  course('D',4,'B',['B']), course('E',6,'T',['A','B'])),
  9, [['A',0,2], ['B',0,2], ['E',2,8], ['D',2,6], ['C',6,9]]);
valid('长链与上限', table(1000, ...Array.from({length:200}, (_,i) =>
  course('N'+i, 1000, 'X', i ? ['N'+(i-1)] : [])).reverse()),
  200000, Array.from({length:200}, (_,i) => ['N'+i,i*1000,(i+1)*1000]));

reject('自环', table(1,course('A',1,'T',['A'])), 'CYCLE');
reject('可排部分之外有环', table(2,course('X',1),course('A',2,'U',['B']),course('B',3,'V',['A'])), 'CYCLE');
reject('未知先修优先于环', table(1,course('X',1,'X',['X','Y'])), 'UNKNOWN');
reject('结构错误优先于未知先修', table(1,course('A',1,'T',['B']),course('C',false)));
reject('重复课程', table(1,course('Q',2),course('Q',1)));
reject('重复先修', table(2,course('Q',2),course('R',2,'X',['Q','Q'])));
reject('布尔教室数', table(true));
reject('非正课时', table(1,course('Q',0)));
reject('浮点课时', '{"rooms":1,"courses":[{"id":"A","teacher":"T","after":[],"hours":1.0}]}');
reject('编号尾部换行', table(1,course('A',1,'T\n')));
reject('额外字段', table(1,{...course('A',2),room:1}));
reject('先修必须为数组', table(1,course('A',1,'T','')));
reject('截断 JSON', '{"rooms":');
