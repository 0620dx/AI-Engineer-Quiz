"""开放元数据互操作标准。

有了这几个端点，才算“正经的档案/政企级 DAM”，而不是一个花哨的网盘：

  * Dublin Core（oai_dc）—— 描述元数据的通用语
  * OAI-PMH              —— 让聚合器/采集器能镜像整个目录
  * IIIF Image API       —— 标准化、可深度缩放、可互操作的图片地址

全部按规范用标准库实现，不需要额外安装任何东西。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from xml.sax.saxutils import escape

from .audit import now_iso
from .config import config
from .db import get_conn


# ---------------------------------------------------------------------------
# Dublin Core
# ---------------------------------------------------------------------------
def dublin_core(asset: dict) -> dict:
    """把一条素材映射到 Dublin Core 的 15 个元素上。"""
    return {
        "title": asset.get("title") or asset.get("filename"),
        "creator": asset.get("dc_creator") or asset.get("credit"),
        "subject": asset.get("dc_subject"),
        "description": asset.get("description"),
        "publisher": asset.get("dc_publisher"),
        "date": asset.get("dc_date") or asset.get("created_at"),
        "type": asset.get("media_type"),
        "format": asset.get("mime_type"),
        "identifier": asset.get("uuid"),
        "rights": asset.get("rights_statement") or asset.get("license"),
    }


def _dc_xml_body(asset: dict) -> str:
    dc = dublin_core(asset)
    rows = []
    for term, value in dc.items():
        if value:
            rows.append(f"    <dc:{term}>{escape(str(value))}</dc:{term}>")
    inner = "\n".join(rows)
    return (
        '  <oai_dc:dc xmlns:oai_dc="http://www.openarchives.org/OAI/2.0/oai_dc/" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:schemaLocation="http://www.openarchives.org/OAI/2.0/oai_dc/ '
        'http://www.openarchives.org/OAI/2.0/oai_dc.xsd">\n'
        f"{inner}\n  </oai_dc:dc>"
    )


# ---------------------------------------------------------------------------
# OAI-PMH 2.0
# ---------------------------------------------------------------------------
def _oai_header(asset: dict) -> str:
    deleted = ' status="deleted"' if asset.get("status") == "deleted" else ""
    return (
        f'   <header{deleted}>\n'
        f'    <identifier>oai:{_domain()}:{asset["uuid"]}</identifier>\n'
        f'    <datestamp>{_oai_date(asset.get("updated_at"))}</datestamp>\n'
        f'   </header>'
    )


def _domain() -> str:
    return config.base_url.replace("https://", "").replace("http://", "").split("/")[0]


def _oai_date(value: Optional[str]) -> str:
    if not value:
        value = now_iso()
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        dt = datetime.now(timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _envelope(verb_body: str, request_attrs: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:schemaLocation="http://www.openarchives.org/OAI/2.0/ '
        'http://www.openarchives.org/OAI/2.0/OAI-PMH.xsd">\n'
        f' <responseDate>{_oai_date(None)}</responseDate>\n'
        f' <request {request_attrs}>{escape(config.base_url)}/oai</request>\n'
        f'{verb_body}\n'
        '</OAI-PMH>'
    )


def _error(code: str, message: str) -> str:
    return _envelope(f' <error code="{code}">{escape(message)}</error>', 'verb=""')


def oai_response(params: dict) -> tuple[str, int]:
    verb = params.get("verb", "")
    conn = get_conn()

    if verb == "Identify":
        body = (
            " <Identify>\n"
            f"  <repositoryName>{escape(config.repository_name)}</repositoryName>\n"
            f"  <baseURL>{escape(config.base_url)}/oai</baseURL>\n"
            "  <protocolVersion>2.0</protocolVersion>\n"
            f"  <adminEmail>{escape(config.admin_email)}</adminEmail>\n"
            "  <earliestDatestamp>2020-01-01T00:00:00Z</earliestDatestamp>\n"
            "  <deletedRecord>persistent</deletedRecord>\n"
            "  <granularity>YYYY-MM-DDThh:mm:ssZ</granularity>\n"
            " </Identify>"
        )
        return _envelope(body, 'verb="Identify"'), 200

    if verb == "ListMetadataFormats":
        body = (
            " <ListMetadataFormats>\n"
            "  <metadataFormat>\n"
            "   <metadataPrefix>oai_dc</metadataPrefix>\n"
            "   <schema>http://www.openarchives.org/OAI/2.0/oai_dc.xsd</schema>\n"
            "   <metadataNamespace>http://www.openarchives.org/OAI/2.0/oai_dc/</metadataNamespace>\n"
            "  </metadataFormat>\n"
            " </ListMetadataFormats>"
        )
        return _envelope(body, 'verb="ListMetadataFormats"'), 200

    if verb in ("ListRecords", "ListIdentifiers"):
        prefix = params.get("metadataPrefix", "oai_dc")
        if prefix != "oai_dc":
            return _error("cannotDisseminateFormat", "Only oai_dc is supported"), 200
        rows = conn.execute(
            "SELECT * FROM assets WHERE status != 'deleted' ORDER BY id LIMIT 200"
        ).fetchall()
        if not rows:
            return _error("noRecordsMatch", "No records"), 200
        items = []
        for row in rows:
            asset = dict(row)
            if verb == "ListIdentifiers":
                items.append(_oai_header(asset))
            else:
                items.append(
                    f"  <record>\n{_oai_header(asset)}\n   <metadata>\n"
                    f"{_dc_xml_body(asset)}\n   </metadata>\n  </record>"
                )
        wrapper = "ListRecords" if verb == "ListRecords" else "ListIdentifiers"
        body = f" <{wrapper}>\n" + "\n".join(items) + f"\n </{wrapper}>"
        return _envelope(body, f'verb="{verb}" metadataPrefix="oai_dc"'), 200

    if verb == "GetRecord":
        ident = params.get("identifier", "")
        uuid = ident.split(":")[-1]
        row = conn.execute("SELECT * FROM assets WHERE uuid = ?", (uuid,)).fetchone()
        if not row:
            return _error("idDoesNotExist", "Unknown identifier"), 200
        asset = dict(row)
        body = (
            " <GetRecord>\n  <record>\n"
            f"{_oai_header(asset)}\n   <metadata>\n{_dc_xml_body(asset)}\n   </metadata>\n"
            "  </record>\n </GetRecord>"
        )
        return _envelope(body, 'verb="GetRecord" metadataPrefix="oai_dc"'), 200

    return _error("badVerb", "Illegal or missing verb"), 200


# ---------------------------------------------------------------------------
# IIIF Image API 3.0 (info.json)
# ---------------------------------------------------------------------------
def iiif_info(asset: dict) -> dict:
    base = f"{config.base_url}/iiif/3/{asset['uuid']}"
    width = asset.get("width") or 1024
    height = asset.get("height") or 1024
    return {
        "@context": "http://iiif.io/api/image/3/context.json",
        "id": base,
        "type": "ImageService3",
        "protocol": "http://iiif.io/api/image",
        "profile": "level2",
        "width": width,
        "height": height,
        "tiles": [{"width": 512, "scaleFactors": [1, 2, 4, 8, 16]}],
        "sizes": [
            {"width": 256, "height": max(1, round(256 * height / width))},
            {"width": 512, "height": max(1, round(512 * height / width))},
            {"width": 1024, "height": max(1, round(1024 * height / width))},
        ],
        "extraFormats": ["jpg"],
        "extraQualities": ["default"],
    }


# ---------------------------------------------------------------------------
# IIIF Presentation API 3.0 (manifest.json)
# ---------------------------------------------------------------------------
def iiif_manifest(asset: dict) -> dict:
    """包住该素材图片服务的 IIIF Presentation 3.0 Manifest。

    让 Mirador、Universal Viewer 这类查看器能直接打开素材，带上标题与
    描述元数据，背后由 level-2 Image API 提供图像。
    """
    base = f"{config.base_url}/iiif/3/{asset['uuid']}"
    width = asset.get("width") or 1024
    height = asset.get("height") or 1024
    dc = dublin_core(asset)

    label_fields = [
        ("Creator", dc.get("creator")),
        ("Date", dc.get("date")),
        ("Description", dc.get("description")),
        ("Subject", dc.get("subject")),
        ("Publisher", dc.get("publisher")),
        ("Rights", dc.get("rights")),
        ("Format", dc.get("format")),
    ]
    metadata = [
        {"label": {"en": [name]}, "value": {"none": [str(value)]}}
        for name, value in label_fields if value
    ]

    return {
        "@context": "http://iiif.io/api/presentation/3/context.json",
        "id": f"{base}/manifest.json",
        "type": "Manifest",
        "label": {"none": [dc.get("title") or asset.get("filename") or asset["uuid"]]},
        "metadata": metadata,
        "items": [
            {
                "id": f"{base}/canvas/1",
                "type": "Canvas",
                "height": height,
                "width": width,
                "items": [
                    {
                        "id": f"{base}/canvas/1/page/1",
                        "type": "AnnotationPage",
                        "items": [
                            {
                                "id": f"{base}/canvas/1/annotation/1",
                                "type": "Annotation",
                                "motivation": "painting",
                                "body": {
                                    "id": f"{base}/full/max/0/default.jpg",
                                    "type": "Image",
                                    "format": "image/jpeg",
                                    "height": height,
                                    "width": width,
                                    "service": [
                                        {
                                            "id": base,
                                            "type": "ImageService3",
                                            "profile": "level2",
                                        }
                                    ],
                                },
                                "target": f"{base}/canvas/1",
                            }
                        ],
                    }
                ],
            }
        ],
    }
