# DAM 市场调研：前 20 名，以及 Keepstack 如何胜过它们

这份文档是塑造 Keepstack 的那份调研。它考察主流的数字资产管理系统，并有意聚焦于政府、国家档案馆、博物馆、图书馆与大型机构真正在部署的那些，然后提炼出「让最好的那几个之所以好」的能力，再把每一项优势与缺口映射到 Keepstack 里一个具体的设计决策上。

所有结论来自 2026 年 6 月进行的在线调研。带完整引用的原始资料在 [`docs/research/`](docs/research/)。

---

## 1. 市场分成两个从未交集的阵营

本次调研最重要的发现是结构性的：

- **标准丰富的遗产与保存类工具**（ResourceSpace、CollectiveAccess、Omeka、DSpace、Islandora、Fedora、Archivematica、Axiell、Preservica）有深厚的元数据标准（Dublin Core、METS、PREMIS、EAD、MARC、LIDO）、OAI-PMH 收割、IIIF，以及真正的数字保存能力，但界面古老、安装痛苦、几乎没有内建 AI。

- **AI 丰富、体验现代的媒体图库**（Immich、PhotoPrism、LibrePhotos，以及商业侧的 Bynder 与 Adobe）打标、语义检索、界面都很出色，但档案类元数据支持很少甚至没有，没有 OAI-PMH、没有 IIIF、也不支持保存类格式。

目前没有任何开源工具占据这个交集。那个交集，加上真正简单的安装、无障碍的界面和快速的检索，就是 Keepstack 要填的缺口。

---

## 2. 前 20 名（按政府场景加权）

对公共部门、档案与机构采购方最重要的二十个系统，商业与开源混合；`OSS` 标记其中的免费开源项目。

| # | 系统 | 类型 | 强在哪 | 值得注意的公共部门 / 机构用户 |
|---|--------|------|--------------------|----------------------------------------------|
| 1 | **Orange Logic / Cortex** | 商业 | 区域级 RBAC、OAIS 保存 + WORM、DRM、公开的 508 VPAT | UNICEF、国家地理、BBC、Colonial Williamsburg |
| 2 | **Adobe AEM Assets** | 商业 | 唯一真正产品级 FedRAMP Moderate；Sensei/Firefly AI；AI 替代文本 | 美国人口普查局、NASA、俄克拉何马州 |
| 3 | **OpenText Media Management** | 商业 | 素材与视频上的记录保管、ECM 集成、IRAP | 英国 G-Cloud 在列；联邦 ECM 覆盖面广 |
| 4 | **Preservica** | 商业 | 主动数字保存（OAIS）、FOIA / 公共记录门户、经 M365 做保管 | 英国国家档案馆、约 20 个美国州档案馆、洛杉矶县、联合国 |
| 5 | **MediaValet** | 商业 | Azure 原生安全、不限用户数定价、政府门户 | 美国海军协会、Kawartha Lakes 市 |
| 6 | **NetX** | 商业 | 博物馆 CMS 集成、IIIF、下载理由审批流、可本地部署 | 大都会博物馆、MoMA、古根海姆、联合国反恐机构、圣迭戈市 |
| 7 | **Axiell** | 商业 | 最深的 GLAM 标准（SPECTRUM、ISAD(G)、EAD、MARC、LIDO）、按字段的 RBAC | 史密森尼 NMNH、伦敦自然历史博物馆、Te Papa、加拿大 CHIN |
| 8 | **Canto** | 商业 | 品牌门户、AI 视觉检索、强势的政府采购渠道（Carahsoft） | 通过 NASPO、TIPS、OMNIA 覆盖美国州与地方及教育 |
| 9 | **Widen / Acquia DAM** | 商业 | 200+ 集成、面向联邦式组织的多实例 | 堪萨斯大学、佐治亚州、宾州 |
| 10 | **Bynder** | 商业 | 最成熟的 AI（自然语言检索、相似、OCR、人脸、语音转文字）、最佳体验 | 全球企业品牌；UTS |
| 11 | **Brandfolder（Smartsheet）** | 商业 | 易用、带伙伴上传的品牌门户 | 美国国会图书馆 / NIH（经 Smartsheet Gov） |
| 12 | **Aprimo** | 商业 | 受监管行业工作流、到期触发素材封锁 | 美国 DHS、哈佛、华盛顿州 |
| 13 | **Cloudinary** | 商业 | 可编程媒体 API、实时变换 + CDN | 开发者平台；定价透明 |
| 14 | **Frontify** | 商业 | 品牌规范 + 门户、欧盟数据驻留 | 微软、汉莎（品牌场景，非政府） |
| 15 | **ResourceSpace** | OSS | 可配置元数据、成熟 AI（GPT 打标、Tesseract OCR、Whisper、人脸） | 英国政府、欧盟委员会、NHS、UNICEF、乐施会 |
| 16 | **DSpace** | OSS | OAI-PMH、Dublin Core、SWORD、IIIF；部署量最大的机构库 | 世界银行、WHO、MIT、哈佛、剑桥 |
| 17 | **CollectiveAccess** | OSS | DACS/Dublin Core/VRA Core、EAD + OAI-PMH 导出、Getty/LC 词表 | 西雅图市档案馆、白宫历史协会、9/11 博物馆 |
| 18 | **Archivematica** | OSS | OAIS AIP（METS/PREMIS/BagIt）、PRONOM 格式策略 | 加拿大图书档案馆、英国国家档案馆、IMF、温哥华市 |
| 19 | **Omeka S** | OSS | JSON-LD 关联数据、IIIF、Dublin Core、多站点 | 哈佛、耶鲁、多所高校图书馆 |
| 20 | **Islandora / Fedora** | OSS | OAI-PMH + SPARQL、IIIF、OCFL 持久存储、Tesseract OCR | 爱尔兰/威尔士国家图书馆、美国 NLM、多伦多大学 |

荣誉提名：**Pimcore**（PIM+DAM，现已改为营收门槛许可）、**Phraseanet**（巴黎市、法国电视台）、**Tainacan**（30+ 巴西博物馆）、**Piwigo**（法国内政部），以及把免费本地 AI 的天花板顶上去的 **Immich / PhotoPrism / digiKam**。

---

## 3. 最好的那几个好在哪

横向看下来，十项能力区分了「认真的 DAM」和「一个网盘」。逐项列出最强厂商与它们证明的事：

1. **细粒度访问控制 + 审计 + SSO。** Orange Logic（区域/属地）、Axiell（按字段）、NetX（下载理由）。政府买家把「完整可查询的审计轨迹」和「逐记录权限」当作最低门槛。
2. **开放元数据标准。** Dublin Core、IPTC/XMP、EAD、MARC、LIDO、VRA Core。Axiell 与开源遗产类工具单靠标准保真度就能赢下 GLAM 的单子。
3. **互操作端点。** OAI-PMH 收割与 IIIF Image API 让聚合方能镜像并深缩放馆藏。DSpace、Islandora、NetX。
4. **数字保存。** OAIS（ISO 14721）、完整性校验、格式迁移、WORM。Preservica 与 Orange Logic 是专门为此而生；Archivematica 是国家档案馆领域的开源标准。
5. **AI 增强。** 自动打标、自然语言与语义检索、OCR、人脸识别、AI 替代文本。商业侧 Bynder 与 Adobe 领先；Immich/PhotoPrism 证明这在普通硬件上也能免费跑。
6. **权利与 DRM。** 使用权、许可到期、水印、到期触发封锁（Aprimo、Orange Logic）。
7. **分发。** 品牌门户、限期分享链接、CDN 分发、实时生成副本（Cloudinary、Canto、NetX、Brandfolder）。
8. **记录保管与 FOIA。** 保管计划、法律保留、处置、公共记录门户（Preservica、OpenText）。
9. **无障碍。** 公开的 Section 508 / WCAG VPAT，以及 AI 生成的替代文本（Adobe、Orange Logic、Preservica）。
10. **快速、分面、可靠的检索。** 现有厂商最常失手的能力，也是买家抱怨最多的一条。

---

## 4. 反复出现的失败（这就是机会）

同样的抱怨在两个阵营、各个价位上反复出现：

- **安装痛苦 / 没有可用于生产的 Docker。** Archivematica 被评价为「不可能做成一路点完的可执行程序」；Islandora 是「一堆软件拼起来……令人望而生畏」；DSpace 要 6 到 8 GB 内存；CollectiveAccess 没有官方 Docker。部署是开源方案的第一大障碍。
- **定价不透明且带惩罚性。** 几乎所有商业选项都是询价制。买家讨厌的模式：按高强度使用者席位（Canto）、按月活用户（Frontify）、超额就停账号的额度计费（Cloudinary）。
- **无障碍盲区。** 多数商业厂商不公开 508/WCAG 的 VPAT，可它对美国联邦机构与高校是硬性采购要求。
- **界面陈旧、检索弱。** 被点名的有 DSpace 7（一次退步）、Daminion、Aprimo、Bynder、Canto、Brandfolder、Frontify、Acquia。
- **AI 缺失或被付费墙挡住**（标准丰富的档位）；DSpace 的 AI 还是 2026 年路线图上的演示，CollectiveAccess 与 Archivematica 完全没有。
- **记录保管被锁进最贵的档位。**
- **供应商锁定与迁移痛苦。** 专有容器格式，以及 Adlib 迁到 Axiell 那类迁移负担，惩罚那些「以十年为单位思考」的档案馆。
- **开源项目的弃维护 / 治理风险**（Razuna 已废弃、EnterMedia 停滞、Pimcore 2025 年从 GPL 改许可、Omeka 模块多为单人维护）。

开源短期内现实上比不了的：真正的 FedRAMP / DoD IL4-IL5 授权，以及 Adobe 级、与 Creative Cloud 打通的生成式 AI。所以 Keepstack 明确瞄准那个可达的楔子：**州与地方政府、教育、博物馆、档案馆、图书馆，以及非营利/国际买家**——它们的硬约束是成本、无障碍、开放标准、数据主权与保管期限，而不是一份联邦云的 ATO。

---

## 5. Keepstack 如何设计成能胜过它们

Keepstack 就是坐在那个空集里的工具：档案级标准 + 现代本地 AI + 干净无障碍的界面，一条命令装完。下面每一行都把一项市场优势或缺口，对应到一个已交付或已设计的能力上。

| 市场优势 / 缺口 | 现有厂商怎么做 | Keepstack 怎么做 |
|-----------------------|--------------------|------------------|
| 易安装 / 生产级 Docker | 开源的标准做法就是难（6 到 8 GB 内存、仅开发用的 Docker） | 一次 `docker compose up`，或 `pip install` + `python -m keepstack`。四个依赖。SQLite，无外部数据库服务器 |
| 开放元数据标准 | 高级加购项，或博物馆专用版 | Dublin Core 映射内建；入库时抽取 EXIF / IPTC / XMP；OAI-PMH 2.0 端点；IIIF Image API |
| 互操作（收割 + 缩放） | 只有 DSpace、NetX、Islandora | 每个素材都随附 `/oai`（oai_dc）与 `/iiif/3/{id}` |
| 数字保存 / 完整性 | Preservica、Orange Logic（付费） | 内容寻址的 SHA-256 存储与去重；一键完整性校验（重新哈希比对记录的摘要）；保管至字段 |
| AI 增强 | 付费墙后（Bynder、Adobe）或完全缺失（遗产类档位） | 自动打标、替代文本、图像描述、语义检索内建且**免费**；离线可跑本地兜底，可选 Groq/Cohere key 升级 |
| 快速、分面、可靠的检索 | 全行业共同的抱怨 | 同一个目录里同时提供 SQLite FTS5 全文 + 实时分面 + 基于向量的语义 /「相似素材」 |
| 细粒度访问 + 审计 + RBAC | 商业上属于顶配功能 | 四个内建角色、scrypt 哈希口令、无状态令牌，每次写操作都写审计日志 |
| 无障碍 | 近乎全行业盲区 | 替代文本是一等字段，上传时由 AI 建议；单一无障碍设计体系上的双色调高对比界面 |
| 权利 / DRM | 付费档 | 每个素材带许可、权利声明、署名、使用到期字段 |
| 分发 / 分享 | 门户 + CDN（付费） | 带令牌、限期、限次下载的公开分享链接，配干净的公开访问页 |
| 版本管理 | 各家不一 | 完整版本历史，支持提升为当前版本，并保留每版来源信息 |
| 记录保管 | 付费墙后 | 保管至字段 + 审计轨迹，免费 |
| 无供应商锁定 | 专有容器 | 只用开放格式：磁盘上是标准文件、SQLite 目录、完整 REST API、以及不依赖 Keepstack 也能读的内容寻址 blob |
| 定价 | 询价 / 按席位 / 月活 | 免费开源（MIT）。无席位、无计量、无超量停机 |

诚实的边界：Keepstack 不追求 FedRAMP ATO，也不做生成式 AI 改图。它在多数买家真正所处的位置上取胜——把遗产类工具拥有的标准，与图库拥有的 AI 和体验结合起来，免费，一次安装。

---

*来源：带完整引用的结论见 [`docs/research/open-source-dams.md`](docs/research/open-source-dams.md)、[`docs/research/enterprise-government-dams.md`](docs/research/enterprise-government-dams.md) 与 [`docs/research/features-standards-ai-compliance.md`](docs/research/features-standards-ai-compliance.md)。*
