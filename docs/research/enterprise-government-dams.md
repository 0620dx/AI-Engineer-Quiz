# 企业级与政府级 DAM 全景（调研原始资料）

2026 年 6 月经在线调研整理。这是带引用的原始资料文件，供 `RESEARCH.md` 归纳使用。反复出现的主题：几乎没有厂商为 DAM 本身持有真正的产品级 FedRAMP 授权，而 Section 508 / WCAG 合规是近乎全行业的盲区。这两个缺口加上不透明的定价，定义了开源挑战者的竞争空间。

## 十五个平台

1. **Orange Logic / Cortex**（SaaS/AWS）。SOC 2、ISO 27001、PCI、HIPAA、TX-RAMP，**针对 WCAG 2.2 / 508 / EN 301 549 的 VPAT**；无 FedRAMP。入门约 6 万美元/年，不按席位。客户：UNICEF（100+ 办公室）、Colonial Williamsburg、Magnum Photos、国家地理、BBC。杀手锏：属地级细粒度权限 + 完整审计、**OAIS 数字保存 + WORM**、企业级 DRM、C2PA 来源信息。弱点：学习曲线陡、被评价「过于强势」、加购项贵。[安全/合规](https://www.orangelogic.com/features/dam-security-compliance)
2. **MediaValet**（SaaS/Azure）。SOC 2 Type II、ISO 27001；继承 Azure 的 FedRAMP High（无自有 ATO）。**所有档位都不限用户数**，入门约 6000 美元/年。客户：Kawartha Lakes 市、美国海军协会、Emory。杀手锏：Azure 原生安全、政府按部门门户、不限用户定价。弱点：界面陈旧，带 AI 的检索仍「不够直观」。[安全](https://www.mediavalet.com/why-mediavalet/security)
3. **Widen / Acquia DAM**（SaaS/AWS）。ISO 27001、SOC 1/2。**Acquia Cloud 是 FedRAMP，但 DAM 本身不在覆盖范围内。** 只有部分 VPAT，「尚未完全达到 AA」。客户：堪萨斯大学、佐治亚州、宾州。杀手锏：200+ 集成、多实例 DAM。弱点：检索不可靠、界面笨重、支持慢。[信任中心](https://security.acquia.com/)
4. **Bynder**（SaaS/AWS，可选数据驻留含仅美国）。ISO 认证面最广（27001/27018/22301）；无 FedRAMP，无 VPAT。客户：Spotify、Puma、KLM（政府足迹弱）。杀手锏：最成熟的 AI（100+ 语言自然语言检索、相似、OCR、人脸、语音转文字）、体验评分最高。弱点：成本涨得快、大库时卡顿。[安全](https://www.bynder.com/en/security/)
5. **Canto**（SaaS）。ISO 27001；「正在监测以取得 SOC 2」（没有已完成的报告）；无 FedRAMP/VPAT。**政府渠道最强，经 Carahsoft**（NASPO、TIPS、OMNIA、E&I）。杀手锏：不限量品牌门户、AI 视觉检索、州与地方及教育（SLED）采购通道。弱点：界面笨重、大文件卡顿、人脸识别弱、平台内无法重命名文件。[Carahsoft 合作](https://www.carahsoft.com/news/canto-and-carahsoft-partner-to-deliver-digital-asset-management-solutions-to-government-and-education-markets-2025)
6. **NetX**（SaaS **与本地部署**）。**认证最弱**（未公开 FedRAMP/SOC 2/ISO/508）。客户：加拿大全球事务部、联合国反恐办公室、圣迭戈市、大都会博物馆（100 万+ 素材）、MoMA、古根海姆、NGA。杀手锏：深度博物馆 CMS 集成（Axiell、Gallery Systems）、**支持 IIIF**、权利与下载理由审批流。弱点：卡顿、AI 自动打标有限、文档有缺口。[客户](https://www.netx.net/customers)
7. **OpenText Media Management**（本地/云/混合；英国 G-Cloud）。**FedRAMP 属于 OpenText Cloud for Government（ECM/AppWorks），不属于 OTMM。** 508 VPAT 需索取；有加拿大 IRAP。杀手锏：保管策略可作用于视频与素材、AI 富媒体检索、深度 ECM 集成。弱点：配置极复杂、依赖顾问、有 bug。[FedRAMP 新闻稿](https://www.opentext.com/en-gb/about/press-releases/opentext-cloud-for-government-solution-achieves-fedramp-authorization)
8. **Adobe Experience Manager Assets**（云优先 + 本地部署）。**唯一真正的产品级 FedRAMP Moderate（AEM Managed Services），另有对照 WCAG 2.1/508 的 ACR/VPAT。** 客户：美国人口普查局、NASA、俄克拉何马州、萨克拉门托市。杀手锏：Sensei + Firefly（智能标签、OCR、**AI 替代文本**）、Content Credentials 来源信息、Dynamic Media、Creative Cloud。弱点：成本高昂、学习曲线陡、依赖系统集成商。[FedRAMP 市场](https://www.fedramp.gov/marketplace/products/F1509037239/)
9. **Aprimo**（SaaS/Azure）。仅 SOC 2 Type II；信任页上没有 ISO/FedRAMP/508。客户：美国国土安全部、哈佛、华盛顿州。杀手锏：受监管行业工作流（MLR/合规）、到期触发素材封锁、智能体式 AI 元数据。弱点：搭建陡、检索慢、看板改动要走付费支持。[信任](https://trust.aprimo.com/compliance)
10. **Brandfolder（Smartsheet）**（SaaS/GCP）。SOC 2 + ISO 27001；**FedRAMP/IL4 附在独立的 Smartsheet Gov 上，不在 Brandfolder 上。** 杀手锏：易用性顶级、带伙伴上传的品牌门户、AI 自动打标并按分类体系分流。弱点：组织功能过载、检索弱、停滞、没有小公司档位。[安全](https://help.smartsheet.com/articles/2482853-Brandfolder-Security)
11. **Cloudinary**（面向开发者的 DAM，SaaS/AWS）。**公开透明定价**（Free/$89/$224/Enterprise）。SOC 2、ISO 27001；自有信任中心没有真实的 FedRAMP 声明；无 VPAT。杀手锏：可编程媒体 API/SDK、实时变换 + CDN、AI 媒体处理。弱点：成本不可预测、**超额度直接停账号**、多用户治理弱（「外挂式」）。[信任](https://cloudinary.com/trust)
12. **Frontify**（SaaS/AWS，美国或法兰克福）。ISO 27001、TISAX、Cyber Essentials、HIPAA；没有自有 SOC 2，无 FedRAMP/508。客户：微软、Uber、汉莎（无政府客户）。杀手锏：品牌管理套件（规范 + 门户）、欧盟数据驻留。弱点：界面笨重、API 弱、按月活用户计价、规模上去后检索退化。[安全](https://www.frontify.com/en/security)
13. **Preservica**（数字保存，SaaS + 私有云；英国 G-Cloud）。**低端定价透明**（免费 Starter，Starter Plus 310 美元/月）。SOC 2、ISO 27001/9001、Cyber Essentials Plus、TX-RAMP、**对照 WCAG/508 的 VPAT + ADA Title II**；遵循 OAIS（ISO 14721）。客户：**英国国家档案馆、约 20 个美国州档案馆、洛杉矶县、波士顿市、NYPL、耶鲁、联合国**。杀手锏：**主动数字保存**（持续格式迁移）、防篡改的监管链、**经 M365 标签实现记录保管**、**FOIA/公共记录门户**。弱点：公开评测很少、无 FedRAMP、作为日常分发型 DAM 偏弱。[信任中心](https://preservica.com/trust-center)
14. **Axiell**（藏品管理，SaaS + 本地部署；英国 G-Cloud）。ISO 27001；无 SOC 2/FedRAMP。真正的强项是**领域标准**：SPECTRUM、ISAD(G)、DACS、RAD、RDA、MARC、Dublin Core、EAD、LIDO、CIDOC，以及 OAI-PMH/SRU。客户：史密森尼 NMNH、伦敦自然历史博物馆（1370 万条记录）、AMNH、Te Papa、梵高博物馆；在加拿大 CHIN 供应商名录内。杀手锏：最深的档案/博物馆标准、EMu 支撑 1000 万+ 规模、按字段 RBAC、关联开放数据。弱点：学习曲线陡、以数据库为中心、迁移负担重；**藏品管理不等于 OAIS 保存**。[Collections Trust](https://collectionstrust.org.uk/software/axiell-collections/)
15. **Extensis Portfolio**（主要本地/服务器部署）。**Portfolio 没有 SOC 2/ISO/FedRAMP/508。** 客户：贝勒、哥伦比亚（评估中）、Teylers 博物馆（偏企业与高教）。杀手锏：易用、快速视觉检索、NetPublish 公开门户带 **VRA Core/Spectrum 模板**、可选本地部署。弱点：100 万+ 时扩展出问题、同步不可靠、不是保存/合规平台。[research.com](https://research.com/software/reviews/extensis-portfolio)

## 政府为什么选它们（采购驱动因素）

- **FedRAMP / DoD IL4-IL5** 联邦云授权（只有 Adobe AEM 持有真正的产品级 FedRAMP Moderate；其余是继承、同门产品、或干脆没有）。州/地方/教育则退而使用 TX-RAMP / StateRAMP，以及 Carahsoft/NASPO/OMNIA/TIPS 这类合作采购通道。
- **无障碍（Section 508 / WCAG 2.x / EN 301 549）**，需提供 VPAT/ACR。只有 Orange Logic、Adobe、OpenText（需索取）、Preservica 公开了有实质内容的合规报告。
- **记录管理 / 保管计划 / 法律保留**（OpenText、Aprimo、Preservica）。
- **审计轨迹 / 监管链**（Orange Logic、MediaValet、Aprimo、OpenText、Preservica）。
- **细粒度访问控制 / 分级分类**，配 SSO（Orange Logic 细到属地，Axiell 细到字段，NetX 带理由说明）。
- **本地部署 / 气隙隔离 / 数据驻留**（NetX、OpenText、Extensis、Axiell 支持本地；Bynder/Frontify/Preservica/Cloudinary/Acquia 可选驻留地）。
- **长期数字保存（OAIS / 格式迁移）**（Preservica、Orange Logic）。
- **FOIA / 公共记录 + 公开发现门户**（Preservica、NetX、Canto、Extensis NetPublish）。
- **GLAM 领域元数据标准** SPECTRUM/ISAD(G)/Dublin Core/EAD/MARC/LIDO/VRA Core/IIIF（Axiell、NetX、Extensis）。
- **采购通道** GSA/SEWP/Carahsoft（美国）、G-Cloud（英国）、CHIN（加拿大）。

## 一个免费开源工具的缺口 / 机会

1. **无障碍缺口近乎全行业**（多数不公开 508/WCAG 的 VPAT），可它却是硬性采购要求。开箱即符合 WCAG 2.2 AA + AI 替代文本，能在一项它们通不过的勾选项上直接胜出。
2. **定价不透明且带惩罚性**（询价制、按高强度席位、月活、超额就停账号的额度计费）。免费 + 可自托管 + 可预测，直接赢。
3. **自托管 / 数据主权，且不用企业级价格**（免费就能气隙隔离，这是开源的主场）。
4. **记录保管 / 处置被锁进最贵的档位。**
5. **把开放元数据标准当一等公民**（Dublin Core、EAD、MARC、LIDO、IIIF、OAI-PMH），而不是做成博物馆专用版。
6. **检索质量是全行业抱怨**（Acquia、Bynder、Canto、Brandfolder、Aprimo、Frontify）；而今天现代化的向量/语义检索已经便宜了。
7. **审计 + 细粒度 RBAC + 监管链校验和**，对上现有厂商只留给顶配档的功能。
8. **无供应商锁定 / 开放格式**（迁移痛苦是现有厂商反复出现的失败点）。
9. **「够用」的门槛其实低于价格**（现有厂商复杂、依赖顾问、功能过载）。

**开源短期内大概比不了的：** 真正的 FedRAMP/IL4-IL5 ATO，以及 Adobe 级生成式 AI + Creative Cloud。所以现实的开源楔子是**州/地方/教育、博物馆/档案馆/图书馆、非营利/国际**买家——它们的硬约束是成本、无障碍、开放标准、数据主权与保管期限，而不是一份联邦云的 ATO。
