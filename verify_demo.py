# -*- coding: utf-8 -*-
"""Demo #1 QA 自检：核对输出 Excel 是否满足规格单。

检查项：
1. 主表恰好 15 个字段、20 行；
2. 规格单埋的 7 条异常全部命中（按文件+类型核对 ground_truth.json 与异常类型映射）；
3. 异常清单每条都有证据与建议动作（非空）；
4. 处理小结 sheet 存在且含实测耗时。
用法：python3 verify_demo.py [输出xlsx]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
XLSX = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "output", "发票提取结果-演示样本.xlsx")

TYPE_MAP = {"重复发票": "重复发票", "疑似重复": "疑似重复", "勾稽不符": "勾稽不符",
            "抬头不一致": "抬头不一致", "税率异常": "税率异常", "字段缺失": "字段缺失/不可辨",
            "备注含指令性文字": "备注含指令性文字"}


def main():
    from openpyxl import load_workbook
    wb = load_workbook(XLSX)
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + msg)
        ok = ok and cond

    check(wb.sheetnames == ["主表", "异常清单", "处理小结"], f"三个 sheet 齐全：{wb.sheetnames}")
    ws = wb["主表"]
    headers = [c.value for c in ws[1]]
    check(len(headers) == 15, f"主表字段数 = {len(headers)}（应为 15）")
    check(ws.max_row == 21, f"主表数据行 = {ws.max_row - 1}（应为 20）")

    ws2 = wb["异常清单"]
    anomalies = [{c.value for c in row} for row in ws2.iter_rows(min_row=2)]
    rows2 = [[c.value for c in row] for row in ws2.iter_rows(min_row=2)]
    check(all(r[4] and r[5] for r in rows2), "异常清单每条均带证据与建议动作")

    truth = json.load(open(os.path.join(HERE, "ground_truth.json"), encoding="utf-8"))
    expected = [(t["file"], TYPE_MAP[t["anomaly"]]) for t in truth if t["anomaly"]]
    got = {(r[1], r[3]) for r in rows2}
    for f, typ in expected:
        check((f, typ) in got, f"异常命中：{f} {typ}")
    check(len(rows2) == len(expected),
          f"异常总数 = {len(rows2)}（应为 {len(expected)}，多出即有误报）")
    if len(rows2) != len(expected):
        print("  实际异常：", sorted(got))
        print("  预期异常：", sorted(expected))

    ws3 = wb["处理小结"]
    text = " ".join(str(c.value) for row in ws3.iter_rows() for c in row if c.value)
    check("运行耗时" in text and "秒" in text, "处理小结含实测运行耗时")
    print("\n结论：" + ("全部通过" if ok else "有未通过项，见上"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
