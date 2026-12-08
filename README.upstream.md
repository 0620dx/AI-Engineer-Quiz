<div align="center">

# Keepstack

**一个免费、开源、AI 原生的数字资产管理（DAM）系统，按档案与政府级标准构建。**

[![CI](https://github.com/exekyute/keepstack/actions/workflows/ci.yml/badge.svg)](https://github.com/exekyute/keepstack/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Runtime deps](https://img.shields.io/badge/runtime%20deps-4-green)
![Status](https://img.shields.io/badge/status-v0.1.0-blueviolet)

![Keepstack 入库素材并执行语义检索的简短录屏。](docs/screenshots/demo.gif)

</div>

Keepstack 用「国家档案馆希望的方式」管理图像、视频、音频和文档，又用「现代产品的方式」把它们检索出来。它占据的是当前没有任何开源工具填补的空隙：遗产保护类系统有深厚的元数据标准，但界面古老、完全没有 AI；而做得漂亮的 AI 图库则完全没有档案标准。Keepstack 两者兼备，并且一条命令就能装完。

## 从这里开始

按你的目的选一条路，不必通读全部。

- **我只想把它跑起来。** 跳到下面的 [快速开始](#快速开始)。
- **我想看设计思路。** [DESIGN.md](DESIGN.md) 讲市场、空隙，以及 Keepstack 背后的各项决策。
- **我想读懂代码。** [ARCHITECTURE.md](ARCHITECTURE.md) 里有可直接在 GitHub 上渲染的图。
- **我是这个领域的新手。** 先看 [DAM-101 入门](docs/DAM-101.md)。

## 三句话说清问题

数字资产管理市场分成两个从未交集的阵营。标准丰富的档案类工具（DSpace、Archivematica、Preservica）有深厚的元数据与保存能力，但安装困难、界面陈旧、没有 AI；而现代 AI 图库（Immich、PhotoPrism）有出色的检索与体验，却没有 Dublin Core、没有 OAI-PMH、也没有 IIIF。Keepstack 就建在那个空集上：档案标准 + 现代本地 AI + 干净界面，免费、可自托管、一条命令启动。

前 20 个系统的完整调研见 [RESEARCH.md](RESEARCH.md)，逐项能力对照矩阵（按源码打分、并做过夸大表述复核）见 [COMPARISON.md](COMPARISON.md)。

## 能做什么

<table>
<tr><td valign="top" width="50%">

**入库与存储**
- 图像、视频、音频、文档支持拖拽批量上传
- 内容寻址存储：相同文件只存一份
- SHA-256 完整性校验，可验证数据未被篡改
- 每个素材保留完整版本历史

**元数据与标准**
- 上传时抽取 EXIF、IPTC、XMP
- 每个素材都有 Dublin Core 映射
- 替代文本（alt-text）作为一等字段，可由 AI 建议
- 版权、许可、署名、保管期限字段

</td><td valign="top" width="50%">

**检索与发现**
- 全文检索（SQLite FTS5）、分面筛选、语义检索
- 基于向量的「相似素材」
- 装了 Tesseract 后，图片内的文字也可被检索
- 层级化集合

**治理与共享**
- 四级角色，每次变更都写审计日志
- 有期限、限次下载的公开分享链接
- 一键全库完整性校验

**开放端点（不锁定数据）**
- OAI-PMH 2.0 收割、IIIF Image API
- 所有资源都有干净的 REST API

</td></tr>
</table>

## 快速开始

Keepstack 需要 Python 3.10 或更高版本。其余部分（认证、令牌、标准端点）全部基于标准库，所以运行时依赖只有四个包。

```bash
git clone https://github.com/exekyute/keepstack.git
cd keepstack
python -m pip install -r requirements.txt
python -m keepstack seed      # 可选：生成一份合成的演示目录
python -m keepstack           # 在 http://localhost:8000 启动服务
```

然后打开 http://localhost:8000，用 **admin** / **admin** 登录。更想用容器？`docker compose up` 效果相同。

> Windows 提示：如果 `8000` 端口启动报 `WSAEACCES 10013`，说明该端口落在 Windows 的保留端口段（Hyper-V / WinNAT 预留），并非被进程占用。用 `netsh interface ipv4 show excludedportrange protocol=tcp` 查看保留段，改用 `KEEPSTACK_PORT=8080` 即可。

## 截图

| 素材详情 | 语义检索 | 概览看板 |
|---|---|---|
| ![素材详情页，展示已抽取的元数据与 Dublin Core 字段。](docs/screenshots/04-asset-detail.png) | ![按向量相似度排序的语义检索结果。](docs/screenshots/03-semantic-search.png) | ![带目录统计与近期活动的概览看板。](docs/screenshots/05-dashboard.png) |

<details>
<summary><b>开放标准与端点</b></summary>

每个素材都能通过开放、可互操作的标准访问，因此你的目录是可被发现的，数据不会被锁死。

| 端点 | 标准 |
|----------|----------|
| `GET /oai` | OAI-PMH 2.0 元数据收割（oai_dc） |
| `GET /iiif/3/{uuid}/info.json` | IIIF Image API 3.0 |
| `GET /api/assets/{uuid}`（含 `dublin_core`） | Dublin Core |
| `GET /api/...` | 覆盖全部资源的完整 REST API |

</details>

<details>
<summary><b>配置项</b></summary>

所有配置都通过环境变量注入，并带有安全的本地默认值。

| 变量 | 默认值 | 用途 |
|----------|---------|---------|
| `KEEPSTACK_DATA_DIR` | `data` | SQLite 数据库与 blob 的存放位置 |
| `KEEPSTACK_SECRET_KEY` | 自动生成 | 令牌签名密钥（生产环境必须显式设置） |
| `KEEPSTACK_ADMIN_USER` / `KEEPSTACK_ADMIN_PASSWORD` | `admin` / `admin` | 初始化管理员，仅在首次建库时创建 |
| `KEEPSTACK_PORT` | `8000` | HTTP 端口 |
| `KEEPSTACK_TRUSTED_PROXIES` | 未设置 | 逗号分隔的代理 IP / CIDR，其 `X-Forwarded-For` 才被信任 |
| `KEEPSTACK_OCR_ENABLED` | `true` | 装有 Tesseract 时对图片做 OCR |
| `KEEPSTACK_AI_ENABLED` | `false` | 开启由外部服务商支持的 AI |
| `GROQ_API_KEY` | 未设置 | 可选：视觉打标 / 图像描述 / 替代文本 |
| `COHERE_API_KEY` | 未设置 | 可选：质量更高的语义向量 |

AI 分三档，每一档都是可选的：

1. **零配置。** 确定性的本地兜底（词法向量、颜色与方向类标签）。无需安装任何东西，离线可用。
2. **本地模型（推荐）。** `pip install onnxruntime`，然后 `python -m keepstack reindex`。Keepstack 会下载一个小的量化 CLIP 模型（约 150 MB，缓存在数据目录）并在本机运行：可对图像内容做真正的语义检索、视觉「相似素材」以及零样本自动打标，不需要 API key，也不调用云端。
3. **云端密钥。** 加上 `GROQ_API_KEY`（视觉描述与替代文本）或 `COHERE_API_KEY`（文本向量）以获得服务商级别的质量。

设计取舍见 [ADR-0004](docs/decisions/ADR-0004-optional-offline-ai.md)。

</details>

<details>
<summary><b>角色权限</b></summary>

| 角色 | 可做的事 |
|------|--------|
| **viewer** | 浏览、检索、查看、下载 |
| **contributor** | 追加：上传、编辑元数据、打标签、创建集合与分享链接 |
| **editor** | 追加：删除素材、管理版本 |
| **admin** | 追加：用户管理、审计日志、自定义字段、完整性校验 |

种子脚本还会创建 `curator`（editor）、`contributor`、`viewer` 三个演示账号，密码为 `demo1234`。

</details>

## 测试

```bash
cd keepstack
python -m pip install pytest
python -m pytest -q
```

测试覆盖入库流水线、内容去重、全文与语义检索、损坏检测的完整性校验，以及 Dublin Core / OAI-PMH 输出。

## 已知短板

Keepstack 是 v0.1.0，并且它对「自己还没做到的部分」说得很清楚。完整的对照见 [COMPARISON.md](COMPARISON.md)，这里只列要点：

- **最小安装是启发式的。** 真正的语义检索、视觉「相似素材」和自动打标需要一个可选的本地模型：`pip install onnxruntime` 后执行 `python -m keepstack reindex`，会下载一个小的本机 CLIP 模型，无需 API key。在此之前，零配置档位退回词法向量与颜色标签。
- **保存能力只做到完整性校验，没做到格式迁移。** SHA-256 完整性可验证数据并发现损坏，但 OAIS 式的主动格式迁移还在[路线图](ROADMAP.md)上，尚未交付。
- **还没有公开的 VPAT，也还没有 SSO。** 替代文本已是一等字段，但 Section 508 / WCAG 合规报告与 SAML/OIDC 登录属于计划中，而非已完成。

## 文档地图

| 文档 | 是什么 |
|----------|------------|
| [DESIGN.md](DESIGN.md) | 叙述性文档：市场、空隙、决策、结果、以及诚实的自我评估 |
| [RESEARCH.md](RESEARCH.md) | 前 20 名系统的市场调研，聚焦政府场景，带引用 |
| [COMPARISON.md](COMPARISON.md) | 与七个主流系统的逐项能力对照矩阵 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 代码如何拼装在一起，附图 |
| [docs/DAM-101.md](docs/DAM-101.md) | DAM 概念与标准入门 |
| [docs/decisions/](docs/decisions/) | 架构决策记录（ADR） |
| [DEVLOG.md](DEVLOG.md) | 按发生顺序记录的开发笔记 |
| [ROADMAP.md](ROADMAP.md) | 已交付 vs 计划中 |
| [CONTRIBUTING.md](CONTRIBUTING.md) / [SECURITY.md](SECURITY.md) | 给开发者看的 |

## 许可证

MIT。Copyright (c) 2026 Kevin Yu（[github.com/exekyute](https://github.com/exekyute)）。
详见 [LICENSE](LICENSE)。
