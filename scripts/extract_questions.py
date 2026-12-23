import json
import re
import sys
import pymupdf
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
OUT_DIR = Path(__file__).resolve().parent.parent / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PDF2_PATH = ROOT / "[studocu.com] - Đáp Án Trắc Nghiệm Lịch Sử Đảng - Tài Liệu Ôn Tập Chi Tiết.pdf"
PDF3_PATH = ROOT / "[studocu.com] - Đáp án trắc nghiệm môn Lịch sử Đảng CS VN - Cuối kỳ.pdf"

CHAPTER_META = {
    1: "Đảng Cộng sản Việt Nam ra đời và lãnh đạo đấu tranh giành chính quyền (1930 - 1945)",
    2: "Đảng lãnh đạo hai cuộc kháng chiến, hoàn thành giải phóng dân tộc, thống nhất đất nước (1945 - 1975)",
    3: "Đảng lãnh đạo cả nước quá độ lên chủ nghĩa xã hội và tiến hành công cuộc đổi mới (1975 - nay)",
}

NOISE_PATTERNS = [
    r"messages\.downloaded_by",
    r"messages\.pdf_cover_qr_code_label",
    r"lOMoARcPSD\|\d+",
    r"Scan to open on Studeersnel",
    r"Studocu is not sponsored or endorsed by any college or university",
    r"Downloaded by\s+.*",
    r"studeersnel",
    r"NỘI DUNG ÔN TẬP MÔN LỊCH SỬ ĐẢNG CỘNG SẢN VIỆT NAM.*",
    r"Đề đóng\)",
]

def is_noise_line(text: str) -> bool:
    t = text.strip()
    if not t:
        return True
    for pat in NOISE_PATTERNS:
        if re.fullmatch(pat, t, flags=re.I) or re.search(
            r"(messages\.downloaded_by|messages\.pdf_cover_qr_code_label|lOMoARcPSD\|"
            r"|Scan to open on Studeersnel|Downloaded by Anh Ph)",
            t,
            flags=re.I,
        ):
            return True
    return False

def clean_text(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text

def strip_student_notes(text: str) -> str:
    # Remove trailing annotations like "( chắc chắn D)" or "(D)" added by students
    text = re.sub(r"\s*\(\s*chắc\s*chắn\s*[A-D]\s*\)\s*$", "", text, flags=re.I)
    text = re.sub(r"\s*\(\s*[A-D]\s*\)\s*$", "", text)
    return text.strip()

def is_green(color_int: int) -> bool:
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    return g > 90 and g > r + 40 and g > b + 40

def is_blue_answer(color_int: int) -> bool:
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    # Specifically matches #4472c4 or similar blue highlight text
    return b > 140 and b > r + 50 and b > g + 30

def rect_overlaps(r1, r2, min_y_ratio=0.35, min_x_overlap=3.0) -> bool:
    x0 = max(r1.x0, r2.x0)
    x1 = min(r1.x1, r2.x1)
    if x1 - x0 < min_x_overlap:
        return False
    y0 = max(r1.y0, r2.y0)
    y1 = min(r1.y1, r2.y1)
    if y1 <= y0:
        return False
    h2 = max(1.0, r2.y1 - r2.y0)
    return (y1 - y0) / h2 >= min_y_ratio

def parse_pdf2(path: Path):
    """Parse PDF 2: green bold text = correct answer, ➜ Giải thích: = explanation."""
    doc = pymupdf.open(path)
    lines = []
    for pno in range(1, len(doc)):  # Skip cover page (index 0)
        page = doc[pno]
        for block in page.get_text("dict")["blocks"]:
            if block.get("type") != 0:
                continue
            for line in block["lines"]:
                raw_text = "".join(s["text"] for s in line["spans"])
                txt = clean_text(raw_text)
                if is_noise_line(txt):
                    continue
                if txt in ("ĐÁP ÁN BỘ CÂU HỎI TRẮC NGHIỆM LỊCH SỬ ĐẢNG",
                           "Tài liệu ôn tập đầy đủ đáp án & giải thích chi tiết"):
                    continue
                # Check green color across meaningful spans
                green_chars = sum(len(s["text"].strip()) for s in line["spans"] if is_green(s["color"]))
                total_chars = sum(len(s["text"].strip()) for s in line["spans"])
                has_green = green_chars > 0 and green_chars >= max(1, total_chars * 0.4)
                is_expl_start = "Giải thích:" in txt
                lines.append({
                    "page": pno + 1,
                    "text": txt,
                    "green": has_green,
                    "expl_start": is_expl_start,
                })

    # Map PHẦN headers to chapters
    current_chapter = 1
    current_q = None
    mode = None  # 'question', 'option', 'explanation'
    questions = []

    def flush():
        nonlocal current_q
        if current_q:
            current_q["question"] = clean_text(current_q["question"])
            current_q["options"] = [clean_text(o["text"]) for o in current_q["options"]]
            current_q["explanation"] = clean_text(current_q["explanation"])
            questions.append(current_q)
            current_q = None

    for item in lines:
        txt = item["text"]
        # Section header
        m_sec = re.match(r"^PHẦN\s+(\d+)\s*:", txt, flags=re.I)
        if m_sec:
            flush()
            sec_num = int(m_sec.group(1))
            # PHẦN 1: LC-39 (1930-1939) -> Ch 1
            # PHẦN 2: 39-CMT8 (1939-1945) -> Ch 1
            # PHẦN 3: 4546 (1945-1946) -> Ch 2
            # PHẦN 4: 4654 (1946-1954) -> Ch 2
            current_chapter = 1 if sec_num in (1, 2) else 2
            mode = None
            continue

        # New question: "Câu 1: ..." or "Câu 1. ..."
        m_q = re.match(r"^Câu\s+(\d+)\s*[:.]\s*(.*)$", txt)
        if m_q:
            flush()
            current_q = {
                "source": "pdf2",
                "src_num": int(m_q.group(1)),
                "page": item["page"],
                "chapter": current_chapter,
                "question": m_q.group(2).strip(),
                "options": [],
                "correctIndex": None,
                "explanation": "",
            }
            mode = "question"
            continue

        if current_q is None:
            continue

        # Explanation start
        if item["expl_start"] or txt.startswith("➜"):
            expl_txt = re.sub(r"^➜?\s*Giải thích\s*:\s*", "", txt).strip()
            current_q["explanation"] = (current_q["explanation"] + " " + expl_txt).strip()
            mode = "explanation"
            continue

        if mode == "explanation":
            current_q["explanation"] += " " + txt
            continue

        # Option line: "a. ...", "b. ...", "c. ...", "d. ..."
        m_opt = re.match(r"^([a-dA-D])\.\s*(.*)$", txt)
        if m_opt:
            idx = len(current_q["options"])
            current_q["options"].append({
                "letter": m_opt.group(1).upper(),
                "text": m_opt.group(2).strip(),
                "green": item["green"],
            })
            if item["green"] and current_q["correctIndex"] is None:
                current_q["correctIndex"] = idx
            mode = "option"
            continue

        # Continuation line
        if mode == "question":
            current_q["question"] += " " + txt
        elif mode == "option" and current_q["options"]:
            current_q["options"][-1]["text"] += " " + txt
            if item["green"] and current_q["correctIndex"] is None:
                current_q["correctIndex"] = len(current_q["options"]) - 1

    flush()
    return questions

def parse_pdf3(path: Path):
    """Parse PDF 3: CHƯƠNG 1/2/3, correct answer = #4472c4 text or yellow/cyan/red highlight."""
    doc = pymupdf.open(path)
    lines = []
    for pno in range(1, len(doc)):  # Skip cover page
        page = doc[pno]
        # Gather highlight rectangles
        yellow_rects = []
        cyan_rects = []
        red_rects = []
        for dr in page.get_drawings():
            f = dr.get("fill")
            if not f:
                continue
            r = dr["rect"]
            rgb = tuple(round(x, 2) for x in f)
            if rgb == (1.0, 1.0, 0.0):
                yellow_rects.append(r)
            elif rgb == (0.56, 0.87, 0.98):
                cyan_rects.append(r)
            elif rgb == (1.0, 0.0, 0.0):
                red_rects.append(r)
        for a in (page.annots() or []):
            if a.type[1] == "Highlight":
                cyan_rects.append(a.rect)

        for block in page.get_text("dict")["blocks"]:
            if block.get("type") != 0:
                continue
            for line in block["lines"]:
                raw_text = "".join(s["text"] for s in line["spans"])
                txt = clean_text(raw_text)
                if is_noise_line(txt):
                    continue
                bbox = pymupdf.Rect(line["bbox"])
                blue_chars = sum(len(s["text"].strip()) for s in line["spans"] if is_blue_answer(s["color"]))
                total_chars = sum(len(s["text"].strip()) for s in line["spans"])
                is_blue = blue_chars > 0 and blue_chars >= max(1, total_chars * 0.3)
                is_yellow = any(rect_overlaps(bbox, yr) for yr in yellow_rects)
                is_cyan = any(rect_overlaps(bbox, cr) for cr in cyan_rects)
                is_red = any(rect_overlaps(bbox, rr) for rr in red_rects)
                lines.append({
                    "page": pno + 1,
                    "text": txt,
                    "blue": is_blue,
                    "yellow": is_yellow,
                    "cyan": is_cyan,
                    "red": is_red,
                })

    # Verified manual overrides from inspecting rendered PDF 3 pages (red/ink/cyan student corrections)
    PDF3_OVERRIDES = {
        31: 0,  # p6 Câu 31: A (yellow + blue; red mark on D)
        32: 2,  # p6 Câu 32: C (light-blue highlight only)
        51: 2,  # p9 Câu 51: C (red highlight correcting B -> Tháng 1/1969 for 4-party talks)
        73: 0,  # p12 Câu 73: A (yellow highlight; B crossed out on p13)
        76: 0,  # p13 Câu 76: A (student circled A, Khoán 10 -> hộ xã viên)
        77: 0,  # p13 Câu 77: A (student circled A, Là quốc sách hàng đầu)
        81: 3,  # p14 Câu 81: D (red highlight "chắc chắn D", Đại hội IX 2001)
        83: 0,  # p14 Câu 83: A (red highlight "chắc chắn", Đại hội V 1982)
        95: 0,  # p16 Câu 95: A (blue-gray highlight correcting B, Đại hội VI xóa bỏ bao cấp)
    }

    current_chapter = 1
    current_q = None
    mode = None
    questions = []

    def flush():
        nonlocal current_q
        if current_q:
            q_num = current_q["src_num"]
            current_q["question"] = clean_text(current_q["question"])
            current_q["options"] = [strip_student_notes(clean_text(o["text"])) for o in current_q["options"]]
            if q_num in PDF3_OVERRIDES and PDF3_OVERRIDES[q_num] < len(current_q["options"]):
                current_q["correctIndex"] = PDF3_OVERRIDES[q_num]
            questions.append(current_q)
            current_q = None

    for item in lines:
        txt = item["text"]
        # Chapter heading: "CHƯƠNG 1", "Chương 2:", "Chương 3"
        m_ch = re.match(r"^CHƯƠNG\s+([123])\s*:?\s*$", txt, flags=re.I)
        if m_ch:
            flush()
            current_chapter = int(m_ch.group(1))
            mode = None
            continue

        # New question: "Câu 1. ..." or "Câu 73: ..."
        m_q = re.match(r"^Câu\s+(\d+)\s*[:.]\s*(.*)$", txt)
        if m_q:
            flush()
            q_text = m_q.group(2).strip()
            initial_opts = []
            initial_mode = "question"
            # Handle inline "A. ..." on the question line itself (e.g. Câu 77)
            if re.search(r"\?\s+A\.\s+", q_text):
                parts = re.split(r"\s+(?=A\.\s+)", q_text, maxsplit=1)
                q_text = parts[0].strip()
                opt_txt = re.sub(r"^A\.\s*", "", parts[1]).strip()
                initial_opts.append({
                    "letter": "A",
                    "text": opt_txt,
                    "blue": False,
                    "yellow": False,
                    "cyan": False,
                    "red": False,
                })
                initial_mode = "option"
            current_q = {
                "source": "pdf3",
                "src_num": int(m_q.group(1)),
                "page": item["page"],
                "chapter": current_chapter,
                "question": q_text,
                "options": initial_opts,
                "correctIndex": None,
                "explanation": "",
            }
            mode = initial_mode
            continue

        if current_q is None:
            continue

        # Option line: "A. ...", "B. ...", "C. ...", "D. ..." (also handle missing dot for Câu 92: "A Đảng...")
        m_opt = re.match(r"^([A-D])\.\s*(.*)$", txt)
        if not m_opt and current_q["src_num"] == 92 and re.match(r"^A\s+Đảng\b", txt):
            m_opt = re.match(r"^(A)\s+(.*)$", txt)
        if m_opt:
            idx = len(current_q["options"])
            marked = item["blue"] or item["yellow"] or item["cyan"]
            current_q["options"].append({
                "letter": m_opt.group(1).upper(),
                "text": m_opt.group(2).strip(),
                "blue": item["blue"],
                "yellow": item["yellow"],
                "cyan": item["cyan"],
                "red": item["red"],
            })
            if marked and current_q["correctIndex"] is None:
                current_q["correctIndex"] = idx
            mode = "option"
            continue

        # Special case: Câu 77 has inline "A. Là quốc sách hàng đầu." at the end of the question line
        if mode == "question" and re.search(r"\?\s+A\.\s+", txt):
            parts = re.split(r"\s+(?=A\.\s+)", txt, maxsplit=1)
            current_q["question"] += " " + parts[0]
            opt_txt = re.sub(r"^A\.\s*", "", parts[1]).strip()
            current_q["options"].append({
                "letter": "A",
                "text": opt_txt,
                "blue": item["blue"],
                "yellow": item["yellow"],
                "cyan": item["cyan"],
                "red": item["red"],
            })
            mode = "option"
            continue

        # Continuation line
        if mode == "question":
            current_q["question"] += " " + txt
        elif mode == "option" and current_q["options"]:
            current_q["options"][-1]["text"] += " " + txt
            if (item["blue"] or item["yellow"] or item["cyan"]) and current_q["correctIndex"] is None:
                current_q["correctIndex"] = len(current_q["options"]) - 1

    flush()
    return questions

def normalize_for_dedup(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^\w\s]", "", s, flags=re.U)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def main():
    q2 = parse_pdf2(PDF2_PATH)
    q3 = parse_pdf3(PDF3_PATH)

    print(f"PDF 2 raw parsed: {len(q2)} questions")
    print(f"PDF 3 raw parsed: {len(q3)} questions")

    # Check malformed / missing answers
    bad2 = [q for q in q2 if q["correctIndex"] is None or len(q["options"]) < 2]
    bad3 = [q for q in q3 if q["correctIndex"] is None or len(q["options"]) < 2]
    if bad2:
        print(f"WARNING PDF 2 bad ({len(bad2)}):")
        for q in bad2:
            print(" ", q["src_num"], f"p{q['page']}", len(q["options"]), q["correctIndex"], q["question"][:60])
    if bad3:
        print(f"WARNING PDF 3 bad ({len(bad3)}):")
        for q in bad3:
            print(" ", q["src_num"], f"p{q['page']}", len(q["options"]), q["correctIndex"], q["question"][:60])

    # Deduplicate (prefer PDF 2 when identical because it has explanations)
    combined = []
    seen = {}
    for q in q2 + q3:
        if q["correctIndex"] is None or len(q["options"]) < 2:
            continue
        key = normalize_for_dedup(q["question"])
        if key in seen:
            # Skip duplicate (keep first, which is PDF 2 with explanation if present)
            continue
        seen[key] = True
        combined.append(q)

    # Sort by chapter then source
    combined.sort(key=lambda x: (x["chapter"], 0 if x["source"] == "pdf3" else 1, x["src_num"]))

    # Assign clean IDs and final schema
    final_questions = []
    for idx, q in enumerate(combined, 1):
        entry = {
            "id": idx,
            "chapter": q["chapter"],
            "question": q["question"],
            "options": q["options"],
            "correctIndex": q["correctIndex"],
        }
        if q.get("explanation"):
            entry["explanation"] = q["explanation"]
        final_questions.append(entry)

    counts = {1: 0, 2: 0, 3: 0}
    for q in final_questions:
        counts[q["chapter"]] += 1

    print(f"\nDeduplicated total: {len(final_questions)} questions")
    for ch in (1, 2, 3):
        print(f"  Chương {ch}: {counts[ch]} câu")

    # Write JSON
    payload = {
        "title": "Ôn Thi Trắc Nghiệm Lịch Sử Đảng Cộng Sản Việt Nam",
        "chapters": [
            {"id": ch, "name": f"Chương {ch}", "title": CHAPTER_META[ch], "count": counts[ch]}
            for ch in (1, 2, 3)
        ],
        "questions": final_questions,
    }
    json_path = OUT_DIR / "questions.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    js_path = OUT_DIR / "questions.js"
    js_path.write_text(
        "window.QUIZ_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )

    print(f"\nWrote {json_path} and {js_path}")

    # Spot-check 5 samples per chapter
    print("\n=== SPOT CHECK (first 3 & last 2 per chapter) ===")
    for ch in (1, 2, 3):
        qs = [q for q in final_questions if q["chapter"] == ch]
        samples = qs[:3] + qs[-2:]
        print(f"\n--- Chương {ch} ({len(qs)} câu) ---")
        for q in samples:
            ans = q["options"][q["correctIndex"]]
            letter = "ABCD"[q["correctIndex"]]
            expl = " [có giải thích]" if q.get("explanation") else ""
            print(f"  [#{q['id']}] {q['question'][:80]} => {letter}. {ans[:60]}{expl}")

if __name__ == "__main__":
    main()
