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

    # --------------------------------------------------
    # Usage:
    # /generatebrpdf FMRB30526VI02184732 40
    # --------------------------------------------------

    if len(message.command) != 3:
        await message.reply_text(
            "❌ Invalid usage.\n\n"
            "Use:\n"
            "/generatebrpdf <code> <count>\n\n"
            "Example:\n"
            "/generatebrpdf FMRB30526VI02184732 40"
        )
        return

    code = message.command[1]

    # --------------------------------------------------
    # Count
    # --------------------------------------------------

    try:
        count = int(message.command[2])
    except ValueError:
        await message.reply_text(
            "❌ Count must be a number."
        )
        return

    # --------------------------------------------------
    # Validation
    # --------------------------------------------------

    if len(code) <= 5:
        await message.reply_text(
            "❌ Invalid code."
        )
        return

    if count < 1:
        await message.reply_text(
            "❌ Count must be at least 1."
        )
        return

    if count > 100000:
        await message.reply_text(
            "❌ Maximum count is 100000."
        )
        return

    # --------------------------------------------------
    # Prefix
    #
    # Example:
    # FMRB30526VI02184732
    #
    # code[:-5]
    # = FMRB30526VI02
    # --------------------------------------------------

    prefix = code[:-5]

    # --------------------------------------------------
    # Generate UNIQUE 5-digit endings
    # --------------------------------------------------

    numbers = random.sample(
        range(100000),
        count
    )

    codes = [
        prefix + f"{number:05d}"
        for number in numbers
    ]

    # --------------------------------------------------
    # Create temporary PDF
    # --------------------------------------------------

    temp_file = tempfile.NamedTemporaryFile(
        suffix=".pdf",
        delete=False
    )

    filename = temp_file.name
    temp_file.close()

    try:

        # --------------------------------------------------
        # A4
        # --------------------------------------------------

        page_width, page_height = A4

        pdf = canvas.Canvas(
            filename,
            pagesize=A4
        )

        # --------------------------------------------------
        # 4 COLUMNS × 10 ROWS
        # = 40 BARCODES / PAGE
        # --------------------------------------------------

        columns = 4
        rows = 10

        # --------------------------------------------------
        # Page margins
        # --------------------------------------------------

        margin_x = 7 * mm
        margin_top = 7 * mm
        margin_bottom = 7 * mm

        # --------------------------------------------------
        # Spacing between labels
        # --------------------------------------------------

        gap_x = 3 * mm
        gap_y = 2 * mm

        # --------------------------------------------------
        # Calculate cell size
        # --------------------------------------------------

        cell_width = (
            page_width
            - (2 * margin_x)
            - ((columns - 1) * gap_x)
        ) / columns

        cell_height = (
            page_height
            - margin_top
            - margin_bottom
            - ((rows - 1) * gap_y)
        ) / rows

        # --------------------------------------------------
        # Generate barcode positions
        # --------------------------------------------------

        for index, value in enumerate(codes):

            # Position inside 4 × 10 grid
            column = index % columns
            row = index // columns

            # Cell X position
            x = (
                margin_x
                + column * (
                    cell_width + gap_x
                )
            )

            # Cell Y position
            y = (
                page_height
                - margin_top
                - ((row + 1) * cell_height)
                - (row * gap_y)
            )

            # --------------------------------------------------
            # Code 128 barcode
            # --------------------------------------------------

            barcode = code128.Code128(
                value,
                barHeight=13 * mm,
                barWidth=0.25 * mm,
                humanReadable=True
            )

            # --------------------------------------------------
            # Center barcode horizontally
            # --------------------------------------------------

            barcode_x = (
                x
                + (cell_width - barcode.width) / 2
            )

            # --------------------------------------------------
            # Vertical position
            # --------------------------------------------------

            barcode_y = (
                y + 5 * mm
            )

            # --------------------------------------------------
            # Draw barcode
            # --------------------------------------------------

            barcode.drawOn(
                pdf,
                barcode_x,
                barcode_y
            )

        # --------------------------------------------------
        # Save PDF
        # --------------------------------------------------

        pdf.save()

        # --------------------------------------------------
        # Send PDF to Telegram
        # --------------------------------------------------

        await message.reply_document(
            document=filename,
            caption=(
                "✅ Barcode PDF generated\n\n"
                f"📦 Count: {count}\n"
                "📐 Layout: 4 × 10\n"
                "📄 Page: A4\n"
                "🏷 Type: Code 128\n"
                "🔢 Unique codes: Yes"
            )
        )

    except Exception as e:

        await message.reply_text(
            f"❌ Error generating PDF:\n\n"
            f"`{e}`"
        )

    finally:

        # --------------------------------------------------
        # Delete temporary PDF
        # --------------------------------------------------

        if os.path.exists(filename):
            try:
                os.remove(filename)
            except Exception:
                pass