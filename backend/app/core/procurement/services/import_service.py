"""请购单 Excel 导入解析服务。

负责生成标准模板与解析预览明细，不直接落库；用户确认修改后再走现有创建审批流程。
"""
import re
from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session

from app.core.inventory.models.material import Material

MAX_IMPORT_ROWS = 500

# 模板列与表头别名
COLUMN_ALIASES = {
    "title": ("请购标题", "标题"),
    "needed_date": ("需求日期",),
    "material_code": ("物料编码", "存货编码", "编码"),
    "spec": ("规格", "请购规格"),
    "qty": ("数量", "请购数量"),
    "unit_price": ("参考单价", "单价"),
    "remark": ("备注",),
}
TEMPLATE_HEADERS = ["请购标题", "需求日期", "物料编码", "规格", "数量", "参考单价", "备注"]


def build_template() -> bytes:
    """生成请购单导入 Excel 模板（含两行示例）"""
    wb = Workbook()
    ws = wb.active
    ws.title = "请购单导入"
    ws.append(TEMPLATE_HEADERS)
    ws.append(["示例请购单", "2026-12-30", "RM000001", "按物料默认规格可留空", 10, 0, "导入后可修改规格与数量"])
    ws.append(["", "", "RM000002", "定制规格", 5, 12.5, ""])
    widths = [24, 14, 18, 26, 10, 12, 36]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width
    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def _cell_str(value: object) -> str:
    """单元格转字符串，避免 Excel 数字编码被读成浮点"""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _parse_date(value: object) -> tuple[str | None, str | None]:
    """解析日期单元格，返回 (ISO 日期字符串, 错误信息)"""
    if value is None or _cell_str(value) == "":
        return None, None
    if isinstance(value, datetime):
        return value.date().isoformat(), None
    if isinstance(value, date):
        return value.isoformat(), None
    text = _cell_str(value).replace("/", "-").replace("年", "-").replace("月", "-").replace("日", "")
    match = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None, f"需求日期格式无效：{value}"
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat(), None
    except ValueError:
        return None, f"需求日期无效：{value}"


def _parse_qty(value: object) -> tuple[int, str | None]:
    """解析正整数数量"""
    text = _cell_str(value)
    try:
        number = float(text)
    except ValueError:
        return 0, f"数量不是数字：{text}"
    if number <= 0 or not number.is_integer():
        return 0, f"数量必须为正整数：{text}"
    return int(number), None


def _parse_price(value: object) -> tuple[float, str | None]:
    """解析非负参考单价，空值按 0 处理"""
    text = _cell_str(value)
    if not text:
        return 0.0, None
    try:
        number = float(text)
    except ValueError:
        return 0.0, f"参考单价不是数字：{text}"
    if number < 0:
        return 0.0, "参考单价不能为负数"
    return number, None


def parse_import(db: Session, file_bytes: bytes) -> dict:
    """解析 Excel 并返回可编辑的明细预览与行级错误"""
    try:
        wb = load_workbook(BytesIO(file_bytes), data_only=True, read_only=True)
    except Exception as exc:
        raise ValueError("无法读取 Excel 文件，请确认使用 .xlsx 模板") from exc

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        raise ValueError("导入文件为空")

    # 定位表头行：在前 5 行中查找包含「物料编码」或「存货编码」的行
    header_row_idx = None
    column_map: dict[str, int] = {}
    for idx, row in enumerate(rows[:5]):
        mapped = {}
        for col_idx, cell in enumerate(row):
            text = _cell_str(cell)
            for key, aliases in COLUMN_ALIASES.items():
                if text in aliases and key not in mapped:
                    mapped[key] = col_idx
        if "material_code" in mapped:
            header_row_idx = idx
            column_map = mapped
            break
    if header_row_idx is None:
        raise ValueError("未找到表头，请使用标准模板（需包含「物料编码」列）")

    data_rows = rows[header_row_idx + 1:]
    if len(data_rows) > MAX_IMPORT_ROWS:
        raise ValueError(f"单次最多导入 {MAX_IMPORT_ROWS} 行明细")

    materials = db.query(Material).all()
    by_code = {m.code: m for m in materials}
    by_barcode = {m.barcode: m for m in materials if m.barcode}

    title = ""
    needed_date = None
    items: list[dict] = []
    error_count = 0

    for offset, row in enumerate(data_rows):
        row_no = header_row_idx + offset + 2

        # 跳过整行空白
        if all(_cell_str(v) == "" for v in row):
            continue

        values = {
            key: (row[col_idx] if col_idx is not None and col_idx < len(row) else None)
            for key, col_idx in column_map.items()
        }
        row_title = _cell_str(values.get("title"))
        if row_title and not title:
            title = row_title
        row_date, date_err = _parse_date(values.get("needed_date"))
        if row_date and not needed_date:
            needed_date = row_date

        code = _cell_str(values.get("material_code"))
        material = by_code.get(code) or by_barcode.get(code)
        qty, qty_err = _parse_qty(values.get("qty"))
        unit_price, price_err = _parse_price(values.get("unit_price"))
        spec = _cell_str(values.get("spec"))

        errors = []
        if not code:
            errors.append("物料编码为空")
        elif material is None:
            errors.append(f"未找到物料：{code}")
        if qty_err:
            errors.append(qty_err)
        if price_err:
            errors.append(price_err)
        if date_err:
            errors.append(date_err)

        error_count += 1 if errors else 0
        items.append({
            "row_no": row_no,
            "input_code": code,
            "material_id": material.id if material else 0,
            "material_code": material.code if material else "",
            "material_name": material.name if material else "",
            "spec": spec or (material.spec if material else ""),
            "qty": qty,
            "unit_price": unit_price,
            "needed_date": row_date,
            "remark": _cell_str(values.get("remark")),
            "error": "；".join(errors),
        })

    if not items:
        raise ValueError("未解析到任何明细行")

    return {
        "title": title,
        "needed_date": needed_date,
        "items": items,
        "error_count": error_count,
    }
