import random
from dotsermodz import app
from pyrogram import  filters

@app.on_message(filters.command("generatecode"))
async def generatecode(message):
    # Expected:
    # /generatecode FMRB30526VI02184732 20

    parts = message.text.split()

    if len(parts) != 3:
        await message.reply(
            "Usage: /generatecode <code> <count>\n"
            "Example: /generatecode FMRB30526VI02184732 20"
        )
        return

    code = parts[1]

    try:
        count = int(parts[2])
    except ValueError:
        await message.reply("Count must be a number.")
        return

    if len(code) < 6:
        await message.reply("Invalid code.")
        return

    if count < 1 or count > 100000:
        await message.reply("Count must be between 1 and 100000.")
        return

    # Remove the last 5 characters
    prefix = code[:-5]

    # Generate unique 5-digit endings
    endings = random.sample(range(100000), count)

    codes = [
        prefix + f"{number:05d}"
        for number in endings
    ]

    await message.reply(
        "\n".join(codes)
    )
