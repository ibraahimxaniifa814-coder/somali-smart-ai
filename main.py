
import os
import requests
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    message = update.message.text
    if message.startswith("/"):
        return

    await update.message.reply_text(
        "Salaan! Waxaan ahay Somali Smart AI. "
        "Weli waxaa la ii diyaarinayaa inaan su'aalaha ka jawaabo."
    )

app = Application.builder().token(TOKEN).build()
app.add_handler(MessageHandler(filters.TEXT, reply))
app.run_polling()
