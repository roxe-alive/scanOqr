from dotsermodz import app

from pyrogram import filters
from io import BytesIO
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract
import qrcode
import re
import os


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

        # Convert to RGB
        image = image.convert("RGB")

        # --------------------------------
        # OCR
        # --------------------------------

        # First OCR attempt
        text = pytesseract.image_to_string(
            image,
            config="--psm 6"
        )

        # Look specifically for EAN followed by number
        ean_match = re.search(
            r"EAN\s*[:\-]?\s*(\d{8,14})",
            text,
            re.IGNORECASE
        )

        if ean_match:
            ean = ean_match.group(1)

        else:
            # --------------------------------
            # Enhanced OCR attempt
            # --------------------------------

            gray = image.convert("L")

            # Increase contrast
            gray = ImageEnhance.Contrast(gray).enhance(2.5)

            # Sharpen
            gray = gray.filter(ImageFilter.SHARPEN)

            enhanced_text = pytesseract.image_to_string(
                gray,
                config="--psm 6"
            )

            ean_match = re.search(
                r"EAN\s*[:\-]?\s*(\d{8,14})",
                enhanced_text,
                re.IGNORECASE
            )

            if ean_match:
                ean = ean_match.group(1)

            else:
                # Find any 8-14 digit number
                numbers = re.findall(
                    r"\b\d{8,14}\b",
                    enhanced_text
                )

                if not numbers:
                    # Try original OCR numbers
                    numbers = re.findall(
                        r"\b\d{8,14}\b",
                        text
                    )

                if not numbers:
                    await status.edit_text(
                        "❌ **EAN not found.**\n\n"
                        "Make sure the EAN number is clearly visible "
                        "in the product image."
                    )
                    return

                # Use first detected EAN-like number
                ean = numbers[0]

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