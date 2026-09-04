from dotsermodz import app

from pyrogram import filters
from io import BytesIO
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract
import qrcode
import re
import os

try:
    import zxingcpp
    HAS_ZXING = True
except Exception:
    HAS_ZXING = False

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    HAS_PYZBAR = True
except Exception:
    HAS_PYZBAR = False

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False


def scan_qr_or_barcode(image: Image.Image) -> tuple[str, str] | None:
    """
    Scans image directly for QR code or 1D Barcode using zxing-cpp, pyzbar, or OpenCV.
    Returns tuple of (decoded_data, code_type) if found, else None.
    """
    image_rgb = image.convert("RGB")
    w, h = image_rgb.size

    # Multi-variant images for detection resilience
    variants = [image_rgb]

    # Add downscaled variant for large camera photos
    if max(w, h) > 1600:
        scale = 1600 / max(w, h)
        resized = image_rgb.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
        variants.append(resized)

    # Add contrast enhanced grayscale
    gray = image_rgb.convert("L")
    enhanced = ImageEnhance.Contrast(gray).enhance(2.0)
    variants.extend([gray, enhanced])

    # 1. Try ZXing-CPP (Cross-platform, highly reliable)
    if HAS_ZXING:
        for img in variants:
            try:
                results = zxingcpp.read_barcodes(img)
                for r in results:
                    text = r.text.strip() if hasattr(r, "text") else ""
                    if text:
                        fmt = str(r.format).replace("BarcodeFormat.", "").upper() if hasattr(r, "format") else "BARCODE"
                        return text, fmt
            except Exception:
                pass

    # 2. Try pyzbar
    if HAS_PYZBAR:
        for img in variants:
            try:
                decoded_list = pyzbar_decode(img)
                if decoded_list:
                    for obj in decoded_list:
                        data = obj.data.decode("utf-8", errors="ignore").strip()
                        code_type = str(obj.type).upper()
                        if data:
                            return data, code_type
            except Exception:
                pass

    # 3. Try OpenCV cv2
    if HAS_CV2:
        for img in variants:
            try:
                cv_img = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)

                qr_detector = cv2.QRCodeDetector()
                data, points, _ = qr_detector.detectAndDecode(cv_img)
                if data and data.strip():
                    return data.strip(), "QRCODE"

                if hasattr(qr_detector, "detectAndDecodeMulti"):
                    retval, decoded_info, _, _ = qr_detector.detectAndDecodeMulti(cv_img)
                    if retval and decoded_info:
                        for d_info in decoded_info:
                            if d_info and d_info.strip():
                                return d_info.strip(), "QRCODE"

                if hasattr(cv2, "barcode") and hasattr(cv2.barcode, "BarcodeDetector"):
                    barcode_detector = cv2.barcode.BarcodeDetector()
                    retval, decoded_info, decoded_type, _ = barcode_detector.detectAndDecode(cv_img)
                    if retval and decoded_info:
                        for d_info, d_type in zip(decoded_info, decoded_type):
                            if d_info and d_info.strip():
                                return d_info.strip(), str(d_type).upper()
            except Exception:
                pass

    return None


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
        "🔍 **Scanning image for QR / Barcode / EAN...**"
    )

    file_path = None

    try:
        # Download the received image
        file_path = await message.download()

        # Open image
        image = Image.open(file_path)

        # --------------------------------
        # 1. Direct QR / Barcode Scanner
        # --------------------------------
        scan_result = scan_qr_or_barcode(image)

        if scan_result:
            scanned_data, code_type = scan_result

            clean_code = re.sub(r"\D", "", scanned_data)
            qr_target_data = clean_code if (8 <= len(clean_code) <= 14) else scanned_data

            # Generate QR Code for scanned data
            qr = qrcode.QRCode(
                version=None,
                error_correction=qrcode.constants.ERROR_CORRECT_M,
                box_size=12,
                border=4
            )
            qr.add_data(qr_target_data)
            qr.make(fit=True)

            qr_image = qr.make_image(
                fill_color="black",
                back_color="white"
            )

            output = BytesIO()
            output.name = "scanned_qr.png"
            qr_image.save(output, format="PNG")
            output.seek(0)

            await status.delete()

            await message.reply_photo(
                photo=output,
                caption=(
                    "✅ **Scan Result & QR Generated**\n\n"
                    f"📱 **Scanned Data:** `{scanned_data}`\n"
                    f"🏷 **Type Detected:** `{code_type}`\n"
                    f"🔳 **QR Data:** `{qr_target_data}`"
                )
            )
            return

        # --------------------------------
        # 2. OCR Fallback for printed EAN text
        # --------------------------------
        ean = extract_ean_from_image(image)

        if not ean:
            await status.edit_text(
                "❌ **No QR Code, Barcode, or EAN text found.**\n\n"
                "Make sure the image contains a readable QR code, barcode, "
                "or printed EAN number."
            )
            return

        # Clean EAN
        ean = re.sub(r"\D", "", ean)

        # Validate length
        if len(ean) < 8 or len(ean) > 14:
            await status.edit_text(
                f"❌ Invalid EAN detected:\n`{ean}`"
            )
            return

        # Generate QR
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=12,
            border=4
        )
        qr.add_data(ean)
        qr.make(fit=True)

        qr_image = qr.make_image(
            fill_color="black",
            back_color="white"
        )

        output = BytesIO()
        output.name = f"{ean}.png"
        qr_image.save(output, format="PNG")
        output.seek(0)

        await status.delete()

        await message.reply_photo(
            photo=output,
            caption=(
                "✅ **EAN OCR & QR Generated**\n\n"
                f"📦 **EAN:** `{ean}`\n"
                f"🔳 **QR Data:** `{ean}`"
            )
        )

    except Exception as e:

        await status.edit_text(
            "❌ **Error while processing image**\n\n"
            f"`{str(e)}`"
        )

    finally:

        # Delete downloaded image
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
