# 为 Keepstack 贡献代码

Keepstack 是刻意做小的，所以从 clone 到跑出一个已验证的改动很快。这份指南同时也是一张不错的代码地图，即使你只是想读代码。

## 安装与运行

```bash
git clone <你的 fork 地址>
cd keepstack
python -m pip install -r requirements.txt
python -m keepstack seed      # 可选：生成合成演示目录
python -m keepstack           # http://localhost:8000，用 admin / admin 登录
```

需要 Python 3.10 或更高版本。没有前端构建步骤：`web/` 下的客户端是纯 HTML、CSS、JavaScript，由应用直接托管。

## 跑测试

```bash
python -m pip install pytest
python -m pytest -q
```

测试跑在临时数据目录上，绝不会碰到真实仓库数据。如果你改了入库、存储、检索、认证或标准输出，请在 `tests/test_core.py` 中新增或更新用例。

## 各部分代码在哪

完整视图见 [ARCHITECTURE.md](ARCHITECTURE.md)。简版：

| 你想改的东西 | 去哪看 |
|--------------------|---------|
| 上传流程 | `keepstack/ingest.py` |
| 存储、去重、完整性校验 | `keepstack/storage.py` |
| 元数据抽取 | `keepstack/metadata.py` |
| 检索行为 | `keepstack/search.py` |
| AI 打标或向量 | `keepstack/ai.py` |
| Dublin Core、OAI-PMH、IIIF | `keepstack/standards.py` |
| 认证、角色、令牌 | `keepstack/auth.py` |
| API 路由 | `keepstack/app.py` |
| Web 界面 | `web/index.html`、`web/styles.css`、`web/app.js` |
| 数据库表结构 | `keepstack/db.py` |

## 加一个功能，最短路径

1. 如果是架构层面的选择，在 [docs/decisions/](docs/decisions/) 里补一份简短记录，说明取舍。
2. 动手改，保持上面的模块边界。
3. 加一个「没有你这个改动就会失败」的测试。
4. 如果动了界面，截一张图放进 `docs/screenshots/`。
5. 在 [CHANGELOG.md](CHANGELOG.md) 的 "Unreleased" 小节下补一条。

## 代码风格

- 跟周围代码保持一致。模块都小而单一职责，请保持这个样子，不要养出一个什么都装的垃圾桶文件。
- 优先用标准库。新增运行时依赖需要充分理由，因为「只有四个依赖」本身就是个特性（见 [ADR-0001](docs/decisions/ADR-0001-sqlite-over-a-database-server.md)）。
- 文档与注释写得直白，不要用破折号堆叠。

## 适合新手的 issue

找 `good first issue` 标签。[路线图](ROADMAP.md)里也列了一些自成一体的小项（本地 OCR、IIIF level 2、XMP 解析），适合当起点。
