# 架构决策记录（ADR）

关于塑造 Keepstack 的各项选择的简短笔记：背景、决策，以及诚实的取舍。它们按决策发生的顺序编号，所以从上往下读就是一次「设计是如何成型的」巡览。

- [ADR-0001：用 SQLite，不用数据库服务器](ADR-0001-sqlite-over-a-database-server.md)
- [ADR-0002：内容寻址存储](ADR-0002-content-addressable-storage.md)
- [ADR-0003：零构建前端](ADR-0003-zero-build-frontend.md)
- [ADR-0004：可选、可离线的 AI](ADR-0004-optional-offline-ai.md)
- [ADR-0005：开放标准作为核心，而非插件](ADR-0005-standards-as-core.md)

每份记录都遵循同一个简短结构：背景（Context）、决策（Decision）、后果（Consequences，好处与代价）。新的决策会新增一个编号文件，而不是去改旧的，这样推理过程本身保留为一段历史。
