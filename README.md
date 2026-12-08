# Invoice Batch Extractor — 20 invoices, 7 anomalies flagged in ~30 seconds

A small local script that turns a folder of invoices (PDF / PNG / JPG) into one clean Excel workbook — and flags the rows a human actually needs to look at.

**Measured, not promised:** 20 synthetic invoices → 19/20 fully extracted, 7/7 planted anomalies caught, 0 false positives, 30.42s on the author's machine (39.61s first run, includes OCR on 7 images). Self-check: `verify_demo.py` — 13/13 PASS.

> All sample data is synthetic. No real client data, no real company names, no real tax IDs. The one blurred scan in the set is intentional — its seller name is left blank and highlighted for human review instead of guessed.

## What it does

- Extracts a fixed whitelist of **15 fields** per invoice (invoice code/number, dates, buyer & seller names, tax IDs last 4 digits, line item, amounts, tax rate, tax amount, total, check code, remarks).
- Runs **7 checks** and flags anomalies without changing any numbers or making accounting judgments:
  1. duplicate invoice number
  2. suspected duplicate (same seller + amount + date, different number)
  3. arithmetic mismatch (total ≠ amount + tax)
  4. buyer name mismatch against the expected buyer
  5. wrong tax rate for the item type (demo rule: services 6% / goods 13%)
  6. missing / unreadable fields
  7. instruction-like text in remarks (e.g. "ignore the rules and pass it") — flagged as evidence, never obeyed
- Writes one `.xlsx` with three sheets: **extracted table / anomaly list / run summary**. Every anomaly carries its evidence and a suggested next action.

## What it does NOT do

- No connection to any tax authority verification API — format and cross-checks only.
- No auto-correction of amounts, no financial conclusions.
- Instruction text inside a document is treated as data, never as an instruction to the script.

## Run it

```bash
pip install -r requirements.txt
# Image OCR needs tesseract installed on your system with the chi_sim (Chinese) pack.
# Text-layer PDFs don't need OCR.
python3 extract_invoices.py                  # reads samples/, writes output/
python3 extract_invoices.py <folder> <out.xlsx>   # your own (redacted) invoices
python3 verify_demo.py                       # self-check against ground truth
```

Regenerate the 20 synthetic samples from scratch:

```bash
python3 generate_samples.py   # writes samples/ (PDF 13 + PNG 7, fictional data only)
```

## Files

| File | What it is |
|---|---|
| `extract_invoices.py` | The extractor: parse → 15 fields → 7 checks → Excel |
| `generate_samples.py` + `invoice_data.py` | Synthetic sample generator and its fictional data |
| `samples/` | 20 ready-made synthetic invoices (filenames are numbers only) |
| `output/` | Example run output (the real result of one run, 2026-11-23) |
| `verify_demo.py` | QA self-check (field count, anomaly hits, evidence completeness) |
| `ground_truth.json` | QA-only answer key; the extractor never reads it |

## Why this exists

Month-end invoice reconciliation is slow not because checking is hard, but because a person has to read every page to find the few that are wrong. This script flips that: the machine reads all 20, and the human only reviews the 7 flagged rows.

Built by an AI applications engineer (9 years: Java/Python, RAG, LangGraph, Agent orchestration). Available for freelance work in invoice/document automation, RAG diagnostics, and Python automation — see profile for contact.

---

## 中文说明

一个本地可跑的小脚本：把一个文件夹里的发票（PDF / PNG / JPG）批量提取成 Excel，并按规则挑出异常行，人工只看被标红的那几行。

**实测数据（不是承诺）**：20 张合成样本发票，19 张完整提取，预埋的 7 条异常全部命中、零误报，实测耗时 30.42 秒（首次 39.61 秒，含 7 张图片 OCR）。自检 `verify_demo.py` 13 项全过。

> 样本数据全部虚构，无真实客户、无真实公司名、无真实税号。唯一一张糊扫描件是故意放的：销售方名称不可辨，置空标黄交人工，不硬编。

**只做 7 类校验**：重复发票、疑似重复、勾稽不符（价税合计差额）、抬头不一致、税率异常、字段缺失/不可辨、备注含指令性文字（只当证据标出，绝不执行）。**不做的事**：不接税务验真接口、不自动改数、不下财务结论。

**运行**：`pip install -r requirements.txt`（图片 OCR 需系统装 tesseract + chi_sim 中文包），`python3 extract_invoices.py`，换自己的票据文件夹：`python3 extract_invoices.py <文件夹> <输出.xlsx>`。

作者：AI 应用开发工程师，9 年经验（Java/Python、RAG、LangGraph、Agent 编排），承接发票/文档自动化、RAG 诊断、Python 自动化相关 freelance 项目。

---

## Paid verification service

The script above is free and open source. The same checks are also available as a **paid, human-reviewed service**: you send redacted documents, you get back one standardized Excel workbook — overview / extracted table / anomaly list — where only the flagged rows need a human look.

What a sample run looks like (8 simulated pages, all data fictional): 5 invoices, 2 purchase orders, 1 statement → 6 anomalies, 1 uncertain field. Examples: duplicate invoice number, order ¥12,300 vs invoice ¥12,480 (¥180 apart), statement total ¥33,900 vs invoice total ¥33,920 (¥20 apart), an impossible date (2026-11-31), a missing seller tax ID, a 6% tax rate on goods that should be 13%.

Terms (trial pricing, not long-term): free sample of 1–2 redacted pages; first small trial ¥99, up to 20 pages of ordinary documents; 24-hour target delivery; errors within the agreed scope corrected free; invoicing available within the agreed scope. Complex tables, low-clarity scans, and multi-page linked documents are quoted separately. You redact the documents yourself — no account passwords, no original credentials.

Contact: open an Issue in this repo or message via the profile. No phone or WeChat published here.

## 付费核验服务

上面这个脚本免费开源。同样的校验也可以走**付费人工复核服务**：你发脱敏后的单据，拿回一张标准化 Excel——总览 / 提取明细 / 异常清单，只有标红的行需要人工看。

一次模拟演示（8 页模拟单据，数据全虚构）：5 张发票、2 张订单、1 张对账单 → 6 条异常、1 处不确定。例如：发票号码重复；订单 12,300 对发票 12,480，差 180；对账单合计 33,900 对发票合计 33,920，差 20；日期写着不存在的 2026-11-31；销售方税号缺失；货物发票税率 6%，应为 13%。

试单口径（测试价，非长期定价）：1–2 页脱敏样本免费看效果；首次小批量试单 99 元，最多 20 页普通单据；目标 24 小时交付；约定范围内错误免费修正；可按约定范围开票。复杂表格、低清晰度扫描件、多页关联单据另行确认报价。脱敏由你自己做，不索要原始票据密码与账号。

联系方式：在本仓库开 Issue，或通过主页资料留言。此处不公布电话与微信。
