# -*- coding: utf-8 -*-
"""生成 20 张演示样本发票到 samples/（PDF 文本层 + PNG 图片/扫描件）。

全部为虚构演示数据（见 invoice_data.py），带「DEMO 样本」水印。
用法：python3 generate_samples.py
依赖：PyMuPDF、Pillow；中文字体使用系统 Noto Sans CJK（路径可按机器调整）。
"""
import json
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from invoice_data import INVOICES, lines_of

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples")
FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

EXT = {"pdf": "pdf", "pdf_e": "pdf", "png_photo": "png", "png_scan": "png", "png_scan_blur": "png"}


SUBSET_FONT = os.path.join(HERE, "fonts", "NotoSansCJK-subset.otf")


def ensure_subset_font():
    """把 Noto CJK 按样本实际用字子集化（整套字体嵌进每个 PDF 会有 16MB/个）。"""
    if os.path.exists(SUBSET_FONT):
        return SUBSET_FONT
    os.makedirs(os.path.dirname(SUBSET_FONT), exist_ok=True)
    chars = set("增值税专用普通发票演示样本数据非真实票据：0123456789.-%*（）")
    for inv in INVOICES:
        chars.update(inv["invoice_type"])
        for label, value in lines_of(inv):
            chars.update(label)
            chars.update(str(value))
    from fontTools import subset
    font = subset.load_font(FONT_PATH, subset.Options(font_number=0))
    ss = subset.Subsetter(options=subset.Options())
    ss.populate(text="".join(sorted(chars)))
    ss.subset(font)
    font.save(SUBSET_FONT)
    return SUBSET_FONT


def gen_pdf(inv, path):
    # 用 PyMuPDF 写文本层 PDF（reportlab 不支持 Noto CJK 的 CFF 字形，故不用它）
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)  # A4
    font = pymupdf.Font(fontfile=ensure_subset_font())
    tw = pymupdf.TextWriter(page.rect)
    # 水印
    tw.append(pymupdf.Point(150, 470), "DEMO 样本", font, fontsize=52)
    tw.write_text(page, color=(0.93, 0.93, 0.93))
    tw = pymupdf.TextWriter(page.rect)
    title = inv["invoice_type"]
    tw.append(pymupdf.Point((595 - font.text_length(title, 19)) / 2, 58), title, font, fontsize=19)
    note = "演示样本数据，非真实票据"
    tw.append(pymupdf.Point(555 - font.text_length(note, 9), 58), note, font, fontsize=9)
    y = 108
    for label, value in lines_of(inv):
        tw.append(pymupdf.Point(60, y), f"{label}：{value}", font, fontsize=12.5)
        y += 31
    tw.write_text(page, color=(0, 0, 0))
    page.draw_line(pymupdf.Point(40, 74), pymupdf.Point(555, 74), color=(0.4, 0.4, 0.4), width=0.8)
    pass  # 字体已在生成前子集化，见 ensure_subset_font()
    doc.save(path, garbage=4, deflate=True)
    doc.close()


def gen_png(inv, path):
    W, H = 1240, 1560
    bg = (252, 250, 243) if inv["kind"] == "png_photo" else (255, 255, 255)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT_PATH, 52, index=0)
    f_body = ImageFont.truetype(FONT_PATH, 36, index=0)
    f_small = ImageFont.truetype(FONT_PATH, 24, index=0)
    f_wm = ImageFont.truetype(FONT_PATH, 120, index=0)
    # 水印（浅灰，置于中部）
    wm = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dw = ImageDraw.Draw(wm)
    dw.text((W / 2, 1390), "DEMO 样本", font=f_wm, fill=(210, 210, 210, 90), anchor="mm")
    img = Image.alpha_composite(img.convert("RGBA"), wm).convert("RGB")
    d = ImageDraw.Draw(img)
    d.text((W / 2, 70), inv["invoice_type"], font=f_title, fill=(0, 0, 0), anchor="ma")
    d.text((W - 40, 84), "演示样本数据，非真实票据", font=f_small, fill=(90, 90, 90), anchor="ra")
    d.line([(40, 170), (W - 40, 170)], fill=(100, 100, 100), width=3)
    y = 210
    seller_y = None
    for label, value in lines_of(inv):
        d.text((70, y), f"{label}：{value}", font=f_body, fill=(0, 0, 0))
        if label == "销售方名称":
            seller_y = y
        y += 62
    if inv["kind"] == "png_scan_blur" and seller_y is not None:
        # 只模糊销售方名称的值区域，模拟扫描件局部不可辨
        region = img.crop((330, seller_y - 4, W - 60, seller_y + 52))
        region = region.filter(ImageFilter.GaussianBlur(radius=13))
        img.paste(region, (330, seller_y - 4))
    if inv["kind"] in ("png_scan", "png_scan_blur"):
        img = img.rotate(1.6 if inv["seq"] % 2 else -1.4, resample=Image.BICUBIC,
                         expand=True, fillcolor=(245, 245, 245))
        # 轻微噪点，模拟扫描质感
        random.seed(inv["seq"])
        px = img.load()
        for _ in range(2600):
            x = random.randrange(img.width)
            yy = random.randrange(img.height)
            g = random.randrange(170, 220)
            px[x, yy] = (g, g, g)
    img.save(path)


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    truth = []
    for inv in INVOICES:
        ext = EXT[inv["kind"]]
        name = f"demo-{inv['seq']:02d}.{ext}"
        path = os.path.join(SAMPLES, name)
        if ext == "pdf":
            gen_pdf(inv, path)
        else:
            gen_png(inv, path)
        truth.append({"file": name, "kind": inv["kind"],
                      "number": inv["number"], "anomaly": inv.get("anomaly", "")})
        print("generated", name)
    # QA 专用真值表（提取脚本不读取；放在样本目录之外）
    with open(os.path.join(HERE, "ground_truth.json"), "w", encoding="utf-8") as f:
        json.dump(truth, f, ensure_ascii=False, indent=2)
    print(f"done: {len(INVOICES)} samples -> {SAMPLES}")


if __name__ == "__main__":
    main()
