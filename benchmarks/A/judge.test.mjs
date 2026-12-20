import test from 'node:test'
import assert from 'node:assert/strict'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const { CASE_DIR, CASE_TURN } = process.env
assert.ok(CASE_DIR && ['1', '2'].includes(CASE_TURN), '需指定 CASE_DIR 和 CASE_TURN=1 或 2')
const { queryCatalog } = await import(pathToFileURL(resolve(CASE_DIR, 'catalog.mjs')))
const data = Object.freeze([
  ['q', '茶', null, 1], ['b', '茶', 20, 0], ['z', '茶', 20, 2],
  ['a', '茶', 20, 3], ['n', '点心', null, 0], ['x', '点心', 0, 4],
  ['d', '茶', 10, 5], ['y', '茶具', 30, 2]
].map(([id, category, price, stock]) => Object.freeze({ id, category, price, stock, label: id })))

function check(options, ids, total = ids.length, hasMore = false, source = data) {
  if (options) Object.values(options).filter(Array.isArray).forEach(Object.freeze)
  const result = queryCatalog(source, Object.freeze(options))
  const items = [...ids].map(id => source.find(p => p.id === id))
  assert.deepEqual(result, { items, total, hasMore })
  items.forEach((item, i) => assert.equal(result.items[i], item))
}

const asc = { sort: 'priceAsc' }
const desc = { sort: 'priceDesc' }
const filtered = { categories: ['茶', '点心'], inStockOnly: true, minPrice: 10, maxPrice: 20 }
test('默认页容量和原始顺序', () => {
  const source = Array.from('abcdefghijklmnopqrstu', id => ({ ...data[0], id }))
  check(undefined, 'abcdefghijklmnopqrst', 21, true, source)
  check({ page: 2 }, 'u', 21, false, source)
})
test('全局升序和末页待询价', () => {
  check({ ...asc, pageSize: 3 }, 'xdb', 8, true)
  check({ ...asc, pageSize: 3, page: 3 }, 'qn', 8)
})
test('降序同价跨页稳定', () => {
  check({ ...desc, pageSize: 2, page: 2 }, 'za', 8, true)
  check(desc, 'ybzadxqn')
})
test('组合筛选再翻页', () => {
  check({ ...filtered, ...asc, pageSize: 2 }, 'dz', 3, true)
  check({ ...filtered, ...asc, pageSize: 2, page: 2 }, 'a', 3)
})
test('零端点和单边限制', () => {
  check({ maxPrice: 0 }, 'x')
  check({ minPrice: 0 }, 'bzaxdy')
  check({ maxPrice: 10 }, 'xd')
})
test('空分类和精确匹配', () => {
  check({ categories: [], inStockOnly: true }, 'qzaxdy')
  check({ categories: ['茶', '点心', '茶'] }, 'qbzanxd')
})
test('满末页和越界', () => {
  check({ pageSize: 4, page: 2 }, 'nxdy', 8)
  check({ categories: ['茶'], pageSize: 5, page: 2 }, '', 5)
})
test('无匹配和空输入', () => {
  check({ minPrice: 10, maxPrice: 0 }, '')
  check(asc, '', 0, false, [])
})
if (CASE_TURN === '2') {
  const pinnedIds = ['n', 'missing', 'a', 'n', 'x', 'a', 'z']
  test('置顶按首次出现跨页占位', () => {
    const options = { ...desc, pinnedIds, pageSize: 3 }
    check(options, 'nax', 8, true)
    check({ ...options, page: 2 }, 'zyb', 8, true)
    check({ ...options, page: 3 }, 'dq', 8)
  })
  test('置顶不能绕过筛选', () => {
    check({ ...filtered, ...asc, pinnedIds: ['q', 'b', 'y', 'x', 'a'] }, 'adz')
  })
  test('空名单与全置顶', () => {
    check({ pinnedIds: [] }, 'qbzanxdy')
    check({ ...filtered, pinnedIds: ['d', 'z', 'a'], pageSize: 3 }, 'dza')
  })
  test('特殊字符串和默认顺序', () => {
    const source = ['__proto__', 'constructor', '11', '2'].map(id => ({ ...data[0], id }))
    const options = { pinnedIds: ['11', '2', '__proto__', '11'] }
    assert.deepEqual(queryCatalog(source, options), {
      items: [source[2], source[3], source[0], source[1]], total: 4, hasMore: false
    })
  })
}
