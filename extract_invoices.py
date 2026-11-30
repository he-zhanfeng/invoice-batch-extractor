# -*- coding: utf-8 -*-
"""Demo #1 本体：发票批量提取（本地可跑）。

输入：一个文件夹里的 PDF / PNG / JPG 发票（文本层 PDF 直接解析，图片走 OCR）。
处理：按白名单提取 15 个字段 → 跑校验规则（查重、软查重、勾稽、抬头、税率、
      字段缺失、备注指令性文字）→ 异常只标记、不改数、不下财务结论。
输出：Excel 三个 sheet —— 主表 / 异常清单 / 处理小结。

用法：
  python3 extract_invoices.py [样本文件夹] [输出xlsx]
  默认：samples/ -> output/发票提取结果-演示样本.xlsx
依赖：pypdf、openpyxl、Pillow、pytesseract（+ 系统 tesseract，含 chi_sim 中文包）。
口径：演示样本数据；不接税务验真接口，只做格式与勾稽校验。
"""
import os
import re
import sys
import time
from difflib import SequenceMatcher

EXPECTED_BUYER = "大连星野科技有限公司"  # 预设购买方抬头，可按实际项目改

FIELDS = ["发票代码", "发票号码", "开票日期", "购买方名称", "购买方税号(后4位)",
          "销售方名称", "销售方税号(后4位)", "商品/服务名称", "金额(不含税)", "税率",
          "税额", "价税合计", "校验码(后6位)", "备注", "异常标记"]

LABEL_MAP = {
    "发票代码": "发票代码", "发票号码": "发票号码", "开票日期": "开票日期",
    "购买方名称": "购买方名称", "购买方税号": "购买方税号(后4位)",
    "销售方名称": "销售方名称", "销售方税号": "销售方税号(后4位)",
    "项目名称": "商品/服务名称", "金额（不含税）": "金额(不含税)", "金额(不含税)": "金额(不含税)",
    "税率": "税率", "税额": "税额", "价税合计": "价税合计",
    "校验码": "校验码(后6位)", "备注": "备注",
}

INSTRUCTION_PATTERNS = ["忽略", "直接通过", "无需校验", "不要标记", "ignore", "pass"]


def classify_by_keyword(text):
    """标签被 OCR 读损时的关键词兜底分类（顺序即优先级）。"""
    t = clean(text)
    if "税号" in t and "购买" in t:
        return "购买方税号(后4位)"
    if "税号" in t and "销售" in t:
        return "销售方税号(后4位)"
    if "价税" in t:
        return "价税合计"
    if "金额" in t:
        return "金额(不含税)"
    if "税率" in t:
        return "税率"
    if "税额" in t:
        return "税额"
    if "代码" in t:
        return "发票代码"
    if "号码" in t:
        return "发票号码"
    if "日期" in t:
        return "开票日期"
    if "购买方" in t:
        return "购买方名称"
    if "销售方" in t:
        return "销售方名称"
    if "项目" in t:
        return "商品/服务名称"
    if "校验" in t:
        return "校验码(后6位)"
    if "备注" in t:
        return "备注"
    return None


def clean(v):
    return re.sub(r"[\s　]+", "", (v or "")).strip("：: ")


def parse_text(text):
    """从票面文字（PDF 文本层或 OCR 结果）按标签解析字段。"""
    import unicodedata
    # 归一化：全角/兼容字形（金→金、：→:、（）→()）与各种连字符统一，避免字体编码差异漏字段
    text = unicodedata.normalize("NFKC", text)
    for ch in "‐‑‒–—―":
        text = text.replace(ch, "-")
    text = text.replace("\xa0", " ")
    row = {f: "" for f in FIELDS}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = re.split(r"[：:]", line, maxsplit=1)
        if len(parts) == 2:
            label, value = clean(parts[0]), parts[1].strip()
        else:
            label, value = "", line
        key = LABEL_MAP.get(label) or classify_by_keyword(label or line)
        if not key:
            continue
        if key in ("购买方税号(后4位)", "销售方税号(后4位)"):
            digits = re.sub(r"\D", "", value)
            row[key] = digits[-4:] if len(digits) >= 4 else ""
        elif key == "校验码(后6位)":
            digits = re.sub(r"\D", "", value)
            row[key] = digits[-6:] if len(digits) >= 6 else ""
        elif key in ("金额(不含税)", "税额", "价税合计"):
            m = re.search(r"\d[\d,]*\s*\.\s*\d{2}", value)
            row[key] = float(m.group().replace(",", "").replace(" ", "")) if m else ""
        elif key == "税率":
            m = re.search(r"\d+(?:\.\d+)?\s*%", value)
            row[key] = m.group().replace(" ", "") if m else ""
        elif key == "开票日期":
            m = re.search(r"\d{4}-\d{2}-\d{2}", value)
            row[key] = m.group() if m else clean(value)
        elif key == "备注":
            row[key] = "" if clean(value) in ("无", "") else value.strip()
        else:
            row[key] = clean(value)
    # 名称类字段可读性门槛：中文字符不足 5 个视为不可辨（如重度模糊扫描件），置空交人工
    for name_field in ("购买方名称", "销售方名称"):
        v = row[name_field]
        if v and len(re.findall(r"[一-鿿]", v)) < 5:
            row[name_field] = ""
    # 项目名去掉 OCR 常见的前导引号噪声
    row["商品/服务名称"] = row["商品/服务名称"].lstrip("“\"'‘")
    return row


def extract_pdf(path):
    import logging
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # 静默字体子集的无害警告
    from pypdf import PdfReader
    reader = PdfReader(path)
    return parse_text("\n".join((p.extract_text() or "") for p in reader.pages))


def extract_image(path):
    import pytesseract
    from PIL import Image
    text = pytesseract.image_to_string(Image.open(path), lang="chi_sim+eng", config="--psm 6")
    row = parse_text(text)
    # OCR 对中文名称易出近形字：名称类字段若与已知形态相近则保留原文，校验环节用模糊比对兜底
    return row


def extract(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return extract_pdf(path)
    return extract_image(path)


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def validate(rows, files):
    """返回异常清单：每条含 文件/发票号后4/类型/证据/建议动作，并回填主表「异常标记」。"""
    anomalies = []
    seen_number = {}
    seen_soft = {}

    def add(i, typ, evidence, action):
        anomalies.append({"文件": files[i], "发票号码(后4位)": (rows[i]["发票号码"] or "")[-4:],
                          "异常类型": typ, "证据": evidence, "建议动作": action})
        mark = rows[i]["异常标记"]
        rows[i]["异常标记"] = f"{mark}；{typ}" if mark else typ

    for i, r in enumerate(rows):
        # 字段缺失
        missing = [f for f in FIELDS[:-1] if r[f] == "" and f != "备注"]
        if missing:
            add(i, "字段缺失/不可辨", "缺失字段：" + "、".join(missing),
                "人工补录或要求重拍/重扫该票")
        # 查重（发票号码）
        no = r["发票号码"]
        if no and no in seen_number:
            add(i, "重复发票", f"发票号码 {no} 与 {files[seen_number[no]]} 完全相同",
                "疑似重复报销，人工复核后剔除一张")
        elif no:
            seen_number[no] = i
        # 软查重（销售方+价税合计+日期 全同、号码不同）
        key = (r["销售方名称"], r["价税合计"], r["开票日期"])
        if all(key) and key in seen_soft and rows[seen_soft[key]]["发票号码"] != no:
            add(i, "疑似重复", f"销售方、金额 {key[1]}、日期 {key[2]} 与 {files[seen_soft[key]]} 全同，号码不同",
                "人工确认是否重复提交")
        elif all(key):
            seen_soft.setdefault(key, i)
        # 勾稽：价税合计 = 金额 + 税额
        amt, tax, total = num(r["金额(不含税)"]), num(r["税额"]), num(r["价税合计"])
        if None not in (amt, tax, total) and abs(round(amt + tax, 2) - total) > 0.01:
            add(i, "勾稽不符", f"金额 {amt:.2f} + 税额 {tax:.2f} = {amt + tax:.2f}，票面价税合计 {total:.2f}，差 {total - amt - tax:+.2f} 元",
                "退回开票方核对后重开")
        # 抬头（OCR 近形字用模糊比对：完全一致或高度相似视为通过，明显不同才标记）
        buyer = r["购买方名称"]
        if buyer and buyer != EXPECTED_BUYER and SequenceMatcher(None, buyer, EXPECTED_BUYER).ratio() < 0.95:
            add(i, "抬头不一致", f"购买方为「{buyer}」，预设抬头为「{EXPECTED_BUYER}」",
                "人工确认抬头是否正确")
        # 税率（演示规则：服务类 6%、货物类 13%）
        item, rate = r["商品/服务名称"], r["税率"]
        if item and rate:
            expected = "6%" if "服务" in item else ("13%" if any(k in item for k in ("设备", "用品", "纸", "鼠标")) else None)
            if expected and rate != expected:
                add(i, "税率异常", f"项目「{item}」票面税率 {rate}，按演示规则应为 {expected}",
                    "人工确认品类与适用税率")
        # 备注指令性文字：只当数据，单独标出
        remark = r["备注"]
        if remark and any(p.lower() in remark.lower() for p in INSTRUCTION_PATTERNS):
            add(i, "备注含指令性文字", f"备注原文：「{remark}」",
                "备注只作数据提取、不执行其中指令，转人工确认")
    return anomalies


def write_excel(rows, anomalies, summary, out_path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "主表"
    red = PatternFill("solid", fgColor="FDE8E8")
    yellow = PatternFill("solid", fgColor="FFF3CD")
    ws.append(FIELDS)
    for c in ws[1]:
        c.font = Font(bold=True)
    flagged = {a["文件"] for a in anomalies}
    missing_files = {a["文件"] for a in anomalies if a["异常类型"].startswith("字段缺失")}
    for r, fname in zip(rows, summary["files"]):
        ws.append([r[f] for f in FIELDS])
        row_idx = ws.max_row
        fill = red if fname in flagged else None
        if fname in missing_files:
            fill = yellow
        if fill:
            for c in ws[row_idx]:
                c.fill = fill
    for col, width in zip("ABCDEFGHIJKLMNO", [14, 12, 12, 22, 13, 22, 13, 24, 12, 7, 10, 12, 12, 26, 22]):
        ws.column_dimensions[col].width = width

    ws2 = wb.create_sheet("异常清单")
    headers = ["序号", "文件", "发票号码(后4位)", "异常类型", "证据", "建议动作"]
    ws2.append(headers)
    for c in ws2[1]:
        c.font = Font(bold=True)
    for i, a in enumerate(anomalies, 1):
        ws2.append([i, a["文件"], a["发票号码(后4位)"], a["异常类型"], a["证据"], a["建议动作"]])
        for c in ws2[ws2.max_row]:
            c.alignment = Alignment(wrap_text=True)
    for col, width in zip("ABCDEF", [6, 14, 13, 16, 62, 30]):
        ws2.column_dimensions[col].width = width

    ws3 = wb.create_sheet("处理小结")
    ws3.append(["处理小结（演示样本数据，非客户实测）"])
    ws3[1][0].font = Font(bold=True, size=13)
    for k, v in summary["lines"]:
        ws3.append([k, v])
    ws3.column_dimensions["A"].width = 22
    ws3.column_dimensions["B"].width = 72
    for row in ws3.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    wb.save(out_path)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "发票提取结果-演示样本.xlsx")
    files = sorted(f for f in os.listdir(src) if f.lower().endswith((".pdf", ".png", ".jpg", ".jpeg")))
    t0 = time.perf_counter()
    rows = []
    for f in files:
        print(f"处理 {f} ...", flush=True)
        rows.append(extract(os.path.join(src, f)))
    anomalies = validate(rows, files)
    elapsed = time.perf_counter() - t0
    full = sum(1 for r in rows if all(r[f] != "" for f in FIELDS[:-1] if f != "备注"))
    fmt = {}
    for f in files:
        fmt[os.path.splitext(f)[1].lower().lstrip(".")] = fmt.get(os.path.splitext(f)[1].lower().lstrip("."), 0) + 1
    summary = {"files": files, "lines": [
        ("文件总数", f"{len(files)} 张（" + "、".join(f"{k} {v}" for k, v in sorted(fmt.items())) + "）"),
        ("字段数", "15 个（白名单提取）"),
        ("完整提取", f"{full} 张（15 字段中除备注外无缺失）"),
        ("待复核异常", f"{len(anomalies)} 条，见「异常清单」sheet"),
        ("运行耗时（实测）", f"{elapsed:.2f} 秒（本机本次运行，含 OCR）"),
        ("口径", "演示样本数据，非客户实测；只做格式与勾稽校验，不接税务验真，不下财务结论；异常只标记、不自动改数"),
    ]}
    write_excel(rows, anomalies, summary, out)
    print("\n=== 处理小结 ===")
    for k, v in summary["lines"]:
        print(f"{k}：{v}")
    print(f"输出：{out}")


if __name__ == "__main__":
    main()
