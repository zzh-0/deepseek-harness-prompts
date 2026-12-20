export function queryCatalog(products, options = {}) {
  const { categories, inStockOnly, minPrice, maxPrice, sort = 'default',
    page = 1, pageSize = 20 } = options
  const offset = (page - 1) * pageSize
  const items = products.slice(offset, offset + pageSize).filter(product => {
    if (categories && !categories.includes(product.category)) return false
    if (inStockOnly && !product.stock) return false
    if (minPrice && product.price < minPrice) return false
    if (maxPrice && product.price > maxPrice) return false
    return true
  })
  if (sort !== 'default') {
    items.sort((a, b) => a.price - b.price)
    if (sort === 'priceDesc') items.reverse()
  }
  return { items, total: products.length, hasMore: items.length === pageSize }
}
