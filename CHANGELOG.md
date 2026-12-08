# 变更日志

Keepstack 所有值得记录的变更都写在这里。格式遵循
[Keep a Changelog](https://keepachangelog.com/)，项目目标遵循语义化版本。

## [未发布]

### 新增

- 把常见的 XMP RDF 字段解析成结构化元数据、目录字段与全文索引内容。
- 装有 Tesseract 时，在入库阶段对图片做 OCR，让扫描件与照片里的文字可被检索。不新增 Python 依赖；用 `KEEPSTACK_OCR_ENABLED=false` 关闭。
- 本机 CLIP 视觉模型（可选 `pip install onnxruntime`）：可对图像内容做真正的语义检索、视觉相似与零样本自动打标，无需 API key；另有 `python -m keepstack reindex` 命令用于给已有目录重建向量。
- 对外声明支持 IIIF Image API level 2，并支持区域裁剪、百分比区域、best-fit 尺寸与旋转。
- 新增 `python -m keepstack gc`，用于清除不再被有效素材及其版本历史引用的 blob 文件。

- IIIF Presentation API 3.0 清单，端点 `GET /iiif/3/{uuid}/manifest.json`，让 Mirador、Universal Viewer 等阅读器能直接带标签与元数据打开素材。
- 登录限流：同一用户名与 IP 反复失败会被锁定，返回 429 与 `Retry-After`，锁定事件写入审计日志。可通过 `KEEPSTACK_LOGIN_MAX_ATTEMPTS` 与 `KEEPSTACK_LOGIN_LOCKOUT_SECONDS` 调整。

### 变更

- Web 界面切换为浅色主题：白色与柔灰底色配靛蓝强调色，覆盖整个应用、占位图与分享页。
- 把生成的种子图说明文字改为居中，方形缩略图不再把它裁掉。
- 整理界面外壳：抽屉或上传弹窗打开时锁定背景滚动（一个滚动条而不是两个），滚动条改为细窄并带主题色，下拉控件换成自定义箭头并加大内边距。

## [0.1.0] - 2026-06-28

第一个可用版本。一个完整的 DAM 核心，坐落在「标准丰富的遗产类工具」与「现代 AI 图库」之间的空隙里。

### 新增

- 内容寻址的 blob 存储，自动去重并带 SHA-256 完整性校验
- 入库流水线：EXIF / IPTC / XMP 抽取与缩略图生成
- 检索：SQLite FTS5 全文、分面筛选，以及基于向量的语义检索（含「相似素材」模式）
- 集合、标签（手工与 AI 建议），以及单素材版本历史
- 四级角色权限（admin、editor、contributor、viewer），每次状态变更写审计日志，以及带令牌的限期分享链接
- 开放标准：Dublin Core 映射、OAI-PMH 2.0 端点，以及每个素材的 IIIF Image API 端点
- 全库完整性校验，用于数字保存完整性
- 可选 AI 增强（Groq 视觉、Cohere 向量），并带确定性的离线兜底，因此零 API key 下产品也完全可用
- 零构建的双色调 Web 客户端，以及覆盖全部资源的 REST API
- 一套全通过的测试、合成的种子数据，以及 Docker 部署

### 已知限制

在 [ROADMAP.md](ROADMAP.md) 中跟踪，并在 [COMPARISON.md](COMPARISON.md) 中诚实打分：没有服务商 key 时 AI 是启发式的；保存只做到完整性而没做格式迁移；IIIF 只到 level 1；还没有 OCR、SSO，也没有公开的无障碍合规报告。
