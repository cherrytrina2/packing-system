from __future__ import annotations

import re
from copy import copy
from io import BytesIO
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.schemas.domain import CargoItemCreate

COLORS = ["#2563eb", "#16a34a", "#dc2626", "#ca8a04", "#9333ea", "#0891b2", "#ea580c", "#4f46e5"]
PACKING_PLAN_TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "packing_plan_template.xlsx"

FIELD_ALIASES = {
    "sku": ["sku", "箱号", "木箱号", "crate", "case", "carton"],
    "name": ["名称", "品名", "货物名称", "description", "name", "cargo"],
    "length": ["长", "length", "l", "l(mm)"],
    "width": ["宽", "width", "w", "w(mm)"],
    "height": ["高", "height", "h", "h(mm)"],
    "weight": ["重量", "毛重", "weight", "gw", "gross"],
    "quantity": ["数量", "qty", "quantity"],
    "can_rotate": ["可旋转", "rotate", "rotation"],
    "stackable": ["可堆叠", "stackable", "stack"],
    "priority": ["优先级", "priority"],
}


def parse_excel(path: Path) -> tuple[list[CargoItemCreate], list[str], list[str]]:
    legacy_items, legacy_errors = parse_legacy_packing_template(path)
    if legacy_items:
        return legacy_items, legacy_errors, ["legacy-template:E/F/G/H"]

    df = pd.read_excel(path)
    df = df.dropna(how="all")
    mapping = detect_mapping(list(df.columns))
    errors: list[str] = []
    required = ["sku", "length", "width", "height", "weight", "quantity"]
    for field in required:
        if field not in mapping:
            errors.append(f"缺少必要字段: {field}")
    if errors:
        return [], errors, [str(c) for c in df.columns]

    items: list[CargoItemCreate] = []
    for idx, row in df.iterrows():
        line = idx + 2
        try:
            sku = str(row[mapping["sku"]]).strip()
            if not sku or sku.lower() == "nan":
                errors.append(f"第 {line} 行 SKU 为空")
                continue
            items.append(
                CargoItemCreate(
                    sku=sku,
                    name=str(row[mapping["name"]]).strip() if "name" in mapping and pd.notna(row[mapping["name"]]) else sku,
                    length=float(row[mapping["length"]]),
                    width=float(row[mapping["width"]]),
                    height=float(row[mapping["height"]]),
                    weight=float(row[mapping["weight"]]),
                    quantity=max(1, int(float(row[mapping["quantity"]]))),
                    can_rotate=_bool_value(row[mapping["can_rotate"]]) if "can_rotate" in mapping else True,
                    stackable=_bool_value(row[mapping["stackable"]]) if "stackable" in mapping else True,
                    priority=int(float(row[mapping["priority"]])) if "priority" in mapping and pd.notna(row[mapping["priority"]]) else 1,
                    color=COLORS[len(items) % len(COLORS)],
                )
            )
        except Exception as exc:
            errors.append(f"第 {line} 行解析失败: {exc}")
    return items, errors, [str(c) for c in df.columns]


def parse_legacy_packing_template(path: Path) -> tuple[list[CargoItemCreate], list[str]]:
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    header_text = " ".join(str(ws.cell(r, c).value or "") for r in range(1, 6) for c in range(1, min(ws.max_column, 12) + 1))
    looks_like_legacy = "Car Info" in header_text or "包装后尺寸" in header_text or (ws.cell(5, 5).value == "L" and ws.cell(5, 6).value == "W")
    if not looks_like_legacy:
        return [], []

    items: list[CargoItemCreate] = []
    errors: list[str] = []
    empty_streak = 0
    for row in range(6, ws.max_row + 1):
        length = _to_float(ws.cell(row, 5).value)
        width = _to_float(ws.cell(row, 6).value)
        height = _to_float(ws.cell(row, 7).value)
        weight = _to_float(ws.cell(row, 8).value)
        if length is None and width is None and height is None and weight is None:
            empty_streak += 1
            if empty_streak >= 20:
                break
            continue
        empty_streak = 0
        if not all(v is not None and v > 0 for v in [length, width, height]):
            errors.append(f"第 {row} 行尺寸不完整，已跳过")
            continue
        sku = _clean(ws.cell(row, 2).value) or f"ROW{row}"
        name = _clean(ws.cell(row, 3).value) or sku
        qty = _qty_value(ws.cell(row, 4).value)
        items.append(
            CargoItemCreate(
                sku=str(sku),
                name=str(name),
                length=float(length),
                width=float(width),
                height=float(height),
                weight=float(weight or 0),
                quantity=qty,
                can_rotate=True,
                stackable=True,
                priority=_legacy_priority(float(weight or 0), float(length), float(width), float(height)),
                color=COLORS[len(items) % len(COLORS)],
            )
        )
    return items, errors


def build_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "装箱方案模板"
    ws.merge_cells("A1:X1")
    ws["A1"] = "装箱方案"
    ws["A2"] = "起运编号"
    ws["D2"] = "Shipper"
    ws["F2"] = "起运港"
    ws["H2"] = "所用箱型"
    ws["A3"] = "FCA时间"
    ws["D3"] = "MOVE IN时间"
    ws["F3"] = "结算方量"
    ws["H3"] = "船司结算方量"
    ws.merge_cells("E4:I4")
    ws["E4"] = "包装后尺寸"
    headers = {
        1: "序号",
        2: "木箱号（部分发货人没有）",
        3: "货物名称",
        4: "数量",
        5: "L",
        6: "W",
        7: "H",
        8: "毛重",
        9: "体积",
        10: "Car Info.",
        11: "Car Info.",
        12: "备注",
        13: "做箱数据(港口装箱使用）",
        18: "装箱尺寸",
    }
    for col, title in headers.items():
        ws.cell(4 if col in {1, 2, 3, 4, 10, 11, 12, 13, 18} else 5, col).value = title
    for col in range(1, 25):
        ws.cell(4, col).font = Font(bold=True, color="FFFFFF")
        ws.cell(4, col).fill = PatternFill("solid", fgColor="1F4E78")
        ws.cell(4, col).alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[ws.cell(4, col).column_letter].width = 16
    rows = [
        [1, "SKU001", "示例木箱A", "1pc", 600, 400, 350, 18, "=E6*F6*G6/1000000000"],
        [2, "SKU002", "示例木箱B", "1pc", 720, 180, 520, 12, "=E7*F7*G7/1000000000"],
        [3, "SKU003", "示例木箱C", "1pc", 900, 600, 500, 48, "=E8*F8*G8/1000000000"],
    ]
    for row in rows:
        ws.append(row)
    _apply_legacy_style(ws, 1, 24, 1, 8)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_plan_workbook(plan, export_path: Path, container_configs=None) -> Path:
    if PACKING_PLAN_TEMPLATE.exists():
        wb = load_workbook(PACKING_PLAN_TEMPLATE)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "装箱方案模板"
        ws.merge_cells("A1:X1")
        ws["A1"] = "装箱方案"
        ws["H2"] = "所用箱型"
        ws["F3"] = "BOE结算方量"
        ws["G3"] = "=SUM(I6:I505)"
        ws["H3"] = "船司结算方量"
        ws["I3"] = "=SUM(V6:V505)"
        ws["K3"] = "=G3-I3"
        ws["M3"] = "=SUM(U6:U1005)"
        ws.merge_cells("E4:I4")
        ws["E4"] = "包装后尺寸"

    ws = wb.worksheets[0]
    _clear_output_merges(ws)
    data_start = 6
    end_col = max(24, ws.max_column)
    row_style = [_cell_style(ws.cell(row=data_start, column=col)) for col in range(1, end_col + 1)]
    row_height = ws.row_dimensions[data_start].height
    row_count = max(1, len(plan.placements))
    clear_until = max(ws.max_row, data_start + row_count + 10)

    for row in range(data_start, clear_until + 1):
        ws.row_dimensions[row].height = row_height
        for col in range(1, end_col + 1):
            cell = ws.cell(row=row, column=col)
            if not isinstance(cell, MergedCell):
                cell.value = None
                _apply_cell_style(cell, row_style[col - 1])

    loads = plan.meta.get("loads", []) or [
        {
            "key": f"{plan.container.code}-1",
            "code": plan.container.code,
            "length": plan.container.length,
            "width": plan.container.width,
            "height": plan.container.height,
            "maxWeight": plan.container.max_weight,
        }
    ]
    ws["I2"] = " + ".join(load.get("key", plan.container.code) for load in loads)

    item_by_id = {item.id: item for item in plan.cargo_items}
    item_by_sku = {item.sku: item for item in plan.cargo_items}
    configs = _container_config_map(plan, container_configs)
    load_order = {load.get("key"): index for index, load in enumerate(loads)}
    grouped: dict[str, list] = {}
    for placement in sorted(plan.placements, key=lambda item: item.step):
        load_key = _load_key_from_notes(placement.notes) or f"{plan.container.code}-1"
        grouped.setdefault(load_key, []).append(placement)

    current_row = data_start
    sequence = 0
    for load_key, placements in sorted(grouped.items(), key=lambda item: load_order.get(item[0], 9999)):
        sequence += 1
        first_row = current_row
        code = load_key.split("-", 1)[0] if load_key else plan.container.code
        remark = _load_template_remark(load_key, placements, item_by_id, item_by_sku, configs.get(code))
        for placement in placements:
            cargo = item_by_id.get(placement.cargo_item_id) or item_by_sku.get(placement.sku)
            length = float(getattr(cargo, "length", placement.width))
            width = float(getattr(cargo, "width", placement.depth))
            height = float(getattr(cargo, "height", placement.height))
            weight = float(getattr(cargo, "weight", placement.weight))
            name = str(getattr(cargo, "name", "") or placement.notes.split("|")[0].strip() or placement.sku)
            sku = str(getattr(cargo, "sku", placement.sku))

            ws.cell(current_row, 1, current_row - data_start + 1)
            ws.cell(current_row, 2, sku)
            ws.cell(current_row, 3, name)
            ws.cell(current_row, 4, "1pc")
            ws.cell(current_row, 5, length)
            ws.cell(current_row, 6, width)
            ws.cell(current_row, 7, height)
            ws.cell(current_row, 8, weight)
            ws.cell(current_row, 9, f"=E{current_row}*F{current_row}*G{current_row}/1000000000")
            ws.cell(current_row, 10, code)
            ws.cell(current_row, 11, load_key)
            ws.cell(current_row, 12, remark if current_row == first_row else None)
            ws.cell(current_row, 24, f"=MAX($X$5:X{current_row - 1})+1" if current_row == first_row else f"=X{first_row}")
            current_row += 1

        _write_template_formulas(ws, first_row)
        last_row = current_row - 1
        if last_row > first_row:
            for col in [10, 11, 12, *range(13, 24)]:
                ws.merge_cells(start_row=first_row, start_column=col, end_row=last_row, end_column=col)

    _apply_legacy_style(ws, 1, 24, 1, max(6, current_row - 1))
    export_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(export_path)
    return export_path


def _cell_style(cell) -> dict:
    return {
        "style": copy(cell._style),
        "number_format": cell.number_format,
        "alignment": copy(cell.alignment),
        "font": copy(cell.font),
        "fill": copy(cell.fill),
        "border": copy(cell.border),
    }


def _apply_cell_style(cell, style: dict) -> None:
    cell._style = copy(style["style"])
    cell.number_format = style["number_format"]
    cell.alignment = copy(style["alignment"])
    cell.font = copy(style["font"])
    cell.fill = copy(style["fill"])
    cell.border = copy(style["border"])


def _container_config_map(plan, container_configs) -> dict[str, object]:
    configs = {getattr(plan.container, "code", ""): plan.container}
    for container in container_configs or []:
        configs[getattr(container, "code", "")] = container
    return configs


def _load_template_remark(load_key: str, placements: list, item_by_id: dict, item_by_sku: dict, container) -> str:
    if container is None:
        return ""
    dimensions = []
    total_weight = 0.0
    for placement in placements:
        cargo = item_by_id.get(placement.cargo_item_id) or item_by_sku.get(placement.sku)
        length = float(getattr(cargo, "length", placement.width))
        width = float(getattr(cargo, "width", placement.depth))
        height = float(getattr(cargo, "height", placement.height))
        weight = float(getattr(cargo, "weight", placement.weight))
        dimensions.append((length, width, height))
        total_weight += weight
    max_length = max((item[0] for item in dimensions), default=0)
    max_width = max((item[1] for item in dimensions), default=0)
    max_height = max((item[2] for item in dimensions), default=0)
    remarks: list[str] = []
    checks = [
        (max_length, getattr(container, "length", 0), getattr(container, "limit_length_remark", "")),
        (max_width, getattr(container, "width", 0), getattr(container, "limit_width_remark", "")),
        (max_height, getattr(container, "height", 0), getattr(container, "limit_height_remark", "")),
        (total_weight, getattr(container, "max_weight", 0), ""),
    ]
    for actual, limit, remark in checks:
        if remark and limit and actual > float(limit):
            remarks.append(str(remark))
    if getattr(container, "remark", ""):
        remarks.append(str(container.remark))
    return "\n".join(dict.fromkeys(item for item in remarks if item))


def export_plan_on_source_template(plan, source_path: Path, export_path: Path) -> Path:
    wb = load_workbook(source_path)
    ws = wb.active
    assignments = _assignments_from_plan(plan)
    if not assignments:
        export_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(export_path)
        return export_path

    _clear_output_merges(ws)
    data_start = 6
    end_col = max(24, ws.max_column)
    source_rows = [
        row
        for row in range(data_start, ws.max_row + 1)
        if any(ws.cell(row=row, column=col).value not in (None, "") for col in range(1, 10))
    ]
    values = {row: [_safe_cell_value(ws.cell(row=row, column=col)) for col in range(1, 13)] for row in source_rows}
    styles = {
        row: [copy(ws.cell(row=row, column=col)._style) if not isinstance(ws.cell(row=row, column=col), MergedCell) else None for col in range(1, 25)]
        for row in source_rows
    }
    fallback_styles = [copy(ws.cell(row=data_start, column=col)._style) if not isinstance(ws.cell(row=data_start, column=col), MergedCell) else None for col in range(1, 25)]

    ordered_groups = _ordered_assignment_groups(plan, assignments)
    ordered_rows = [row for _, rows in ordered_groups for row in rows]
    final_rows = ordered_rows + [row for row in source_rows if row not in set(ordered_rows)]

    for row in range(data_start, max(ws.max_row, data_start + len(final_rows) + 10) + 1):
        for col in range(1, end_col + 1):
            if not isinstance(ws.cell(row=row, column=col), MergedCell):
                ws.cell(row=row, column=col).value = None

    old_to_new: dict[int, int] = {}
    for idx, old_row in enumerate(final_rows):
        new_row = data_start + idx
        old_to_new[old_row] = new_row
        row_values = values.get(old_row, [])
        row_styles = styles.get(old_row, fallback_styles)
        for col in range(1, 25):
            cell = ws.cell(row=new_row, column=col)
            if row_styles[col - 1] is not None:
                cell._style = copy(row_styles[col - 1])
        for col, value in enumerate(row_values, start=1):
            ws.cell(row=new_row, column=col, value=value)

    seq_by_load: dict[str, int] = {}
    current_seq = 0
    assigned_new_rows: list[int] = []
    for load_key, rows in ordered_groups:
        current_seq += 1
        seq_by_load[load_key] = current_seq
        code = load_key.split("-", 1)[0]
        mapped_rows = [old_to_new[row] for row in rows if row in old_to_new]
        for row in mapped_rows:
            ws.cell(row=row, column=10, value=code)
            ws.cell(row=row, column=11, value=load_key)
            ws.cell(row=row, column=24, value=current_seq)
            _write_template_formulas(ws, row)
            assigned_new_rows.append(row)
        if len(mapped_rows) > 1 and _is_contiguous(mapped_rows):
            ws.merge_cells(start_row=mapped_rows[0], start_column=10, end_row=mapped_rows[-1], end_column=10)
            ws.merge_cells(start_row=mapped_rows[0], start_column=11, end_row=mapped_rows[-1], end_column=11)
            for col in range(13, 24):
                ws.merge_cells(start_row=mapped_rows[0], start_column=col, end_row=mapped_rows[-1], end_column=col)

    for row in range(data_start, data_start + len(final_rows)):
        for col in range(1, 25):
            cell = ws.cell(row=row, column=col)
            if isinstance(cell, MergedCell):
                continue
            if fallback_styles[col - 1] is not None and col >= 10:
                cell._style = copy(fallback_styles[col - 1])
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    export_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(export_path)
    return export_path


def _safe_cell_value(cell):
    if isinstance(cell, MergedCell):
        return None
    return cell.value


def _clear_output_merges(ws) -> None:
    for merged_range in list(ws.merged_cells.ranges):
        if merged_range.min_row >= 6 and merged_range.min_col <= 24:
            ws.unmerge_cells(str(merged_range))


def _assignments_from_plan(plan) -> dict[int, str]:
    assignments: dict[int, str] = {}
    for placement in plan.placements:
        row = _source_row_from_sku(placement.sku)
        load_key = _load_key_from_notes(placement.notes)
        if row is not None and load_key:
            assignments[row] = load_key
    return assignments


def _source_row_from_sku(sku: str) -> int | None:
    match = re.fullmatch(r"ROW(\d+)", str(sku).strip(), flags=re.IGNORECASE)
    return int(match.group(1)) if match else None


def _ordered_assignment_groups(plan, assignments: dict[int, str]) -> list[tuple[str, list[int]]]:
    grouped: dict[str, list[int]] = {}
    for row, load_key in assignments.items():
        grouped.setdefault(load_key, []).append(row)
    load_order = {load.get("key"): index for index, load in enumerate(plan.meta.get("loads", []))}
    return [
        (key, sorted(rows))
        for key, rows in sorted(grouped.items(), key=lambda item: (load_order.get(item[0], 9999), min(item[1])))
    ]


def _is_contiguous(rows: list[int]) -> bool:
    return all(b - a == 1 for a, b in zip(rows, rows[1:]))


def _write_template_formulas(ws, row: int) -> None:
    ws.cell(row=row, column=13, value=f"=SUMIF($X$6:$X$1000,X{row},$E$6:$E$1000)")
    ws.cell(row=row, column=14, value=f"=MAXIFS($F$6:$F$1000,$X$6:$X$1000,X{row})")
    ws.cell(row=row, column=15, value=f"=MAXIFS($G$6:$G$1000,$X$6:$X$1000,X{row})")
    ws.cell(row=row, column=16, value=f"=SUMIF($X$6:$X$1000,X{row},$I$6:$I$1000)")
    ws.cell(row=row, column=17, value=f"=SUMIF($X$6:$X$1000,X{row},$H$6:$H$1000)")
    ws.cell(
        row=row,
        column=18,
        value=(
            f'=IF(J{row}="40FR",11300,'
            f'IF(J{row}="20FR",5500,'
            f'IF(J{row}="40GP",11500,'
            f'IF(J{row}="40HQ",11500,'
            f'IF(J{row}="20GP",5850,'
            f'IF(OR(J{row}="710板",J{row}="710定制板"),6800,'
            f'IF(OR(J{row}="880板",J{row}="880定制板"),8200,0)))))))'
        ),
    )
    ws.cell(
        row=row,
        column=19,
        value=(
            f'=IF(OR(J{row}="40GP",J{row}="40HQ",J{row}="20GP"),2438,'
            f'IF(OR(J{row}="40FR",J{row}="20FR"),MAX(2374,MAXIFS($F$6:$F$1000,$X$6:$X$1000,X{row})),'
            f'IF(OR(J{row}="710板",J{row}="710定制板",J{row}="880板",J{row}="880定制板"),MAX(5800,MAXIFS($F$6:$F$1000,$X$6:$X$1000,X{row})),'
            f'MAXIFS($F$6:$F$1000,$X$6:$X$1000,X{row}))))'
        ),
    )
    ws.cell(
        row=row,
        column=20,
        value=(
            f'=IF(J{row}="40FR",MAX(MAXIFS($G$6:$G$1000,$X$6:$X$1000,X{row})+648,1900),'
            f'IF(J{row}="20FR",MAX(MAXIFS($G$6:$G$1000,$X$6:$X$1000,X{row})+350,1900),'
            f'IF(OR(J{row}="710板",J{row}="710定制板",J{row}="880板",J{row}="880定制板"),MAX(MAXIFS($G$6:$G$1000,$X$6:$X$1000,X{row})+400,1900),'
            f'IF(J{row}="40GP",2896,IF(J{row}="40HQ",2896,IF(J{row}="20GP",2591,0))))))'
        ),
    )
    ws.cell(row=row, column=21, value=f"=R{row}*S{row}/1000000")
    ws.cell(row=row, column=22, value=f"=R{row}*S{row}*T{row}/1000000000")
    ws.cell(
        row=row,
        column=23,
        value=(
            f'=IF(J{row}="40FR",SUMIF($X$6:$X$1005,X{row},$H$6:$H$1005)+5100,'
            f'IF(J{row}="20FR",SUMIF($X$6:$X$1005,X{row},$H$6:$H$1005)+2800,'
            f'IF(J{row}="40GP",SUMIF($X$6:$X$1005,X{row},$H$6:$H$1005)+4000,'
            f'IF(J{row}="40HQ",SUMIF($X$6:$X$1005,X{row},$H$6:$H$1005)+3700,'
            f'IF(J{row}="20GP",SUMIF($X$6:$X$1005,X{row},$H$6:$H$1005)+2330,'
            f'IF(OR(J{row}="710板",J{row}="710定制板"),SUMIF($X$6:$X$1005,X{row},$H$6:$H$1005)+0,'
            f'IF(OR(J{row}="880板",J{row}="880定制板"),SUMIF($X$6:$X$1005,X{row},$H$6:$H$1005)+0,0)))))))'
        ),
    )


def detect_mapping(columns: list[object]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    normalized = {norm(col): str(col) for col in columns}
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            key = norm(alias)
            if key in normalized:
                mapping[field] = normalized[key]
                break
        if field not in mapping:
            for col_key, original in normalized.items():
                if any(norm(alias) in col_key for alias in aliases if len(norm(alias)) >= 2):
                    mapping[field] = original
                    break
    return mapping


def norm(value: object) -> str:
    return str(value or "").strip().lower().replace(" ", "").replace("_", "").replace("-", "").replace("/", "")


def _to_float(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d+(?:\.\d+)?", str(value).replace(",", ""))
    return float(match.group(0)) if match else None


def _qty_value(value) -> int:
    parsed = _to_float(value)
    return max(1, int(parsed or 1))


def _clean(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _bool_value(value) -> bool:
    return str(value).strip().upper() not in {"N", "NO", "FALSE", "0", "否", "不可"}


def _legacy_priority(weight: float, length: float, width: float, height: float) -> int:
    if weight >= 12000 or max(length, width, height) >= 4000:
        return 9
    if weight >= 5000:
        return 7
    return 3


def _load_key_from_notes(notes: str) -> str:
    marker = "load="
    return notes.split(marker, 1)[1].strip() if marker in notes else ""


def _apply_legacy_style(ws, start_col: int, end_col: int, start_row: int, end_row: int) -> None:
    border = Border(left=Side(style="thin"), right=Side(style="thin"), top=Side(style="thin"), bottom=Side(style="thin"))
    for row in range(start_row, end_row + 1):
        for col in range(start_col, end_col + 1):
            cell = ws.cell(row, col)
            if isinstance(cell, MergedCell):
                continue
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
            if row in {1, 4, 5}:
                cell.font = Font(bold=True)
