# 商城目录查询

从 catalog.mjs 导入具名函数 queryCatalog(products, options = {})，同步返回 { items, total, hasMore }。输入是有效数据，不需要校验。不能修改输入数组、商品或查询选项。

每件商品有唯一字符串 id、字符串 category、非负整数 stock 和以分计的非负整数 price。price 也可能为 null，表示待询价。items 返回原商品对象，保留所有扩展字段。

所有选项可省略，各项筛选须同时满足。

- categories 是分类字符串数组，精确匹配其中任一项。空数组或省略时不限。
- inStockOnly 为 true 时只显示 stock 大于零的商品。
- minPrice、maxPrice 是整数分，含端点。只要设置任一边界就排除待询价商品。下限超过上限时无匹配。
- sort 可选 default（默认，按原始顺序）、priceAsc 或 priceDesc。两种价格排序均将待询价放在最后，相同价格（包括待询价）保留原始顺序。
- page 和 pageSize 均为正整数，默认分别为 1 和 20。对全部匹配商品按指定顺序取第 page 页，每页最多 pageSize 件。total 为全部匹配数，hasMore 表示本页后是否还有商品。页码越界时 items 为空，保留 total，hasMore 为 false。
