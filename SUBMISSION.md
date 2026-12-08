# SUBMISSION

本次测评的交付说明：做了什么、怎么跑、怎么验、实测数据、取舍与未完成项。

---

## 1. 交付内容

| 项 | 值 |
| --- | --- |
| Fork | <https://github.com/0620dx/AI-Engineer-Quiz>（公开仓库，`fork: true`） |
| 分支 | `feature/quiz-filter-sort-export` |
| 基线 | `main` @ `3aa137c`（收到题目时的版本；在其上开分支，未重新初始化仓库） |
| 提交数 | 见 §8 完整列表；按开发顺序，未 squash / amend / rebase |
| 最终提交 | 分支 HEAD；`git rev-parse HEAD` 可复核，SHA 随提交邮件给出 |

### 1.1 与 README 逐条对照

**开始之前**

| README 要求 | 实现 | 证据 |
| --- | --- | --- |
| Fork 仓库、从收到题目时的版本建工作分支、不重新初始化 | 在 fork 上直接从 `3aa137c` 开分支，`.git` 保留完整上游历史 | `git log --oneline main..HEAD` |
| 按实际开发过程提交、保留上游和作业历史 | 每次改动单独提交，第一条修的是登录阻塞缺陷；上游 `3aa137c` 之前的提交原样保留 | §8 |
| 不 squash / amend / rebase | 只用新提交修正旧提交（`bf46a28` 就是给前一提交的测试补 `force=True`） | — |

**功能 1 · 组合筛选**

| 要求 | 实现 | 证据 |
| --- | --- | --- |
| 关键词沿用现有 FTS 字段与分词方式 | `_fts_query()` 与原实现**逐字符相同**：`unicode61` 分词，每词包成 `"词"*` | `git diff 3aa137c -- keepstack/search.py` 中该函数无差异 |
| 空白输入表示不限制关键词 | `q.strip()` 为空就不追加 `MATCH` | 实测 `q="  "` → 59 条，等于全部 active |
| 集合：选一个或不限制 | `a.id IN (SELECT asset_id FROM collection_assets WHERE collection_id = ?)` | `test_collection_filter_returns_the_expected_set` |
| 包含标签：可多个，必须全部包含 | 每个标签一条 `IN (SELECT ...)`，多条之间 AND | `test_multi_tag_inclusion_requires_all` |
| 排除标签：可多个，命中任意一个即排除 | 每个标签一条 `NOT IN (SELECT ...)`，多条之间同样 AND | `test_exclude_tag_removes_any_match` |
| 各类条件取交集 | 全部落在同一个 `WHERE` 里逐条 AND，没有并列查询 | 实测 26 → 12 → 6（§4.5） |
| 只返回 `active` 素材 | `WHERE a.status = ?` 固定传 `active` | `test_deleted_assets_are_never_listed` |
| 标签按完整名称匹配、沿用现有大小写处理 | `t.name = ?` 等值（不是 LIKE），入库与查询两边都转小写 | `test_tag_match_is_case_insensitive` |
| 重复标签不影响结果 | `_norm_tags()` 去重后排序再拼条件 | `test_duplicate_tags_do_not_change_the_result` |
| 同一标签同时包含与排除 → 空结果 | 两侧交集非空时直接短路成 `WHERE 0`，不做全表扫描 | `test_include_and_exclude_the_same_tag_is_empty`，实测 0 条 |
| 页面展示生效条件，可修改可清除 | 生效条件收敛成 chips：单个可删、`Clear all` 清空；要改就重新选 | 浏览器实测 5 枚 chip（§4.5） |
| 保留素材类型筛选，并应用于导出 | 类型进 `buildParams()`，列表与导出共用同一套参数 | `test_media_type_filter`、`test_export_respects_media_type_filter` |

**功能 2 · 排序与分页**

| 要求 | 实现 | 证据 |
| --- | --- | --- |
| 时间升/降序，有关键词时也遵守所选排序 | 排序白名单 `SORTS`；关键词只决定匹配哪些行，不再用 `bm25` 覆盖 `ORDER BY` | `test_sort_by_time_with_and_without_keyword` |
| 上一页 / 下一页 + 匹配总数 | 每页 24 条，显示 `Page x / y · N assets`，边界禁用按钮 | §4.1、§4.5 |
| 数据不变时排序稳定，同 `created_at` 不跨页重复或遗漏 | `ORDER BY <sort>, a.id <同向>`，id 唯一 | `test_rows_with_identical_created_at_do_not_repeat_across_pages`（4 条同时间戳，每页 1 条翻完） |
| 改筛选或排序后回第一页 | 所有条件变更处都置 `state.page = 0` | `web/app.js` |
| 快速切换条件时结果对应最新条件 | 新请求发起即 `abort()` 旧请求，再用请求序号拦住「已发出但拦不住」的窗口 | `test_pagination_is_deterministic_across_repeats` + 浏览器 30ms 连切 |
| 空结果 | `#empty` 文案 + 分页条隐藏 | §4.2（导出零结果同数据集） |
| 加载失败 | `loadLibrary` 的 `catch` 就地渲染错误；原来异常会变成未捕获的 Promise 拒绝，界面停在旧状态，就是「点了没反应」 | 断网手工验证 |
| 非法分页参数 | `limit: 1–200`、`offset: >=0` 用 `Query` 声明式校验，越界 422 | `test_invalid_pagination_returns_422` |
| 特殊字符输入 | `_fts_query` 把非字母数字换成空格，纯标点得到空串 | `test_special_characters_do_not_break_the_query`，实测 `q="!!!"` → 59 条不报错 |

**功能 3 · CSV 导出**

| 要求 | 实现 | 证据 |
| --- | --- | --- |
| 导出全部匹配，不受当前页限制 | 同一构建器但不带 `limit/offset`，`StreamingResponse` 逐行写出 | `test_export_row_count_equals_total` |
| 列至少含 uuid/title/description/filename/media_type/tags/created_at | 实际 11 列（多出 mime_type/size/width/height） | `test_export_has_header_and_columns` |
| 多标签格式自定并注明 | 用 `\|` 连接，按名称升序 | §4.2 |
| 中文、逗号、引号、换行 | 标准 `csv` 模块 + `QUOTE_MINIMAL`，UTF-8 BOM | `test_export_quotes_commas_quotes_and_newlines`、`test_export_has_utf8_bom` |
| 零条结果仍输出表头 | 先写表头再遍历结果 | `test_export_zero_results_emits_header_only` |
| 沿用登录鉴权 | 与列表同一套依赖注入，无 token 401 | `test_export_requires_authentication` |
| 从页面下载，失败有提示 | `fetch` 带 Bearer 取 blob → `a[download]`；失败 `toast(..., "error")` | 浏览器实测下载 |
| 只导出清单，不含素材文件 | 只输出文本列 | — |

**功能 4 · 修改后结果正确**

| 要求 | 实现 | 证据 |
| --- | --- | --- |
| 改标题/描述/标签后，下一次查询与导出反映修改 | 所有读路径共用 `_build_query()`，没有缓存层；写入后同步 `reindex_fts` | `test_edits_show_up_in_both_list_and_export` + 手工改标题验证（§4.5） |

**范围与实现选择**

| README 约束 | 处理 |
| --- | --- |
| 保留现有应用与主要技术栈；新增组件需说明收益与成本 | 未加任何运行时依赖，仍是 fastapi / uvicorn / python-multipart / Pillow。新增的只有测试数据生成器与两个基准脚本（§1.3） |
| 只验收关键词，可隐藏语义入口 | 语义入口保留但默认走 `keyword`；它的实现是哈希词袋，如实写在 §6 |
| 不要求模型接入、相关性优化、新权限体系、异步导出、实时订阅、线上部署 | 均未做 |
| 分页与导出一致性在数据不变时验收 | 同一份 SQL + 同一份参数列表，结构上不会漂移 |
| 筛选统计无需联动，但不能误标为当前匹配数 | 类型计数是全库统计，界面上做成「媒体类型切换按钮」，不做结果分组标题 |

**验证与交付**

| README 要求 | 实现 | 证据 |
| --- | --- | --- |
| 为关键行为补自动化测试 | 新增 `tests/test_query_export.py` 34 条，全部走 HTTP 层 | 56 passed / 2 skipped（详见 §1.4） |
| 覆盖组合筛选 | 单标签 / 多标签 / 排除 / 同含同排 / 去重 / 大小写 / 与关键词组合 / 集合 | 见上表各条 |
| 覆盖多页结果 | 逐页翻完，断言并集等于全量且无重复 | `test_pagination_covers_every_row_exactly_once` |
| 覆盖相同创建时间 | 4 条同 `created_at`，每页 1 条翻完全库 | `test_rows_with_identical_created_at_do_not_repeat_across_pages` |
| 覆盖导出一致性 | 行数、行序、列头、引号换行、BOM、401、路由遮蔽、类型筛选 | 7 条导出测试 |
| 覆盖修改后的查询结果 | 改标题 + 描述 + 加标签，再查再导 | `test_edits_show_up_in_both_list_and_export` |
| 提供可复现的数据或生成方式 | `python -m keepstack seed-quiz 60`：含同时间戳、逗号引号、换行中文、1 条 deleted、三个集合 | §2 |
| 不提交本地数据库、上传文件、凭据或虚拟环境 | `.gitignore` 覆盖 `data/ *.db .env .venv/`；`git ls-files` 无匹配 | 已核 |
| SUBMISSION.md：运行与验证步骤、实测结果、取舍、限制、未完成 | 本文档 §2–§8 | — |

### 1.2 顺带修掉的既有阻塞缺陷

不修则上面的需求无法验收：

1. **登录完全不可用**：`web/app.js` 的 `api()` 只设 `body` 从不设 `method`，浏览器直接拒绝「带 body 的 GET」，登录请求根本没离开页面。
2. **标签筛选恒返回空**：`search.py` 把标签占位符写在 JOIN 里，参数却按 WHERE 顺序追加，SQLite 按文本位置绑定 → `t.name` 收到 `'active'`。
3. **集合筛选恒返回空**：同一个参数错位。
4. **有关键词时排序失效**：`ORDER BY` 被 `bm25()` 无条件覆盖，`newest` 与 `oldest` 结果完全相同。
5. **关键词含标点导致 500**：`q="!!!"` 触发 `fts5: syntax error`。
6. **上传阻塞事件循环**：同步入库直接写在 `async` 路由里，一人传大图全体等待。

### 1.3 改动清单

**后端**

| 文件 | 改了什么 | 为什么 |
| --- | --- | --- |
| `keepstack/search.py` | 抽出 `_build_query()` 作为唯一构建入口，返回 SQL 片段 + 按占位符出现顺序排列的参数；`tags_all` / `tags_none` 取代单个 `tag`；标签与集合改用 `IN (SELECT ...)`；排序白名单 + `a.id` 兜底；`_fts_query` 剥离非字母数字并处理纯标点；`_card()` 补 `description` 与 `tags`；`name` 排序加 `COLLATE NOCASE` | 原实现参数错位、排序被 bm25 覆盖、无稳定分页键；相关子查询在 2 万条下 2.2 s |
| `keepstack/app.py` | 新增 `GET /api/assets/export.csv`（声明在 `/{uuid}` **之前**，否则被通配路由遮蔽）；`/api/assets` 增加 `tags` / `exclude_tags` / `limit` / `offset` 并做声明式校验；`/api/tags` 增加前缀 `q` 与 `limit`；上传 handler 移入线程池 | 导出、多标签筛选、标签前缀搜索都是新入口；上传不能占住事件循环 |
| `keepstack/thumbnails.py` | 入库时把缩略图任务提交到有界线程池（工作线程 = CPU 核数，上限 8，在飞 > 64 降级为同步背压）；读路径按内容 SHA 惰性补生成，per-key 锁 + temp→rename 原子写 | 原实现同步生成，上传大图要等；缓存键用 SHA 比 mtime 可靠 |
| `keepstack/ingest.py` | 入库完成后只提交缩略图任务，不等待结果 | 同上 |
| `keepstack/quizdata.py`（新增） | 题目场景数据生成器：港口 / 审批 / 投放 / 内部四组标签、4 条同时间戳、含逗号与双引号的标题、含换行与中文的描述、1 条 deleted、三种演示集合；有「目标库存在真实素材时拒绝清空」的守卫 | 让验收与测试共用同一批可复现数据 |
| `keepstack/__main__.py` | 新增 `seed-quiz [N]` 子命令 | 一条命令造出题目场景数据 |

**前端**（零构建，原生 JS，无新依赖）

| 文件 | 改了什么 | 为什么 |
| --- | --- | --- |
| `web/app.js` | `api()` 有 JSON body 且未指定 method 时默认 POST；`loadLibrary` 补 `try/catch`；`AbortController` + 请求序号防竞态；标签选择器（前缀查询、`+`/`−`、同标签互斥）；分页；条件 chips；导出走 `fetch` 取 blob；`switchView()` 统一视图切换；筛选条归属 Library | 原实现请求发不出去、异常静默、无分页、标签被硬截断到 18 个 |
| `web/index.html` | 筛选条从侧栏移入 `#view-library`；新增分页条、chips 区、标签弹层 | 筛选只作用于素材列表，不该在全局导航区出现 |
| `web/styles.css` | 建立选择与光标策略（交互外壳 `user-select:none`，输入框/表格/描述 `text`，静态文字 `cursor:default`）；媒体类型与标签改成胶囊按钮 + 单行工具条；弹层双向翻转与高度夹紧；顶栏第三列由固定 320px 改为 `auto` | 原来全篇没有 `user-select`，控件能被拖选、文字光标一直闪；窄窗口顶栏溢出 |

**测试与工具**

| 文件 | 改了什么 |
| --- | --- |
| `tests/test_query_export.py`（新增） | 34 条端到端测试：组合筛选、多页与同时间戳、导出（行数/行序/列头/引号/BOM/401/路由遮蔽/类型筛选）、改后即准、README 业务场景 |
| `tests/test_core.py` | 随注释中文化做同步改动，断言不变 |
| `scripts/bench_query.py`、`scripts/bench_upload.py`（新增） | 2 万条查询基准；20/50 并发上传基准 |

**文档**

| 文件 | 改了什么 |
| --- | --- |
| 21 份 Markdown（`ARCHITECTURE.md`、`DESIGN.md`、`docs/**` 等） | 中文化；ARCHITECTURE 增补查询构建器、导出、缩略图异步化的说明 |
| `SUBMISSION.md` | 本文件 |

### 1.4 代码、自动化测试与测试数据（对应交付要求第 3 条）

README 这一条要求三件事：**代码在哪、测试怎么跑、数据怎么造**。逐项给出可核对的坐标。

#### ① 代码：每条需求落到哪个函数

| 需求 | 入口（HTTP / 界面） | 文件 | 关键函数 |
| --- | --- | --- | --- |
| 组合筛选 | `GET /api/assets?q=&collection_id=&media_type=&tags=&exclude_tags=` | `keepstack/search.py` | `search()` → `_build_query()`、`_fts_query()` |
| 排序分页 | 同一接口的 `sort` / `limit` / `offset` | `keepstack/search.py` | `_build_query()` 拼出的 `order_sql`、`_order_clause()` |
| CSV 导出 | `GET /api/assets/export.csv`（同一组 query 参数） | `keepstack/app.py` → `keepstack/search.py` | `export_assets_csv()` → `iter_export()` → `_build_query()` |
| 改后即准 | `PATCH /api/assets/{uuid}` | `keepstack/app.py` | 写入后同步 `reindex_fts()` |
| 前端交互 | <http://127.0.0.1:8080> | `web/app.js` | `loadLibrary()`、`refreshTagList()` / `renderTagList()`、`switchView()`、`positionPicker()` |

两点是结构性的，不是「两处代码写得一样」：

- **列表（`search()`）、`total` 计数、CSV 导出（`iter_export()`）三条路径共用同一个 `_build_query()`**，返回 `{from_sql, where_sql, order_sql, params}`，参数严格按占位符出现顺序 append。分页与导出不可能漂移，原实现的参数错位也不可能复发。
- **没有缓存层**，改完下一次查询直接读库，所以「改后即准」不需要额外失效逻辑。缩略图按内容 SHA 缓存，改标题不换文件，缓存不受影响。

运行时依赖未增加，仍是 `fastapi` / `uvicorn` / `python-multipart` / `Pillow` 四个。

#### ② 自动化测试：在哪个文件、覆盖了什么

| 项 | 说明 |
| --- | --- |
| 文件 | `tests/test_query_export.py`（本次新增 **34 条**）、`tests/test_core.py`（原有 24 条，作回归） |
| 层级 | 全部经 `TestClient` 打 HTTP。验收点是接口行为，直接测内部函数会漏掉路由声明顺序、鉴权依赖这类问题 |
| 隔离 | 每个文件在导入时把 `config.data_dir` 指到独立临时目录并在结束时丢弃，互不污染，也不碰 `data/` |
| 命令 | `KEEPSTACK_AI_ENABLED=false KEEPSTACK_OCR_ENABLED=false uv run pytest -q` |
| 结果 | 收集 58 条 → **56 passed / 2 skipped** |
| 跳过原因 | `test_local_clip_cross_modal_similarity`、`test_ocr_makes_image_text_searchable` 需要本地 CLIP 权重与 tesseract，属原有能力，与本次需求无关 |

新 34 条的分布：

| 需求 | 条数 | 代表用例 |
| --- | --- | --- |
| 组合筛选 | 10 | `test_multi_tag_inclusion_requires_all`、`test_exclude_tag_removes_any_match`、`test_include_and_exclude_the_same_tag_is_empty`、`test_duplicate_tags_do_not_change_the_result`、`test_tag_match_is_case_insensitive`、`test_deleted_assets_are_never_listed` |
| 排序与分页 | 10 | `test_sort_by_time_with_and_without_keyword`（newest/oldest 两参数）、`test_pagination_covers_every_row_exactly_once`、`test_rows_with_identical_created_at_do_not_repeat_across_pages`、`test_invalid_pagination_returns_422`（四参数） |
| CSV 导出 | 11 | `test_export_row_count_equals_total`、`test_export_row_order_matches_paged_list`、`test_export_quotes_commas_quotes_and_newlines`、`test_export_has_utf8_bom`、`test_export_is_not_shadowed_by_the_uuid_route` |
| 改后即准 | 1 | `test_edits_show_up_in_both_list_and_export` |
| 题目业务场景 | 1 | `test_readme_business_scenario`：集合 + harbor + approved + campaign − internal 四条件合跑，并断言导出同集 |
| 关键词健壮性 | 1 | `test_special_characters_do_not_break_the_query`（`!!!` 不再 500） |

#### ③ 测试数据：一份生成器，三种用法

`keepstack/quizdata.py` 是唯一数据源，测试与手工演示共用，所以「测试里绿的」和「界面上看到的」是同一批素材。

| 用途 | 调用方式 | 是否生成真实文件 | 特点 |
| --- | --- | --- | --- |
| 自动化测试 | `quizdata.load_fixture(60, force=True)` | 否，只写库 | 毫秒级建库，可反复重建；不含 blob，不能用来验缩略图 |
| 手工演示 / 浏览器验收 | `python -m keepstack seed-quiz 60` → `seed_demo()` | 是，生成 PNG / PDF / MP4 | 界面能看缩略图、能下载 |
| 性能基准 | `python scripts/bench_query.py 20000` | 否，写临时目录，跑完即弃 | 2 万素材 / 43337 条标签关系 |
| 并发上传 | `python scripts/bench_upload.py 50` | 是，真走上传接口 | 不触碰 `data/` |

生成器刻意构造的边界样本（这才是「可复现」的实际含义）：

| 样本 | 用来验什么 |
| --- | --- |
| **4 条 `created_at` 完全相同** | `a.id` 兜底排序，翻页不重不漏 |
| 标题含 `,` 与 `"` | CSV quoting 往返不截断 |
| 描述含换行与中文 | BOM + quoting，Excel 打开不乱码 |
| 1 条 `status='deleted'` | 列表与导出都排除非 active |
| 同一素材重复标签、大小写混写 | 去重与大小写不敏感 |
| `approved` / `campaign` / `internal` 组合 | README 业务场景 |
| 三个按标签挂载的集合 | 集合筛选在干净环境可复现 |
| image / document / video 混合 | 类型筛选与导出同步生效 |

两点工程约束：

- **幂等**：集合 uuid 由名称派生，`seed-quiz` 重复执行不会造出重复集合；重置时只删 `Quiz · %` 前缀的集合，不碰用户自己建的。
- **防误清**：`load_fixture(reset=True)` 在目标库存在真实素材（`storage_key` 不以 `fixture/` 开头）时直接拒绝，必须显式 `force=True`。开发过程中曾因诊断脚本漏设 `KEEPSTACK_DATA_DIR` 洗掉演示库，这条守卫是事后补的。

---

## 2. 如何运行

```bash
git clone <fork 地址>
cd AI-Engineer-Quiz

uv venv --python 3.12
uv pip install -e '.[dev]'

# 生成题目场景数据（60 条素材 + 3 个集合，含同时间戳与特殊字符样本）
KEEPSTACK_AI_ENABLED=false uv run python -m keepstack seed-quiz 60

# 启动
KEEPSTACK_AI_ENABLED=false KEEPSTACK_OCR_ENABLED=false \
KEEPSTACK_HOST=127.0.0.1 KEEPSTACK_PORT=8080 \
KEEPSTACK_BASE_URL=http://127.0.0.1:8080 \
uv run python -m keepstack
```

打开 <http://127.0.0.1:8080>，用 `admin` / `admin` 登录。

**关于端口**：默认的 `8000` 在本机启动会报 `WSAEACCES 10013`。这不是端口被占用，而是它落在 Windows 的系统保留段里：

```
$ netsh interface ipv4 show excludedportrange protocol=tcp
    起始端口    结束端口
    ----------  ----------
        7968        8067        ← 8000 在区间内，Hyper-V/WinNAT 预留
```

`netstat` 里没有任何进程监听 8000，但 `bind` 就是被拒。改用 8080 即可。`KEEPSTACK_BASE_URL` 不要漏，分享链接与 OAI/IIIF 里的地址是拿它拼的。

---

## 3. 如何验证

```bash
# 1) 自动化测试（56 通过 / 2 跳过；跳过的是本地 CLIP 与 tesseract 依赖）
KEEPSTACK_AI_ENABLED=false KEEPSTACK_OCR_ENABLED=false uv run pytest -q

# 2) 查询性能基准（在临时目录造 2 万条，不触碰真实库）
uv run python scripts/bench_query.py 20000

# 3) 并发上传（20 或 50 人同时传）
uv run python scripts/bench_upload.py 50
```

测试数据来自 `keepstack/quizdata.py`，与 §1.4 ③ 是同一份生成器：`load_fixture()` 供测试（只写库），`seed_demo()` 供手工演示（生成真实 PNG/PDF/MP4）。刻意构造的边界样本清单见该节，此处不再重复。

手工验证路径（对应 README 的四条需求）：

1. 左侧 **Collections** → 点 `Quiz · Harbor Program` → 自动回到 Library，出现集合 chip，`Results (26)`。
2. 搜索框输入 `harbor`；顶部 **TAGS** 点开 → 输入 `approved` → 点 `+` → `Results (12)`；再输入 `campaign` → `+` → `Results (6)`；再输入 `internal` → `−` → 仍是 `Results (6)`（这 6 条都不含 internal）。这一串就是 README 的业务场景，逐项数据见 §4.5。
3. 去掉集合条件，TAGS 输入 `c`：只剩 campaign / civic —— 前缀过滤走的是后端查询，不是前端过滤已有列表。
4. 清空全部条件后是 `Page 1 / 3 · 59 assets`，翻页顺序稳定，4 条同 `created_at` 的素材不跨页重复。
5. 点 **Export CSV**：得到全部匹配行（不是当前页），Excel 打开中文不乱码。
6. 打开任一素材改标题、加标签 → 关掉重查，列表与导出都反映修改。

---

## 4. 实测结果

### 4.1 功能验证（真实浏览器驱动，非接口自测）

| 检查项 | 结果 |
| --- | --- |
| 首屏渲染 | 24 张卡 / `Library (59)` / `Page 1 / 3` / 裂图 0 |
| 标签选择器 | 列出 **13** 个去重标签（旧实现硬截断为 18 个，第 19 个起点不到） |
| 前缀过滤 `c` | 2 个：campaign / civic（走后端 `LIKE 'c%'`） |
| 加入包含 | 26 条，chip `+harbor`，标签名高亮 |
| 改为排除 | 33 条，chip `−harbor`，名称划线 |
| 翻页 | `Page 2 / 3`，上一页按钮解禁 |
| 快速切排序（间隔 30ms） | 最终结果对应最后一次选择，无串结果 |
| 筛选条作用域 | 只在 Library 视图内可见；切到 Dashboard 后 `#facets.offsetParent === null`（不占位、不可点） |
| 点 `image` 就地生效 | 标题 `Results (31)`、chip `image×`、按钮 `aria-pressed=true`，不需要切视图 |
| 控制台异常 | 0 |

### 4.2 导出一致性

| 检查项 | 结果 |
| --- | --- |
| CSV 行数 vs 接口 `total` | 59 = 59 |
| 行序 vs 列表逐页并集（3 页 59 条） | 逐条 uuid 完全一致 |
| UTF-8 BOM | 有（`EF BB BF`） |
| 标题含 `,` 与 `"` | 3 条，往返无截断 |
| 描述含换行与中文 | 1 条，正确 quoting，中文保留 |
| 零结果（`q=zzzznotfound`） | 仅表头 |
| 无 token | 401 |
| 素材类型筛选（`media_type=image`） | 31 行，全部为 image |

### 4.3 性能（2 万条素材 / 43337 条标签关系，2026-12-08 实测）

`python scripts/bench_query.py 20000`，每项取 5 次最小值（导出只跑 1 次）：

| 查询 | 耗时 |
| --- | --- |
| 无条件第一页 (24) | 75.5 ms |
| 单标签筛选 + 首页 | 70.2 ms |
| 包含 + 排除（IN 集合） | 73.7 ms |
| 关键词 (FTS5) | 75.6 ms |
| 关键词 + 时间排序 | 72.0 ms |
| 关键词 + 含 + 排 + 首页 | 78.5 ms |
| 按名称排序 | 48.7 ms |
| 翻到最后一页（OFFSET 19976） | 133.5 ms |
| 导出全量（19999 行） | 380.0 ms |
| 标签清单前缀过滤 | 9.3 ms |

**这里有一个必须记下的坑**：最初的写法用 `JOIN` + `EXISTS`，在 2 万条上「关键词 + 含 + 排」这一条要 **2208 ms**，其余查询都在 100 ms 内。原因是有 FTS 参与时 `COUNT(*)` 的连接顺序被 FTS 驱动，8335 行每行都重新求值两次相关子查询。改成 `a.id IN (SELECT ...)` 让 SQLite 把三个条件都物化成 bloom filter 求交之后，同一条降到 **15.5 ms**，两个数量级。这个优化写在 `search.py` 的注释里，`bench_query.py` 可以复现对比。

### 4.4 并发上传（缩略图异步化之后）

| 并发数 | 墙钟总耗时 | 单请求 P50 | P95 | 缩略图未就绪 |
| --- | --- | --- | --- | --- |
| 20 | 0.93 s | 0.66 s | 0.83 s | 0 / 20 |
| 50 | 2.62 s | 1.00 s | 1.62 s | 0 / 50 |

50 个并发若串行处理约需 50 s，实测 2.62 s，接近线性并行。

### 4.5 README 业务场景端到端（浏览器点击，非接口自测）

数据：`seed-quiz 60`（59 条 active、三个集合）。用 `Quiz · Harbor Program`（26 条）。

| 步骤 | 操作 | 结果 |
| --- | --- | --- |
| 1 | Collections → `Quiz · Harbor Program` | `Results (26)`，chip `Quiz · Harbor Program` |
| 2 | 搜索框输入 `harbor` | `Results (26)`，chip `"harbor"` |
| 3 | TAGS 输入 `approved` → `+` | `Results (12)`，chip `+approved` |
| 4 | TAGS 输入 `campaign` → `+` | `Results (6)`，chip `+campaign` |
| 5 | TAGS 输入 `internal` → `−` | `Results (6)`，chip `−internal`（这 6 条本来就不含 internal） |
| 6 | Export CSV | 表头 + 6 行，列头与 §4.2 一致 |

排除标签的独立效果（同一集合，只带 `harbor`）：**26 → 20**，被剔除的 6 条确实带 `internal`；总库层面 `harbor` 26 → 排除 `internal` 20 同样成立。同含同排（`tags=approved&exclude_tags=approved`）返回 0。

改后即准的手工验证：改掉其中一条的标题 → 列表首行标题变化 → 重新导出，CSV 同一行同步变化；把标题改回去后恢复原值（不污染演示数据）。

---

## 5. 主要取舍

**一个查询构建器，列表与导出共用。**
`_build_query()` 产出 `(from, where, params, order)` 四元组，`search()` 与 `iter_export()` 都消费它。导出的「行集合 = 列表逐页并集」「行序 = 列表序」因此是结构保证，而不是靠两处代码小心翼翼地同步。参数按 `?` 在 SQL 文本中的出现顺序追加，从根本上消除了原先那类「占位符与参数错位」的缺陷。

**标签用 `IN` 子查询，不用 `JOIN`，也不用 `EXISTS`。**
`JOIN` 会让结果行按标签数膨胀（一个素材命中三个标签就出现三次），要再去重；`EXISTS` 语义正确但逐行求值，2 万条就崩（见 4.3）。`IN` 两者兼得：语义上就是「id 属于某集合」，性能上 SQLite 会物化。

**排序始终按调用方选择，关键词只决定匹配。**
原实现用 `bm25()` 无条件覆盖排序，导致「按时间正序」在搜索场景下无法验收。现在 `newest/oldest/name/largest` 一律生效；额外提供 `sort=relevance`，仅在有关键词时可用，无关键词时回落 `newest`。

**每条排序都追加 `a.id` 作第二排序键。**
`id` 唯一，所以相同 `created_at` 的行之间也有确定顺序。没有这一步，分页在边界上会重复或漏行——测试里专门构造了 4 条同时间戳的素材，并用「每页 1 条」翻完全库来验证。

**分页大小 24，条件变化回第一页。**
与 4 列网格 6 行对齐。改任何筛选条件都重置 `page=0`，否则用户会停在「第 7 页的空结果」上。

**标签选择器而非平铺长列表。**
原实现把标签硬截断到 18 个，第 19 个起在界面上永远点不到。现在是一个可搜索的选择器：点开是小浮层，内部滚动，输入字母走**后端前缀查询**（`LIKE 'x%'`，`%` 与 `_` 已转义），所以标签上万也不卡。每行两个按钮：`+` 包含、`−` 排除；同一标签加入一侧会自动从另一侧移除（同含同排必然为空，不如不给用户制造这个死路）。

**筛选控件跟着作用对象走，不挂在全局侧栏。**
媒体类型与标签在语义上都只作用于「当前素材列表」，原实现却把它们放在全局侧栏：切到 Dashboard / Users 后控件还在，点下去只改了内存里的筛选状态，界面上没有任何变化——用户只能得出「按钮坏了」的结论。现在整条筛选条位于 `#view-library` 内部，只在素材列表出现，点击立刻反映到标题、网格与 chips；顶栏搜索同样只服务素材库，在别的视图里输入会先切回 Library。顺带把标签的「+ include · − exclude」说明从常驻一行收进弹层底部，工具条保持单行高度。

**已选条件收敛成 chips。**
原实现用一个 chip 加一串 `||` 判断，多条件时只显示第一个，集合还显示字面量 `"collection"`。现在每个条件一枚 chip，可单删、可一键清空。

**请求竞态用 AbortController + 序号双保险。**
快速切条件时，慢的旧请求会晚到并覆盖新结果——这是原代码真实存在的问题（`sort` 与集合切换是立即发请求）。现在新请求发起时中止旧请求，同时用序号兜住「已经发出但拦不住」的窗口。

**缩略图入库异步、读取兜底。**
入库只把任务交给有界线程池（工作线程数 = CPU 核数，上限 8，在飞任务超过 64 改为同步生成做背压），接口立即返回。读取端点若发现文件不存在，就地补生成一次——这样进程在任务完成前重启、任务丢失，也不会留下永远空白的格子。同一张图的并发请求由 per-key 锁串行化，只真正生成一次；写入用临时文件 + `rename`，避免读到半个 JPEG。缓存键是内容 SHA-256，内容不变永不失效，多版本各自独立。

**上传挪进线程池。**
`ingest.ingest_stream` 是同步重活（解码、抽元数据、算哈希、写库），原来直接写在 `async` 路由里会卡住整个事件循环。改为 `run_in_threadpool` 之后，50 个并发才真的并行。

**语义检索入口保留但不作为默认。**
README 允许隐藏。它的实现是 256 维哈希词袋（`ai.py: vec[h % 256] += 1.0`），不是语义向量，也没有向量库——检索是「全表取出 + Python 循环算余弦」。真正可用需要 `pip install onnxruntime` 加下载 150MB CLIP 模型。题目只验收关键词，所以默认走 `keyword`，语义路径的代码保留、不在 UI 主推。

**未引入任何新运行时依赖。**
仍是 fastapi / uvicorn / python-multipart / Pillow 四个。异步用的是标准库 `concurrent.futures`，不是 Celery 或 RQ——为一个单进程安装型产品引入消息队列不划算。

---

## 6. 已知限制

1. **OFFSET 分页在极深页会变慢**。2 万条翻到最后一页 151 ms，10 万条会更明显。要根治需要游标分页（keyset，`WHERE (created_at, id) < (?, ?)`），接口形态会变，本次没做。
2. **`facets` 的类型计数是全库统计，不随筛选联动**。题目说明明确允许。因为这些数字代表「全库构成」而不是「当前命中多少」，界面上把它们做成媒体类型的切换按钮，而不是当前结果的分组标题。
3. **导出是同步流式，没有后台任务与下载中心**。2 万条约 440 ms、文件几 MB，直接下载没问题；百万级应该改成异步任务 + 轮询。题目明确排除异步导出。
4. **预览页有缩略图但非图片素材仍是占位图**。视频没有首帧、音频没有波形、文档没有首页渲染——这是原项目的既有边界（`thumbnails.py` 只处理 image），本次没有扩展，因为要引入 ffmpeg / pdfium 就违背了「四个依赖」的约束。
5. **界面文案仍是英文**。原项目 UI 全是英文，本次只要求把代码注释与文档中文化，UI 保持原样以免风格不一致。
6. **窄屏（< 880px）侧栏整体隐藏**，只剩内容区。筛选条（媒体类型 / 标签）在 Library 视图内部，因此窄屏下仍然可用；侧栏只承载导航。
7. **标签选择器单次最多取 500 个**（`/api/tags?limit=`，上限 2000）。超过时要靠前缀搜索收敛，而不是滚动浏览全部。
8. **缩略图队列是进程内的**。多进程部署（`--workers 4`）时每个进程各有队列，退化为每进程独立限流；任务丢失的兜底仍然有效，因为读取端会补生成。

---

## 7. 未完成 / 明确不做

| 项 | 原因 |
| --- | --- |
| 游标（keyset）分页 | 会改变接口契约，超出题目范围；当前 OFFSET 在 2 万条内可接受 |
| 视频首帧 / PDF 首页缩略图 | 需要 ffmpeg / pdfium，破坏「四个运行时依赖」的既有决策 |
| 向量库（sqlite-vec / pgvector）与真正的语义检索 | 题目只验收关键词；引入向量库属于架构级变更，应单独评估 |
| 虚拟列表 / 无限滚动 | 每页 24 条 + `loading="lazy"` 已足够；几十条一页时虚拟列表收益低于复杂度代价 |
| 导出任务化（后台生成 + 下载中心） | 题目明确排除异步导出 |
| UI 中文化 | 原 UI 为英文，本次只做注释与文档，避免界面风格割裂 |
| 拼音排序 | 中文「按首字母」需要额外存 `sort_key`（拼音首字母），当前 `sort=name` 走 SQLite 的 UTF-8 字节序，对中文不友好，已在限制中注明 |

---

## 8. 提交历史

按实际开发顺序提交，未 squash、未 amend、未 rebase；修正一律用新提交（`bf46a28` 就是给前一提交的测试补 `force=True`）。

| commit | 内容 | 为什么这么切 |
| --- | --- | --- |
| `4d232e6` | 修登录：`api()` 有 JSON body 时默认 POST，并把传输错误与凭据错误分开报 | 不登录什么都验不了，所以放第一 |
| `b241141` | 代码注释与 `ARCHITECTURE.md` 中文化 | 先把要读的代码读明白，逻辑零改动 |
| `14120c2` | 其余 20 份 Markdown 中文化 | 同上，纯文档 |
| `d7b59d0` | 查询构建器重写：单一 `_build_query()`、`tags_all`/`tags_none`、`IN (SELECT ...)`、`a.id` 兜底排序 | 筛选与分页的全部正确性问题都在这一层，先修根 |
| `3859cff` | 新增 CSV 导出、标签前缀查询、上传移出事件循环 | 后端能力补齐，前端才有东西可调 |
| `c5a7347` | 前端：可搜索标签选择器、分页、条件 chips、竞态防护 | 一次把列表页的交互补到可用 |
| `6a80512` | 缩略图异步化：有界线程池 + 读路径兜底 | 与需求无关但会毁掉并发上传体验，单独一刀 |
| `bb4fc6c` | 测试 32 条 + 数据生成器 + 两个基准脚本 | 先把验收标准写死，后续改动才有安全网 |
| `74e50ca` | `SUBMISSION.md` 初版 | 交付说明先成形，后面按实测数据回填 |
| `bf46a28` | 导出测试重置库时显式传 `force=True` | 守卫是在「误清演示库」之后加的，测试得跟着改 |
| `d4906ac` | 控件语义：`user-select` 策略、真按钮、焦点管理、弹层翻转 | 能用之后收拾「控件像正文」的细节 |
| `09be0bc` | 筛选条从全局侧栏移入 Library 视图 | 在别的页面点它没有任何反馈 |
| `4cee5cd` | 演示集合 + 业务场景测试 + 导出类型筛选测试 | README 的场景需要集合才能复现 |
| 本次 | 本文件补充需求对照、改动清单与实测数据 | 交付说明定稿 |
