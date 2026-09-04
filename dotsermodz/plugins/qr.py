# Version: 1.0 Beta
# ©️ 2025 DOTSERMODZ ALL RIGHTS RESERVED
# from dotsermodz.lib.download import fetch_qr, qr_del  
from importlib import resources
from dotsermodz import app
from pyrogram import  filters
import qrcode , os

@app.on_message(filters.command("qr"))
async def generate_qr(client, message):
    if len(message.command) < 2:
        await message.reply_text("Please provide text to generate QR code.\nUsage: `/qr your text`", quote=True)
        return
    text = " ".join(message.command[1:])
    img = qrcode.make(text)
    img.save(f"qr_{text}.png")
    await message.reply_photo(f"qr_{text}.png")
    os.remove(f"qr_{text}.png") 
    
 