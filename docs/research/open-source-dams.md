# 开源 DAM 全景（调研原始资料）

2026 年 6 月经在线调研整理。这是带引用的原始发现文件，`RESEARCH.md` 里的合成对比由它归纳而来。

## A. 通用型开源 DAM

- **ResourceSpace**（PHP/MySQL，BSD 类许可，Montala）。政府/非营利客户名单最强：WWF、英国红十字会、UNICEF、乐施会、英国政府、欧盟委员会、NHS。AI 成熟：GPT 自动打标、Tesseract OCR、Whisper 语音转文字、InsightFace+FAISS 人脸识别。弱点：内存与依赖吃得很重，界面「不够直观」，文档薄。
- **Piwigo**（PHP/MySQL，GPLv2）。巴黎第一大学、法国内政部、美国西南虚拟博物馆在用。Docker 易部署。AI 只靠第三方 API；无原生 OCR/人脸。以图像为中心。
- **Razuna**（J2EE/ColdFusion，AGPLv3）。开源版已公开废弃（「不再维护」）；真正的产品是付费 SaaS。存在弃维护风险。
- **Pimcore**（PHP/Symfony）。DAM 是 PIM/MDM 套件里的一个模块。2025.1 起许可从 GPL 改为带营收门槛的 POCL。Copilot AI 较强。界面「不够现代」，需要开发人员。
- **Phraseanet**（PHP/Elasticsearch，GPLv3，Alchemy）。巴黎市、法国电视台、多家法国市政厅在用。IPTC/XMP/叙词表，ES 检索快。偏法国本土；管理后台难用；后继项目 Phrasea 走向不明。
- **EnterMedia / eMedia**（Java/Tomcat/ES，LGPL3）。社区极小（约 13 星），疑似停滞后改名。安装复杂。

## B. 博物馆 / 遗产藏品系统

- **CollectiveAccess**（PHP/MySQL，GPLv3）。遗产类重镇：西雅图市档案馆、白宫历史协会、9/11 纪念馆、AMNH、普林斯顿。随附 DACS/Dublin Core/VRA Core；通过 OAI-PMH 导出 EAD + Dublin Core；LC 与 Getty 词表；可导入 MARC。**没有**官方 Docker；无原生 AI。
- **Omeka / Omeka S**（PHP，GPLv3，RRCHNM/GMU）。哈佛、耶鲁在用。Omeka S 有 JSON-LD REST API + IIIF。学习曲线陡；模块多为单人维护（bus factor）；Classic 版卡在已死的 Zend 2 上。
- **Tainacan**（WordPress 插件，GPLv3，巴西利亚大学）。30+ 家 IBRAM 博物馆、墨西哥联邦政府、按 Europeana 规范配置。有 REST API。绑死 WordPress；无 AI。
- **Daminion**（Windows，**专有**；免费 Standalone 版上限 1.5 万张图、单用户）。内建付费 AI 打标 + 本地人脸识别。服务器版付费。

## C. 机构库与数字保存

- **DSpace**（Java/Angular/Solr/Postgres，BSD，LYRASIS）。部署量最大（1500–3000+ 个库）：世界银行 OKR、WHO IRIS、MIT、哈佛 DASH、剑桥。OAIS、OAI-PMH、Dublin Core、SWORD、IIIF/Mirador。DSpace 7 的 Angular 重写让性能与无障碍双双退步；要 6–8 GB 内存。没有已交付的 AI（RAG 还在路线图上）。
- **Islandora**（Drupal+Fedora，GPL）。多伦多大学、Grinnell 在用。OAI-PMH + SPARQL + IIIF + MODS/RDF。随附 Tesseract OCR。「一堆软件拼起来……令人望而生畏」；技术栈最重。
- **Fedora Commons**（Java，Apache 2.0，LYRASIS）。爱尔兰/威尔士国家图书馆、斯洛文尼亚档案馆、美国 NLM、柏林国家图书馆在用。原生 RDF、LDP、SPARQL、OCFL 持久存储。只是裸中间件；迁移痛苦。
- **Archivematica**（Python/Django，AGPL3，Artefactual）。国家/州级档案馆的开源标准：温哥华市、IMF、加拿大图书档案馆、英国国家档案馆、Wellcome、MoMA。METS/PREMIS/Dublin Core/BagIt 的 AIP，PRONOM 格式登记表。微服务脆弱；Docker 仅开发用；无原生 AI。
- **Nuxeo**（Java，Apache 2.0，2021 年被 Hyland 收购）。加州大学各图书馆在用。Nuxeo Insight 机器学习（Rekognition/Comprehend/Vision）。被 Hyland 收购后开放性摩擦增多；不是 OAIS 保存。

## D. 主打 AI 的自托管图库（本地 AI 强，标准弱）

- **Immich**（TS/Flutter，AGPL3，约 10.5 万星）。CLIP 语义检索 + 本地人脸识别。Google Photos 的克隆。**没有** Dublin Core / OAI-PMH / IIIF / 保存能力。
- **PhotoPrism**（Go/TensorFlow，AGPL3）。本地人脸 + 物体打标，Ollama 生成描述。多用户功能锁在付费 Plus 之后。
- **LibrePhotos**（Django/React，MIT）。人脸聚类、BLIP/Moondream 描述、places365。
- **digiKam**（KDE，GPL2+）。桌面端；EXIF/IPTC/XMP 处理很深，本地人脸 + 深度学习自动打标。仅桌面，无多用户 Web。
- **Damselfly**（.NET，GPL3）。处理大型 IPTC 库，本地离线人脸/物体检测，有 RBAC。
- 相邻项目：AtroDAM、Mayan EDMS（OCR）、Cantaloupe（IIIF 图像服务器）、Lychee、Nextcloud Memories。

## 反复出现的缺口（这就是机会）

1. 遗产类/机构库这一层的安装与运维普遍痛苦（Archivematica、Islandora、DSpace、CollectiveAccess）。
2. 没有官方/在维护的生产级 Docker（CollectiveAccess、Omeka、EnterMedia、Archivematica 都只有开发用）。
3. 界面陈旧 / 无障碍审计不通过（Pimcore、Daminion、DSpace 7 退步）。
4. 规模上去之后检索弱或慢（Daminion、Omeka S、DSpace 7 高 CPU）。
5. 标准丰富的档位里，AI 要么缺失、要么是外挂、要么在付费墙后。
6. **最重要的一条：没有任何开源工具把「档案元数据标准（Dublin Core、METS、PREMIS、EAD、OAI-PMH、IIIF）」与「现代本地 AI + 干净界面」结合起来。** 遗产类工具有标准但没 AI/体验；图库有 AI/体验但没标准。交集是空的。
7. 单人维护 / 弃维护风险（Razuna 已废弃、EnterMedia 停滞、Omeka 模块单人维护、Pimcore 改许可、Nuxeo 的治理变动）。
8. API 薄或难用（CollectiveAccess、EnterMedia、早期 Omeka）。
