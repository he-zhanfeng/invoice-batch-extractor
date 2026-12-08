# 取回线上 README 原文（文件同步操作，非浏览），追加 README-新增段落.md 中的段落，写出待上传的 README.md。
import urllib.request, os

RAW = "https://raw.githubusercontent.com/he-zhanfeng/invoice-batch-extractor/main/README.md"
PATCH = "/home/hatch/workspace/goals/1-agent/files/单据核验02-销售入口包-2026-12-09/README-新增段落.md"
OUTDIR = "/tmp/readme-update"
MARKER = "## 追加文本（逐字）"

with urllib.request.urlopen(RAW, timeout=60) as resp:
    current = resp.read().decode("utf-8")

assert current.startswith("# Invoice Batch Extractor"), "原文开头不符，停止"
assert "Paid verification service" not in current, "段落已存在，停止（避免重复追加）"

with open(PATCH, encoding="utf-8") as f:
    patch_text = f.read()
section = patch_text.split(MARKER, 1)[1].strip() + "\n"

new = current.rstrip("\n") + "\n\n" + section
os.makedirs(OUTDIR, exist_ok=True)
with open(os.path.join(OUTDIR, "README.md"), "w", encoding="utf-8") as f:
    f.write(new)
print("原文", len(current), "字符；新文件", len(new), "字符")
print("追加段落开头：", section[:60].replace("\n", " "))
