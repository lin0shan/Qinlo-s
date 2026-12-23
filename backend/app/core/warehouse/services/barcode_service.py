"""条码规则、标签生成与扫码解析服务。

标签采用 Code39 编码，内容只含物料编码，避免供应商看到价格与数量。
扫码枪按键盘输入处理；摄像头识别由前端能力探测后写入同一扫码输入框。
"""
import re

from sqlalchemy.orm import Session

from app.core.inventory.models.material import Material
from app.core.inventory.services.code_service import validate_material_code
from app.core.warehouse.models.barcode import BarcodeRule
from app.core.warehouse.schemas import BarcodeRuleCreate, BarcodeRuleUpdate

CODE39_PATTERNS: dict[str, str] = {
    "0": "nnnwwnwnn", "1": "wnnwnnnnw", "2": "nnwwnnnnw", "3": "wnwwnnnnn",
    "4": "nnnwwnnnw", "5": "wnnwwnnnn", "6": "nnwwwnnnn", "7": "nnnwnnwnw",
    "8": "wnnwnnwnn", "9": "nnwwnnwnn", "A": "wnnnnwnnw", "B": "nnwnnwnnw",
    "C": "wnwnnwnnn", "D": "nnnnwwnnw", "E": "wnnnwwnnn", "F": "nnwnwwnnn",
    "G": "nnnnnwwnw", "H": "wnnnnwwnn", "I": "nnwnnwwnn", "J": "nnnnwwwnn",
    "K": "wnnnnnnww", "L": "nnwnnnnww", "M": "wnwnnnnwn", "N": "nnnnwnnww",
    "O": "wnnnwnnwn", "P": "nnwnwnnwn", "Q": "nnnnnnwww", "R": "wnnnnnwwn",
    "S": "nnwnnnwwn", "T": "nnnnwnwwn", "U": "wwnnnnnnw", "V": "nwwnnnnnw",
    "W": "wwwnnnnnn", "X": "nwnnwnnnw", "Y": "wwnnwnnnn", "Z": "nwwnwnnnn",
    "-": "nwnnnnwnw", ".": "wwnnnnwnn", " ": "nwwnnnwnn", "$": "nwnwnwnnn",
    "/": "nwnwnnnwn", "+": "nwnnnwnwn", "%": "nnnwnwnwn", "*": "nwnnwnwnn",
}

LOCATION_PATTERN = re.compile(r"^[A-Z]-\d{2}-\d{2}-\d{2}$")
ORDER_PATTERN = re.compile(r"^PO\d{11}$")
GRN_PATTERN = re.compile(r"^GRN\d{11}$")


def list_rules(db: Session) -> list[dict]:
    """条码规则列表"""
    return [
        {
            "id": r.id,
            "code": r.code,
            "prefix": r.prefix,
            "length": r.length,
            "check_digit": r.check_digit,
            "enabled": r.enabled,
        }
        for r in db.query(BarcodeRule).order_by(BarcodeRule.id).all()
    ]


def create_rule(db: Session, data: BarcodeRuleCreate) -> BarcodeRule:
    """新建条码规则"""
    if db.query(BarcodeRule).filter(BarcodeRule.code == data.code).first():
        raise ValueError("条码规则编码已存在")
    rule = BarcodeRule(**data.model_dump(), enabled=1)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def update_rule(db: Session, rule_id: int, data: BarcodeRuleUpdate) -> BarcodeRule | None:
    """编辑条码规则"""
    rule = db.query(BarcodeRule).filter(BarcodeRule.id == rule_id).first()
    if not rule:
        return None
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(rule, key, value)
    db.commit()
    db.refresh(rule)
    return rule


def _code39_svg(content: str) -> str:
    """生成 Code39 SVG 条码"""
    width_per_module = 2
    height = 60
    x = 20
    bars = []
    for char in f"*{content.upper()}*":
        pattern = CODE39_PATTERNS[char]
        for index, flag in enumerate(pattern):
            width = (3 if flag == "w" else 1) * width_per_module
            if index % 2 == 0:
                bars.append(
                    f'<rect x="{x}" y="5" width="{width}" height="{height}" fill="#000" />'
                )
            x += width
        x += width_per_module
    total_width = x + 20
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_width}" height="90">'
        f'<rect width="100%" height="100%" fill="#fff" />'
        f'{"".join(bars)}'
        f'<text x="20" y="84" font-family="monospace" font-size="14">{content}</text>'
        f'</svg>'
    )


def build_label(db: Session, material_id: int) -> dict:
    """生成物料标签：只包含物料编码与条码图形"""
    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise ValueError("物料不存在")
    content = (material.barcode or material.code).strip()
    if not content.upper().isalnum():
        raise ValueError("条码内容包含 Code39 不支持的字符")
    return {
        "material_id": material.id,
        "material_code": material.code,
        "material_name": material.name,
        "barcode": content,
        "svg": _code39_svg(content),
    }


def identify(db: Session, payload: str) -> dict:
    """识别物料码、库位码、单据码"""
    value = payload.strip().upper()
    if validate_material_code(value):
        material = db.query(Material).filter(Material.code == value).first()
        return {"kind": "物料", "value": value, "material_id": material.id if material else None}
    material = db.query(Material).filter(Material.barcode == value).first()
    if material:
        return {"kind": "物料", "value": value, "material_id": material.id}
    if LOCATION_PATTERN.match(value):
        return {"kind": "库位", "value": value}
    if ORDER_PATTERN.match(value) or GRN_PATTERN.match(value):
        return {"kind": "单据", "value": value}
    return {"kind": "未知", "value": value}
