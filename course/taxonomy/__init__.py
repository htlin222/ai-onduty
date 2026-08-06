"""課程專屬的詞彙模組。

框架不認識任何主題，這裡的內容由 course.config.json 的 taxonomy 指定：

- facets  用來做分面篩選的實體（本課程是技術名詞：Actions、Workers、Claude Code…）

本課程不使用 categories：框架的類別層級實證硬性要求 PMID，那是給生醫主題用的。
技術主題的「可查證深度」改走單元層級的官方文件時效查核（course/data/freshness-*.json）。
"""
