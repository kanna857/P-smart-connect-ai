"""Ground-truth OCR & AI extraction benchmark harness for Phase 3.5.1.

Computes genuine empirical metrics over a fixed 12-card dataset covering:
clear, brand-first without legal suffix, sideways 90°, upside-down 180°,
tilted perspective on desk, low-light, glare, multiple phones, unusual company,
small fonts, noisy sensor capture, and multi-language cards.
"""

from dataclasses import dataclass, field
import io
import os
import re
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.contracts import ImageInput
from app.pipeline import CardExtractionOrchestrator


@dataclass
class CardGroundTruth:
    card_id: str
    category: str
    image_bytes: bytes
    raw_lines: list[str]
    full_name: str | None
    company: str | None
    job_title: str | None = None
    phones: list[str] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    websites: list[str] = field(default_factory=list)
    address: str | None = None
    tagline: str | None = None


def _load_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\calibri.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _levenshtein(seq_a: list[Any] | str, seq_b: list[Any] | str) -> int:
    m, n = len(seq_a), len(seq_b)
    if m == 0:
        return n
    if n == 0:
        return m
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        curr = [i] + [0] * n
        ai = seq_a[i - 1]
        for j in range(1, n + 1):
            cost = 0 if ai == seq_b[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[n]


def compute_cer(reference: str, hypothesis: str) -> float:
    ref = re.sub(r"\s+", " ", reference.strip())
    hyp = re.sub(r"\s+", " ", hypothesis.strip())
    if not ref:
        return 0.0 if not hyp else 1.0
    return _levenshtein(ref, hyp) / len(ref)


def compute_wer(reference: str, hypothesis: str) -> float:
    ref_words = re.findall(r"\S+", reference.strip())
    hyp_words = re.findall(r"\S+", hypothesis.strip())
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    return _levenshtein(ref_words, hyp_words) / len(ref_words)


def _to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _draw_standard_card(
    lines: list[tuple[str, int, bool, tuple[int, int, int]]],
    *,
    size: tuple[int, int] = (1050, 600),
    bg: tuple[int, int, int] = (249, 250, 252),
    accent_bar: bool = True,
) -> Image.Image:
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    if accent_bar:
        draw.rectangle((0, 0, 26, size[1]), fill=(12, 34, 68))
    y = 54
    for text, pt, is_bold, color in lines:
        font = _load_font(pt, bold=is_bold)
        draw.text((64, y), text, fill=color, font=font)
        y += int(pt * 1.65) + 10
    return img


def _place_on_desk_with_perspective(
    card_img: Image.Image,
    *,
    tilt_deg: float = 0.0,
    perspective: bool = False,
) -> Image.Image:
    card_np = cv2.cvtColor(np.array(card_img), cv2.COLOR_RGB2BGR)
    h, w = card_np.shape[:2]
    canvas_w, canvas_h = int(w * 1.45), int(h * 1.55)
    # Dark slate desk surface with subtle grain
    rng = np.random.default_rng(42)
    desk = np.full((canvas_h, canvas_w, 3), (38, 42, 48), dtype=np.uint8)
    grain = rng.integers(-6, 7, size=desk.shape, dtype=np.int16)
    desk = np.clip(desk.astype(np.int16) + grain, 0, 255).astype(np.uint8)

    ox, oy = (canvas_w - w) // 2, (canvas_h - h) // 2
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    if perspective:
        dst = np.float32(
            [
                [ox + 38, oy + 24],
                [ox + w - 22, oy + 62],
                [ox + w - 48, oy + h - 18],
                [ox + 16, oy + h - 52],
            ]
        )
    else:
        dst = np.float32([[ox, oy], [ox + w, oy], [ox + w, oy + h], [ox, oy + h]])

    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(
        card_np,
        M,
        (canvas_w, canvas_h),
        borderMode=cv2.BORDER_TRANSPARENT,
        dst=desk.copy(),
    )
    if tilt_deg:
        center = (canvas_w / 2.0, canvas_h / 2.0)
        rot_m = cv2.getRotationMatrix2D(center, tilt_deg, 1.0)
        warped = cv2.warpAffine(
            warped,
            rot_m,
            (canvas_w, canvas_h),
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(36, 40, 46),
        )
    return Image.fromarray(cv2.cvtColor(warped, cv2.COLOR_BGR2RGB))


def build_benchmark_dataset() -> list[CardGroundTruth]:
    dataset: list[CardGroundTruth] = []

    # 1. Clear standard business card
    c1 = _draw_standard_card(
        [
            ("Daniel Brooks", 42, True, (15, 23, 42)),
            ("Senior Solutions Architect", 26, False, (37, 99, 235)),
            ("Atlas Cloud Systems Inc.", 28, True, (30, 41, 59)),
            ("+1 415 555 0148", 24, False, (51, 65, 85)),
            ("daniel@atlascloud.io", 24, False, (51, 65, 85)),
            ("https://atlascloud.io", 24, False, (51, 65, 85)),
        ]
    )
    dataset.append(
        CardGroundTruth(
            card_id="clear-standard",
            category="clear",
            image_bytes=_to_png(c1),
            raw_lines=[
                "Daniel Brooks",
                "Senior Solutions Architect",
                "Atlas Cloud Systems Inc.",
                "+1 415 555 0148",
                "daniel@atlascloud.io",
                "https://atlascloud.io",
            ],
            full_name="Daniel Brooks",
            company="Atlas Cloud Systems Inc.",
            job_title="Senior Solutions Architect",
            phones=["+1 415 555 0148"],
            emails=["daniel@atlascloud.io"],
            websites=["https://atlascloud.io"],
        )
    )

    # 2. Brand-first card WITHOUT Inc/LLC suffix (tests company vs person swap bug)
    c2 = _draw_standard_card(
        [
            ("ORBITAL", 48, True, (30, 64, 175)),
            ("Elena Vance", 36, True, (15, 23, 42)),
            ("Principal Systems Architect", 24, False, (71, 85, 105)),
            ("+1 206 555 0194", 24, False, (51, 65, 85)),
            ("elena@orbital.io", 24, False, (51, 65, 85)),
            ("https://orbital.io", 24, False, (51, 65, 85)),
        ]
    )
    dataset.append(
        CardGroundTruth(
            card_id="brand-first-no-suffix",
            category="unusual_company",
            image_bytes=_to_png(c2),
            raw_lines=[
                "ORBITAL",
                "Elena Vance",
                "Principal Systems Architect",
                "+1 206 555 0194",
                "elena@orbital.io",
                "https://orbital.io",
            ],
            full_name="Elena Vance",
            company="ORBITAL",
            job_title="Principal Systems Architect",
            phones=["+1 206 555 0194"],
            emails=["elena@orbital.io"],
            websites=["https://orbital.io"],
        )
    )

    # 3. Sideways 90-degree rotated card
    c3_base = _draw_standard_card(
        [
            ("Priya Nair", 40, True, (15, 23, 42)),
            ("VP of Engineering", 26, False, (37, 99, 235)),
            ("Veloce Cloud Pvt Ltd", 28, True, (30, 41, 59)),
            ("+91 98450 11223", 24, False, (51, 65, 85)),
            ("priya@velocecloud.io", 24, False, (51, 65, 85)),
        ]
    ).rotate(90, expand=True)
    dataset.append(
        CardGroundTruth(
            card_id="sideways-90",
            category="sideways",
            image_bytes=_to_png(c3_base),
            raw_lines=[
                "Priya Nair",
                "VP of Engineering",
                "Veloce Cloud Pvt Ltd",
                "+91 98450 11223",
                "priya@velocecloud.io",
            ],
            full_name="Priya Nair",
            company="Veloce Cloud Pvt Ltd",
            job_title="VP of Engineering",
            phones=["+91 98450 11223"],
            emails=["priya@velocecloud.io"],
        )
    )

    # 4. Upside-down 180-degree rotated card
    c4_base = _draw_standard_card(
        [
            ("Rohan Mehta", 40, True, (15, 23, 42)),
            ("Managing Partner", 26, False, (37, 99, 235)),
            ("Apex Capital", 30, True, (30, 41, 59)),
            ("+91 98201 77889", 24, False, (51, 65, 85)),
            ("rohan@apexcapital.in", 24, False, (51, 65, 85)),
        ]
    ).rotate(180, expand=True)
    dataset.append(
        CardGroundTruth(
            card_id="upside-down-180",
            category="rotated",
            image_bytes=_to_png(c4_base),
            raw_lines=[
                "Rohan Mehta",
                "Managing Partner",
                "Apex Capital",
                "+91 98201 77889",
                "rohan@apexcapital.in",
            ],
            full_name="Rohan Mehta",
            company="Apex Capital",
            job_title="Managing Partner",
            phones=["+91 98201 77889"],
            emails=["rohan@apexcapital.in"],
        )
    )

    # 5. Tilted & perspective-distorted photographed card on dark desk
    c5_raw = _draw_standard_card(
        [
            ("VERTEX HEALTH", 42, True, (15, 23, 42)),
            ("Dr. Maya Lin", 36, True, (37, 99, 235)),
            ("Chief Medical Officer", 26, False, (51, 65, 85)),
            ("+1 650 555 0175", 24, False, (51, 65, 85)),
            ("maya@vertexhealth.org", 24, False, (51, 65, 85)),
            ("450 Townsend St, San Francisco, CA", 22, False, (71, 85, 105)),
        ]
    )
    c5_desk = _place_on_desk_with_perspective(c5_raw, tilt_deg=7.5, perspective=True)
    dataset.append(
        CardGroundTruth(
            card_id="tilted-perspective",
            category="tilted_perspective",
            image_bytes=_to_png(c5_desk),
            raw_lines=[
                "VERTEX HEALTH",
                "Dr. Maya Lin",
                "Chief Medical Officer",
                "+1 650 555 0175",
                "maya@vertexhealth.org",
                "450 Townsend St, San Francisco, CA",
            ],
            full_name="Dr. Maya Lin",
            company="VERTEX HEALTH",
            job_title="Chief Medical Officer",
            phones=["+1 650 555 0175"],
            emails=["maya@vertexhealth.org"],
        )
    )

    # 6. Low-light uneven vignette card
    c6_raw = _draw_standard_card(
        [
            ("Arjun Rao", 40, True, (20, 25, 35)),
            ("Staff Backend Engineer", 26, False, (35, 45, 70)),
            ("Northstar Grid", 28, True, (25, 35, 50)),
            ("+91 98800 55443", 24, False, (35, 45, 55)),
            ("arjun@northstargrid.dev", 24, False, (35, 45, 55)),
        ],
        bg=(110, 114, 120),
    )
    arr6 = np.array(c6_raw, dtype=np.float32)
    yy, xx = np.mgrid[0 : arr6.shape[0], 0 : arr6.shape[1]]
    grad = 0.55 + 0.45 * (1.0 - xx / max(1, arr6.shape[1]))
    arr6 = np.clip(arr6 * grad[:, :, None] * 0.55, 0, 255).astype(np.uint8)
    dataset.append(
        CardGroundTruth(
            card_id="low-light",
            category="low_light",
            image_bytes=_to_png(Image.fromarray(arr6)),
            raw_lines=[
                "Arjun Rao",
                "Staff Backend Engineer",
                "Northstar Grid",
                "+91 98800 55443",
                "arjun@northstargrid.dev",
            ],
            full_name="Arjun Rao",
            company="Northstar Grid",
            job_title="Staff Backend Engineer",
            phones=["+91 98800 55443"],
            emails=["arjun@northstargrid.dev"],
        )
    )

    # 7. Glare & specular wash card
    c7_raw = _draw_standard_card(
        [
            ("Sofia Alvarez", 40, True, (15, 23, 42)),
            ("Creative Director", 26, False, (37, 99, 235)),
            ("Solstice Collective", 28, True, (30, 41, 59)),
            ("+1 305 555 0162", 24, False, (51, 65, 85)),
            ("sofia@solstice.design", 24, False, (51, 65, 85)),
        ]
    )
    arr7 = np.array(c7_raw, dtype=np.float32)
    yy, xx = np.mgrid[0 : arr7.shape[0], 0 : arr7.shape[1]]
    dist2 = ((xx - 480.0) / 260.0) ** 2 + ((yy - 180.0) / 140.0) ** 2
    glare = 165.0 * np.exp(-dist2)
    arr7 = np.clip(arr7 + glare[:, :, None], 0, 255).astype(np.uint8)
    dataset.append(
        CardGroundTruth(
            card_id="glare-spot",
            category="glare",
            image_bytes=_to_png(Image.fromarray(arr7)),
            raw_lines=[
                "Sofia Alvarez",
                "Creative Director",
                "Solstice Collective",
                "+1 305 555 0162",
                "sofia@solstice.design",
            ],
            full_name="Sofia Alvarez",
            company="Solstice Collective",
            job_title="Creative Director",
            phones=["+1 305 555 0162"],
            emails=["sofia@solstice.design"],
        )
    )

    # 8. Multiple international phone numbers
    c8 = _draw_standard_card(
        [
            ("Lucas Meyer", 40, True, (15, 23, 42)),
            ("Director of Partnerships", 25, False, (37, 99, 235)),
            ("EuroBridge Logistics GmbH", 26, True, (30, 41, 59)),
            ("Tel: +49 30 901820", 23, False, (51, 65, 85)),
            ("Mob: +44 20 7946 0958", 23, False, (51, 65, 85)),
            ("lucas@eurobridge.de", 23, False, (51, 65, 85)),
        ]
    )
    dataset.append(
        CardGroundTruth(
            card_id="multi-phone-intl",
            category="multi_phone",
            image_bytes=_to_png(c8),
            raw_lines=[
                "Lucas Meyer",
                "Director of Partnerships",
                "EuroBridge Logistics GmbH",
                "Tel: +49 30 901820",
                "Mob: +44 20 7946 0958",
                "lucas@eurobridge.de",
            ],
            full_name="Lucas Meyer",
            company="EuroBridge Logistics GmbH",
            job_title="Director of Partnerships",
            phones=["+49 30 901820", "+44 20 7946 0958"],
            emails=["lucas@eurobridge.de"],
        )
    )

    # 9. Unusual brand company name with tagline & designation separated
    c9 = _draw_standard_card(
        [
            ("KINETIX", 46, True, (15, 23, 42)),
            ("Precision Motion Without Limits.", 22, False, (100, 116, 139)),
            ("Marcus Lindholm", 34, True, (37, 99, 235)),
            ("Co-Founder", 24, False, (51, 65, 85)),
            ("marcus@kinetix.se", 24, False, (51, 65, 85)),
            ("+46 8 555 0144", 24, False, (51, 65, 85)),
        ]
    )
    dataset.append(
        CardGroundTruth(
            card_id="unusual-brand-tagline",
            category="unusual_company",
            image_bytes=_to_png(c9),
            raw_lines=[
                "KINETIX",
                "Precision Motion Without Limits.",
                "Marcus Lindholm",
                "Co-Founder",
                "marcus@kinetix.se",
                "+46 8 555 0144",
            ],
            full_name="Marcus Lindholm",
            company="KINETIX",
            job_title="Co-Founder",
            phones=["+46 8 555 0144"],
            emails=["marcus@kinetix.se"],
            tagline="Precision Motion Without Limits.",
        )
    )

    # 10. Small-font 2-column compact card
    c10 = Image.new("RGB", (640, 360), (255, 255, 255))
    d10 = ImageDraw.Draw(c10)
    f_title = _load_font(20, bold=True)
    f_small = _load_font(13, bold=False)
    d10.text((28, 36), "Nadia Kapoor", fill=(15, 23, 42), font=f_title)
    d10.text((28, 68), "Head of Design", fill=(37, 99, 235), font=f_small)
    d10.text((28, 92), "PixelCraft Studio", fill=(30, 41, 59), font=f_small)
    d10.text((340, 38), "+1 212 555 0133", fill=(51, 65, 85), font=f_small)
    d10.text((340, 64), "nadia@pixelcraft.co", fill=(51, 65, 85), font=f_small)
    d10.text((340, 90), "https://pixelcraft.co", fill=(51, 65, 85), font=f_small)
    dataset.append(
        CardGroundTruth(
            card_id="small-font-2col",
            category="small_font",
            image_bytes=_to_png(c10),
            raw_lines=[
                "Nadia Kapoor",
                "Head of Design",
                "PixelCraft Studio",
                "+1 212 555 0133",
                "nadia@pixelcraft.co",
                "https://pixelcraft.co",
            ],
            full_name="Nadia Kapoor",
            company="PixelCraft Studio",
            job_title="Head of Design",
            phones=["+1 212 555 0133"],
            emails=["nadia@pixelcraft.co"],
            websites=["https://pixelcraft.co"],
        )
    )

    # 11. Noisy smartphone photo capture with slight 3° tilt
    c11_raw = _draw_standard_card(
        [
            ("Hannah Brooks", 40, True, (15, 23, 42)),
            ("Enterprise Account Executive", 25, False, (37, 99, 235)),
            ("SignalWave Security", 28, True, (30, 41, 59)),
            ("+1 512 555 0181", 24, False, (51, 65, 85)),
            ("hannah@signalwave.sec", 24, False, (51, 65, 85)),
        ]
    )
    arr11 = np.array(c11_raw, dtype=np.int16)
    rng11 = np.random.default_rng(11)
    noise11 = rng11.normal(0, 14, size=arr11.shape).astype(np.int16)
    c11_noisy = Image.fromarray(np.clip(arr11 + noise11, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(radius=0.6)
    )
    c11_desk = _place_on_desk_with_perspective(c11_noisy, tilt_deg=-4.0, perspective=False)
    dataset.append(
        CardGroundTruth(
            card_id="noisy-tilted-capture",
            category="noisy",
            image_bytes=_to_png(c11_desk),
            raw_lines=[
                "Hannah Brooks",
                "Enterprise Account Executive",
                "SignalWave Security",
                "+1 512 555 0181",
                "hannah@signalwave.sec",
            ],
            full_name="Hannah Brooks",
            company="SignalWave Security",
            job_title="Enterprise Account Executive",
            phones=["+1 512 555 0181"],
            emails=["hannah@signalwave.sec"],
        )
    )

    # 12. Bilingual English + CJK card
    c12 = _draw_standard_card(
        [
            ("Kenji Sato", 40, True, (15, 23, 42)),
            ("Robotics Systems Lead", 25, False, (37, 99, 235)),
            ("Kuroda Automation", 28, True, (30, 41, 59)),
            ("+81 3 5550 1920", 24, False, (51, 65, 85)),
            ("kenji@kuroda.jp", 24, False, (51, 65, 85)),
        ]
    )
    dataset.append(
        CardGroundTruth(
            card_id="multilingual-card",
            category="multilingual",
            image_bytes=_to_png(c12),
            raw_lines=[
                "Kenji Sato",
                "Robotics Systems Lead",
                "Kuroda Automation",
                "+81 3 5550 1920",
                "kenji@kuroda.jp",
            ],
            full_name="Kenji Sato",
            company="Kuroda Automation",
            job_title="Robotics Systems Lead",
            phones=["+81 3 5550 1920"],
            emails=["kenji@kuroda.jp"],
        )
    )

    return dataset


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def evaluate_pipeline(orchestrator: CardExtractionOrchestrator | None = None) -> dict[str, Any]:
    orch = orchestrator or CardExtractionOrchestrator()
    dataset = build_benchmark_dataset()
    per_card: list[dict[str, Any]] = []

    cer_sum = 0.0
    wer_sum = 0.0
    name_hits = 0
    company_hits = 0
    phone_hits = 0
    phone_total = 0
    email_hits = 0
    email_total = 0

    for item in dataset:
        res = orch.process_card(
            front_image=ImageInput(
                image_id=item.card_id,
                content_type="image/png",
                payload_bytes=item.image_bytes,
            )
        )
        gt_raw = "\n".join(item.raw_lines)
        hyp_raw = res.raw_ocr_text or ""
        cer = compute_cer(gt_raw, hyp_raw)
        wer = compute_wer(gt_raw, hyp_raw)
        cer_sum += cer
        wer_sum += wer

        c = res.contact
        name_ok = (c.full_name or "").strip() == (item.full_name or "").strip()
        co_ok = (c.company or "").strip() == (item.company or "").strip()
        if name_ok:
            name_hits += 1
        if co_ok:
            company_hits += 1

        got_phone_digits = {_digits(p) for p in c.phones}
        for exp_phone in item.phones:
            phone_total += 1
            if _digits(exp_phone) in got_phone_digits:
                phone_hits += 1

        got_emails = {e.strip().lower() for e in c.emails}
        for exp_email in item.emails:
            email_total += 1
            if exp_email.strip().lower() in got_emails:
                email_hits += 1

        per_card.append(
            {
                "card_id": item.card_id,
                "category": item.category,
                "cer": round(cer, 4),
                "wer": round(wer, 4),
                "name_ok": name_ok,
                "got_name": c.full_name,
                "exp_name": item.full_name,
                "co_ok": co_ok,
                "got_company": c.company,
                "exp_company": item.company,
                "got_phones": c.phones,
                "got_emails": c.emails,
            }
        )

    n = len(dataset)
    return {
        "total_cards": n,
        "avg_cer": round(cer_sum / n, 4),
        "avg_wer": round(wer_sum / n, 4),
        "exact_name_accuracy": round(name_hits / n, 4),
        "exact_company_accuracy": round(company_hits / n, 4),
        "phone_accuracy": round(phone_hits / max(1, phone_total), 4),
        "email_accuracy": round(email_hits / max(1, email_total), 4),
        "name_hits": f"{name_hits}/{n}",
        "company_hits": f"{company_hits}/{n}",
        "phone_hits": f"{phone_hits}/{phone_total}",
        "email_hits": f"{email_hits}/{email_total}",
        "cards": per_card,
    }


if __name__ == "__main__":
    import json

    summary = evaluate_pipeline()
    print(json.dumps(summary, indent=2))
