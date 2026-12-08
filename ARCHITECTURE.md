# 架构

Keepstack 是一个 Python 包，同时提供 REST API 和零构建的 Web 客户端。它
刻意做得很小：一个进程、一个 SQLite 库、一个 blob 目录、四个运行时依赖。
本文说明各部件如何协作，图可直接在 GitHub 上渲染。

关于这些大选择背后的理由，见 [docs/decisions/](docs/decisions/) 下的决策记录。

## 系统总览

```mermaid
flowchart LR
  subgraph client [Web 客户端]
    UI["零构建 SPA<br/>(HTML / CSS / 原生 JS)"]
  end
  subgraph server [Keepstack 进程 - FastAPI + Uvicorn]
    API["REST API<br/>app.py"]
    ING["入库流水线<br/>ingest.py"]
    SRCH["检索<br/>search.py"]
    STD["标准<br/>Dublin Core / OAI-PMH / IIIF"]
    AUTH["认证 + RBAC + 审计"]
    AI["AI 增强<br/>(可选)"]
  end
  subgraph store [本地数据目录]
    DB[("SQLite + FTS5<br/>目录库")]
    BLOB[["内容寻址<br/>blob 存储 (SHA-256)"]]
    THUMB[["缩略图 /<br/>渲染缓存"]]
  end
  ext["可选外部厂商<br/>Groq (视觉) / Cohere (向量)"]

  UI -->|HTTP| API
  API --> ING & SRCH & STD & AUTH
  ING --> AI
  AI -. "仅在配置了 key 时" .-> ext
  ING --> DB & BLOB & THUMB
  SRCH --> DB
  STD --> DB
  API --> BLOB & THUMB
```

服务端除了 FastAPI/Uvicorn（HTTP）和 Pillow（图像）之外全用标准库。没有
消息队列、没有缓存服务、没有外部数据库。

## 模块职责

| 模块 | 职责 |
|------|------|
| `config.py` | 环境变量驱动的配置，带安全的本地默认值 |
| `db.py` | SQLite 连接、建表语句、FTS5 全文索引 |
| `storage.py` | 内容寻址 blob 存储：去重、完整性校验、取回 |
| `metadata.py` | EXIF / IPTC / XMP 抽取，以及描述字段初始化 |
| `thumbnails.py` | 缩略图与按需缩放渲染（带缓存） |
| `ai.py` | 可选增强：打标、生成描述、向量，均带本地兜底 |
| `ingest.py` | 上传流水线：把存储、元数据、AI、索引串起来 |
| `search.py` | 关键词（FTS5）、分面筛选、语义（向量）检索 |
| `auth.py` | scrypt 口令、无状态 HMAC token、角色层级 |
| `audit.py` | 只追加的审计日志 |
| `standards.py` | Dublin Core、OAI-PMH 2.0、IIIF Image API |
| `app.py` | 各类资源的 FastAPI 路由，以及静态客户端挂载 |

## 数据模型

```mermaid
erDiagram
  users ||--o{ assets : uploads
  assets ||--|| asset_metadata : has
  assets ||--o{ asset_tags : tagged
  tags ||--o{ asset_tags : applied
  assets ||--o{ asset_versions : versioned
  collections ||--o{ collection_assets : groups
  assets ||--o{ collection_assets : "in"
  assets ||--o{ asset_custom_values : "custom fields"
  custom_fields ||--o{ asset_custom_values : defines
  assets ||--o{ share_links : shared
  users ||--o{ audit_log : acts

  assets {
    int id PK
    string uuid
    string sha256
    string media_type
    string title
    string status
    string storage_key
    blob embedding
    string retention_until
  }
  asset_metadata {
    int asset_id PK
    string exif_json
    string iptc_json
    string xmp_json
  }
  share_links {
    string token
    string expires_at
    int max_downloads
  }
```

`asset_fts` 是 FTS5 虚拟表，镜像可检索文本（标题、描述、标签、元数据），
由入库流水线负责保持同步。

## 入库流水线

系统里最重要的一条流程。只有一个函数 `ingest_stream`，把整条入库链路跑完，
素材落库那一刻就已经可被检索。

```mermaid
sequenceDiagram
  participant U as 客户端
  participant A as app.py
  participant I as ingest.py
  participant S as storage.py
  participant M as metadata.py
  participant AI as ai.py
  participant DB as SQLite

  U->>A: POST /api/assets (文件)
  A->>I: ingest_stream(bytes, filename)
  I->>S: store_stream -> sha256, key
  alt 相同 sha 已存在
    S-->>I: 命中已有 blob
    I-->>A: duplicate（去重命中）
  else 新内容
    I->>M: 抽取 EXIF / IPTC / XMP 与尺寸
    I->>S: 生成缩略图
    I->>DB: 写入素材 + 元数据 + 初始标签
    opt 是图片且开启了 AI
      I->>AI: 增强（标签、alt 文本、描述）
    end
    I->>DB: 重建 FTS 行 + 向量
    I-->>A: 已创建的素材
  end
  A-->>U: 201 与素材摘要
```

## 请求与鉴权流程

```mermaid
flowchart TD
  R["收到请求"] --> H{"带 Authorization<br/>Bearer token？"}
  H -->|无| P{"公开路由？<br/>(分享链接、OAI、IIIF、缩略图)"}
  P -->|是| OK["直接响应"]
  P -->|否| E401["401"]
  H -->|有| V{"HMAC 有效<br/>且未过期？"}
  V -->|否| E401
  V -->|是| ROLE{"角色是否<br/>够这个路由？"}
  ROLE -->|否| E403["403"]
  ROLE -->|是| AUD["写审计日志<br/>(仅写操作)"] --> OK
```

token 是用服务端密钥签名的无状态 HMAC 载荷（标准库实现的最小 JWT 方案），
所以没有会话存储，也没有密码学依赖。

## 为什么长成这样

- **一个进程、一个文件。** SQLite 加一个 blob 目录，意味着整个仓库可移植，
  不需要额外准备或备份任何数据库服务。见
  [ADR-0001](docs/decisions/ADR-0001-sqlite-over-a-database-server.md)。
- **按哈希存储。** 去重和完整性校验是同一套机制。见
  [ADR-0002](docs/decisions/ADR-0002-content-addressable-storage.md)。
- **AI 可选，永不强制。** 只有配了 key 才调用厂商，否则走确定性的本地逻辑。
  见 [ADR-0004](docs/decisions/ADR-0004-optional-offline-ai.md)。

## 规模边界与当前限制

诚实地把现有设计的边界写清楚：

- WAL 模式下的 SQLite，对自托管 DAM 这种「读多写少」的负载，撑到几十万条
  素材没问题。写入并发很高时才会想换 Postgres；查询层与存储层刻意保持朴素
  的 SQL 和窄接口，就是为了以后能换而不动应用层。
- 语义检索目前是把候选集的向量全量取出来在 Python 里排序。几万条以内没
  问题；再往上需要 ANN 索引（例如 sqlite-vec 或 pgvector）。已记录在
  [ROADMAP.md](ROADMAP.md)。
- 缩略图目前是在请求里同步生成的。视频与文档的大规模渲染以后要挪到后台
  任务里。

补充（本次测评实测）：2 万条素材 / 6 万条标签关系下，单标签筛选约 3.6 ms、
「包含 + 排除」约 8 ms、关键词 + 时间排序约 10.8 ms、facet 标签聚合约
29.5 ms。facet 聚合是单次列表请求里最贵的一步，且与筛选条件无关。
