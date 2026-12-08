# 路线图

Keepstack 今天已经交付了完整的核心。下面是演进方向，其中大部分是把 [COMPARISON.md](COMPARISON.md) 里那些诚实的缺口转成方向。勾选项是已建成并验证过的，未勾选是计划中。

## 已交付（v0.1.0）

- [x] 上传，含内容寻址去重与 SHA-256 完整性校验
- [x] EXIF / IPTC / XMP 抽取与缩略图
- [x] 全文检索（FTS5）、分面筛选、语义检索，以及「相似素材」
- [x] 集合、标签（手工与 AI）、单素材版本管理
- [x] 四级角色 RBAC、审计日志、限期与限次下载的分享链接
- [x] Dublin Core、OAI-PMH 2.0、IIIF Image API 端点
- [x] 全库完整性校验
- [x] 可选、可离线的 AI（Groq 视觉、Cohere 向量）
- [x] 双色调 Web 客户端与完整的 REST API

## 下一步：在不依赖云端的前提下补上 AI 差距

- [x] 进程内本地视觉模型（小型 CLIP），让自动打标与语义检索在零 API key 下就是真的，而不只是启发式（#5）
- [ ] 近似最近邻索引（sqlite-vec 或 pgvector），让语义检索能撑过数万条素材
- [x] 本地 OCR（Tesseract），让扫描件与图片内文字可被检索（#4）

## 下一步：把标准做深

- [x] IIIF Image API level 2：region、旋转、best-fit 尺寸（由 #7 贡献）
- [x] IIIF Presentation API 清单（#15）
- [ ] OAI-PMH 续传令牌（resumption token）与按 set 的选择性收割
- [ ] METS 打包并内嵌 PREMIS 事件，用于保存场景的交换
- [x] 把 XMP 解析成结构化字段，而不是原样存储（由 #8 贡献）

## 下一步：政府与合规相关能力

- [ ] 公开的 Section 508 / WCAG 2.2 无障碍合规报告（VPAT）
- [ ] 对 Web 客户端做完整的键盘与屏幕阅读器审计
- [ ] 在保管期限字段之上，加法律保留（legal hold）与处置流程
- [ ] 面向 FOIA / 公共记录请求的非破坏性脱敏副本
- [ ] SSO（SAML / OIDC）与 SCIM 账号同步
- [ ] C2PA Content Credentials：读取、验证，并在多次编辑间保留

## 更远：保存与规模

- [ ] OAIS 式的主动格式迁移，配格式策略登记表
- [ ] 后台工作进程，用于视频转码与文档渲染
- [x] 通过 `python -m keepstack gc` 回收孤儿 blob（由 #6 贡献）
- [ ] 可选的 Postgres 后端，应对高写入并发

有能改变这个顺序的使用场景？提个 issue。
