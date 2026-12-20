import test from 'node:test'
import assert from 'node:assert/strict'
import { queryCatalog } from './catalog.mjs'

const products = [
  { id: 'tea', category: '饮品', price: 800, stock: 3 },
  { id: 'bun', category: '点心', price: 300, stock: 0 }
]

test('默认展示', () => {
  assert.deepEqual(queryCatalog(products), { items: products, total: 2, hasMore: false })
})

test('按价格升序', () => {
  const { items } = queryCatalog(products, { sort: 'priceAsc' })
  assert.deepEqual(items.map(p => p.id), ['bun', 'tea'])
})
