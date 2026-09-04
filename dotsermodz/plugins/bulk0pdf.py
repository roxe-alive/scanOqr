import os
import random
import tempfile

from dotsermodz import app
from pyrogram import filters

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.graphics.barcode import code128
from reportlab.lib.units import mm


@app.on_message(filters.command("generatebrpdf"))
async def generatebrpdf(client, message):

    # -----------------------------------------
    # /generatebrpdf FMRB30526VI02184732 40
    # -----------------------------------------

    if len(message.command) != 3:
        await message.reply_text(
            "❌ Usage:\n\n"
            "/generatebrpdf <code> <count>\n\n"
            "Example:\n"
            "/generatebrpdf FMRB30526VI02184732 40"
        )
        return

    code = message.command[1]

    try:
        count = int(message.command[2])
    except ValueError:
        await message.reply_text("❌ Count must be a number.")
        return

    if len(code) <= 5:
        await message.reply_text("❌ Invalid code.")
        return

    if count < 1 or count > 100000:
        await message.reply_text(
            "❌ Count must be between 1 and 100000."
        )
        return

    # -----------------------------------------
    # Remove last 5 characters
    # -----------------------------------------

    prefix = code[:-5]

    # -----------------------------------------
    # Generate UNIQUE 5-digit endings
    # -----------------------------------------

    numbers = random.sample(range(100000), count)

    codes = [
        prefix + f"{number:05d}"
        for number in numbers
    ]

    # -----------------------------------------
    # Temporary PDF
    # -----------------------------------------

    temp = tempfile.NamedTemporaryFile(
        suffix=".pdf",
        delete=False
    )

    filename = temp.name
    temp.close()

    try:

        # -----------------------------------------
        # A4
        # -----------------------------------------

        page_width, page_height = A4

        pdf = canvas.Canvas(
            filename,
            pagesize=A4
        )

        # -----------------------------------------
        # 4 COLUMNS × 10 ROWS
        # -----------------------------------------

        columns = 4
        rows = 10

        # Margins
        margin_left = 7 * mm
        margin_right = 7 * mm
        margin_top = 7 * mm
        margin_bottom = 7 * mm

        # Gap between barcodes
        gap_x = 3 * mm
        gap_y = 2 * mm

        # -----------------------------------------
        # Cell dimensions
        # -----------------------------------------

        cell_width = (
            page_width
            - margin_left
            - margin_right
            - (gap_x * (columns - 1))
        ) / columns

        cell_height = (
            page_height
            - margin_top
            - margin_bottom
            - (gap_y * (rows - 1))
        ) / rows

        # -----------------------------------------
        # Maximum barcode width
        # -----------------------------------------

        max_barcode_width = cell_width - (3 * mm)

        # -----------------------------------------
        # Draw barcodes
        # -----------------------------------------

        for index, value in enumerate(codes):

            # New page every 40 codes
            page_position = index % 40

            column = page_position % 4
            row = page_position // 4

            # Cell X
            x = (
                margin_left
                + column * (cell_width + gap_x)
            )

            # Cell Y
            y = (
                page_height
                - margin_top
                - (row + 1) * cell_height
                - row * gap_y
            )

            # -------------------------------------
            # Create barcode
            # -------------------------------------

            barcode = code128.Code128(
                value,
                barHeight=11 * mm,
                barWidth=0.18 * mm,
                humanReadable=True
            )

            # Small readable text
            barcode.fontSize = 5

            # -------------------------------------
            # Automatically shrink barcode if needed
            # -------------------------------------

            if barcode.width > max_barcode_width:

                scale = (
                    max_barcode_width
                    / barcode.width
                )

                barcode.barWidth *= scale

                # Recreate barcode with scaled width
                barcode = code128.Code128(
                    value,
                    barHeight=11 * mm,
                    barWidth=0.18 * mm * scale,
                    humanReadable=True
                )

                barcode.fontSize = 5

            # -------------------------------------
            # Center horizontally
            # -------------------------------------

            barcode_x = (
                x
                + (cell_width - barcode.width) / 2
            )

            # -------------------------------------
            # Center vertically
            # -------------------------------------

            barcode_y = (
                y
                + (cell_height - barcode.height) / 2
                + 1 * mm
            )

            # -------------------------------------
            # Draw
            # -------------------------------------

            barcode.drawOn(
                pdf,
                barcode_x,
                barcode_y
            )

            # -------------------------------------
            # New page after 40
            # -------------------------------------

            if (
                page_position == 39
                and index < len(codes) - 1
            ):
                pdf.showPage()

        # -----------------------------------------
        # Save PDF
        # -----------------------------------------

        pdf.save()

        # -----------------------------------------
        # Send PDF
        # -----------------------------------------

        await message.reply_document(
            document=filename,
            caption=(
                "✅ Barcode PDF generated\n\n"
                f"🔢 Codes: {count}\n"
                "📐 Layout: 4 columns × 10 rows\n"
                "📄 Page: A4\n"
                "🏷 Type: Code 128\n"
                "♻️ Duplicates: No"
            )
        )

    except Exception as e:

        await message.reply_text(
            f"❌ Error:\n`{e}`"
        )

    finally:

        if os.path.exists(filename):
            try:
                os.remove(filename)
            except Exception:
                pass