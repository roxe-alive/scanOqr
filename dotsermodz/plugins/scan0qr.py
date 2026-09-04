from dotsermodz import app

from pyrogram import filters
from io import BytesIO
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract
import qrcode
import re
import os


def is_valid_ean_checksum(code: str) -> bool:
    """Validate GS1 EAN/UPC/GTIN check digit (lengths 8, 12, 13, 14)."""
    if not code.isdigit():
        return False
    length = len(code)
    if length not in (8, 12, 13, 14):
        return False

    digits = [int(d) for d in code]
    check_digit = digits[-1]
    payload = digits[:-1]

    total = 0
    multiplier = 3
    for d in reversed(payload):
        total += d * multiplier
        multiplier = 1 if multiplier == 3 else 3

    calc_check = (10 - (total % 10)) % 10
    return calc_check == check_digit


def extract_ean_from_image(image: Image.Image) -> str | None:
    """
    Extract best EAN/UPC code candidate from an image using multi-pass OCR
    and candidate scoring (preferring labeled EANs, valid checksums, and standard lengths).
    """
    image_rgb = image.convert("RGB")

    # Resize up if image resolution is low to improve OCR on small font text
    w, h = image_rgb.size
    if w < 1000 or h < 1000:
        scale = max(1000 / w, 1000 / h)
        new_size = (int(w * scale), int(h * scale))
        img_resized = image_rgb.resize(new_size, Image.Resampling.LANCZOS)
    else:
        img_resized = image_rgb

    # Contrast enhanced version for light gray font
    gray = img_resized.convert("L")
    enhanced = ImageEnhance.Contrast(gray).enhance(2.5).filter(ImageFilter.SHARPEN)

    ocr_targets = [
        (img_resized, "--psm 3"),
        (img_resized, "--psm 6"),
        (enhanced, "--psm 3"),
        (enhanced, "--psm 6"),
    ]

    candidates = {}  # number_str -> max_score

    ean_label_pattern = re.compile(
        r"(?:EAN|GTIN|UPC|BARCODE|CODE|CAN|FAN)\s*[:\-.]?\s*([\d\s\-]{8,18})",
        re.IGNORECASE
    )

    for img, psm_config in ocr_targets:
        try:
            text = pytesseract.image_to_string(img, config=psm_config)
        except Exception:
            continue

        # 1. Search for labeled EAN matches
        for match in ean_label_pattern.finditer(text):
            raw_digits = re.sub(r"\D", "", match.group(1))
            if len(raw_digits) > 14:
                num = raw_digits[:14]
            else:
                num = raw_digits

            if 8 <= len(num) <= 14:
                score = 100
                if is_valid_ean_checksum(num):
                    score += 50
                if len(num) in (13, 12, 14, 8):
                    score += 30
                candidates[num] = max(candidates.get(num, -999), score)

        # 2. Search for any sequence of digits (8 to 14 digits)
        found_numbers = re.findall(r"\b\d{8,14}\b", text)
        for num in found_numbers:
            length = len(num)
            score = 0
            if is_valid_ean_checksum(num):
                score += 50
            if length in (13, 12, 14, 8):
                score += 30
            elif length in (11, 9, 10):
                score -= 30  # Penalty for non-standard / truncated lengths

            candidates[num] = max(candidates.get(num, -999), score)

    if not candidates:
        return None

    # Pick candidate with highest score (and longest length as tie-breaker)
    best_candidate = max(candidates.items(), key=lambda item: (item[1], len(item[0])))[0]
    return best_candidate


@app.on_message(filters.photo)
async def get_qr(client, message):

    status = await message.reply_text(
        "🔍 **Reading EAN from image...**"
    )

    file_path = None

    try:
        # Download the received image
        file_path = await message.download()

        # Open image
        image = Image.open(file_path)

        # Extract EAN using smart multi-pass OCR and validation
        ean = extract_ean_from_image(image)

        if not ean:
            await status.edit_text(
                "❌ **EAN not found.**\n\n"
                "Make sure the EAN number is clearly visible "
                "in the product image."
            )
            return

        # --------------------------------
        # Clean EAN
        # --------------------------------

        ean = re.sub(r"\D", "", ean)

        # Validate length
        if len(ean) < 8 or len(ean) > 14:
            await status.edit_text(
                f"❌ Invalid EAN detected:\n`{ean}`"
            )
            return

        # --------------------------------
        # Generate QR
        # --------------------------------

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=12,
            border=4
        )

        # IMPORTANT:
        # QR contains ONLY the EAN digits
        qr.add_data(ean)
        qr.make(fit=True)

        qr_image = qr.make_image(
            fill_color="black",
            back_color="white"
        )

        # --------------------------------
        # Save QR in memory
        # --------------------------------

        output = BytesIO()
        output.name = f"{ean}.png"

        qr_image.save(
            output,
            format="PNG"
        )

        output.seek(0)

        # --------------------------------
        # Send QR
        # --------------------------------

        await status.delete()

        await message.reply_photo(
            photo=output,
            caption=(
                "✅ **QR Generated**\n\n"
                f"📦 EAN: `{ean}`\n"
                f"🔳 QR Data: `{ean}`"
            )
        )

    except Exception as e:

        await status.edit_text(
            "❌ **Error while generating QR**\n\n"
            f"`{str(e)}`"
        )

    finally:

        # Delete downloaded image
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass