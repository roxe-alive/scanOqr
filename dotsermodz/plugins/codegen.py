import random
from dotsermodz import app
from pyrogram import filters


@app.on_message(filters.command("generatecode"))
async def generatecode(client, message):
    args = message.command

    if len(args) != 3:
        await message.reply_text(
            "Usage:\n"
            "/generatecode FMRB30526VI02184732 20",
            parse_mode="Markdown"
        )
        return

    code = args[1]

    try:
        count = int(args[2])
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

    # Remove the last 5 characters
    prefix = code[:-5]

    # Generate unique 5-digit endings
    endings = random.sample(range(100000), count)

    codes = [
        f"{prefix}{number:05d}"
        for number in endings
    ]

    await message.reply_text(
        "Generated codes:\n\n" + "\n".join(codes)
    )