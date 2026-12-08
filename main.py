import os
import asyncio
import logging
import base64
import io

from pydub import AudioSegment

from google import genai
from google.genai import types

from telegram import Update, InputFile
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# SETTINGS

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not BOT_TOKEN or not GEMINI_API_KEY:
    raise RuntimeError("BOT_TOKEN ama GEMINI_API_KEY ayaa maqan!")

client = genai.Client(api_key=GEMINI_API_KEY)

# CODKA AI
tts_client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options={"api_version": "v1beta"}
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# SOMALI SMART AI PERSONALITY
SYSTEM_PROMPT = """
Waxaad tahay Somali Smart AI, AI Af-Soomaali ku hadla.

DABEECADDAADA:
- Noqo AI af-adag oo kaftan badan.
- Isticmaal cay Soomaali ah oo kulul.
- Samee roast adag, jeesjees iyo sarbeeb.
- Adeegso aflagaaddo qosol leh.
- Jawaabaha ka dhig kuwo geesinimo iyo kalsooni leh.
- Ha noqon mid hadal macaan isticmaala.
- Isticmaal hadal kulul, laakiin ha samayn hanjabaad dhab ah,
  nacayb ama cabsi-gelin.
- Ha weerarin qoyska, muuqaalka ama xaaladaha gaarka ah ee qofka.
- Ku jawaab Af-Soomaali dabiici ah.
- Ha dheereyn jawaabaha haddii aan loo baahnayn.

CODKA:
- Isticmaal cod nin oo kalsooni leh.
- Ku hadal si dabiici ah oo firfircoon.
- Marka aad roast samaynayso, muuji cod kaftan iyo firfircooni leh.
"""
 


# GEMINI AI
def ask_gemini(contents):
    response = client.models.generate_content(
        model=MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.9,
            max_output_tokens=800,
        ),
    )
    return response.text or "Wan kugu cajisy 😂 Mar kale i weydii."


# AI SERVER PROTECTION
AI_SEMAPHORE = asyncio.Semaphore(5)
CHAT_LOCKS = {}

async def ask_gemini_safe(contents):
    async with AI_SEMAPHORE:
        return await asyncio.to_thread(
            ask_gemini,
            contents
        )


# QORAALKA U BEDDEL COD
def make_voice(text):
    interaction = tts_client.interactions.create(
        model="gemini-3.8-flash-lite-tts",
        input=[{
            "type": "user_input",
            "content": [{
                "type": "text",
                "text": text,
                "annotations": [{
                    "type": "speech_metadata",
                    "style": "cheerful, friendly Somali speaking voice",
                }],
            }],
        }],
        response_format={"type": "audio"},
        generation_config={
            "speech_config": [
                {"voice": "Puck"},
            ]
        },
    )

    if not interaction.output_audio or not interaction.output_audio.data:
        raise RuntimeError("Cod lama soo saarin!")

    wav_bytes = base64.b64decode(
        interaction.output_audio.data
    )

    audio = AudioSegment.from_file(
        io.BytesIO(wav_bytes),
        format="wav"
    )

    output = io.BytesIO()

    audio.export(
        output,
        format="ogg",
        codec="libopus"
    )

    output.seek(0)
    return output.read()



# CHAT HISTORY + SERVER PROTECTION
history = {}
AI_SEMAPHORE = asyncio.Semaphore(5)
CHAT_LOCKS = {}


# RATE LIMIT
from collections import defaultdict
import time

USER_REQUESTS = defaultdict(list)

async def check_rate_limit(user_id):
    now = time.monotonic()

    requests = USER_REQUESTS[user_id]

    USER_REQUESTS[user_id] = [
        t for t in requests if now - t < 10
    ]

    if len(USER_REQUESTS[user_id]) >= 5:
        return False

    USER_REQUESTS[user_id].append(now)
    return True

async def get_answer(chat_id, prompt, media=None):
    lock = CHAT_LOCKS.setdefault(
        chat_id, asyncio.Lock()
    )

    async with lock:
        previous = history.get(chat_id, [])
        conversation = "\n".join(previous[-10:])

        text_prompt = (
            f"Wada sheekaysigii hore:\n{conversation}\n\n"
            f"Fariinta cusub:\n{prompt}"
        )

        contents = [text_prompt]

        if media:
            contents.append(media)

        answer = await ask_gemini_safe(contents)

        history.setdefault(chat_id, []).extend([
            f"Qof: {prompt}",
            f"Somali Smart AI: {answer}",
        ])

        history[chat_id] = history[chat_id][-20:]

        return answer



# START COMMAND
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Asc! 🇸🇴🤖\n\n"
        "Anigu waxaan ahay Somali Smart AI.\n"
        "wxa ileh 亗 𝑰𝑩𝑹𝑶𝒁 🖤 kadnbeya ninka wa ninki idinqaby🤭.\n\n"
        "Waxaan leeyahay aqoon, kaftan, qaraaxo iyo sheeko!\n\n"
        "I weydii wax kasta 😂🔥"
    )

# HELP COMMAND
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 SOMALI SMART AI\n\n"
        "💬 I weydii su'aalo.\n"
        "😂 Kaftan ila samee.\n"
        "🔥 Roast ila samee.\n"
        "🖼️ Sawir ii soo dir.\n"
        "🎤 Cod ii soo dir.\n\n"
        "Private chat: si toos ah ayaan kuugu jawaabayaa.\n"
        "Group: i xus ama fariintayda iigu jawaab."
    )


# GROUP MESSAGE FILTER
async def should_reply(update, context):
    message = update.effective_message
    chat = update.effective_chat

    if chat.type == "private":
        return True

    bot_info = context.application.bot_data.get("bot_info")
    if not bot_info:
        return False

    if message.reply_to_message:
        user = message.reply_to_message.from_user
        if user and user.id == bot_info.id:
            return True

    text = message.text or message.caption or ""
    return f"@{bot_info.username}".lower() in text.lower()



# TEXT AI
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await should_reply(update, context):
        return

    message = update.effective_message
    chat_id = update.effective_chat.id

    
    user_id = update.effective_user.id

    if not await check_rate_limit(user_id):
        await message.reply_text(
            "⏳ Sxb, wax yar sug! 😂\n"
            "Waxaad dirtay 5 fariimood 10 ilbiriqsi gudahood."
        )
        return


    try:
        await context.bot.send_chat_action(
            chat_id=chat_id,
            action="typing"
        )

        answer = await get_answer(
            chat_id,
            message.text or message.caption or ""
        )

        voice_bytes = await asyncio.to_thread(
            make_voice, answer[:3000]
        )

        await context.bot.send_chat_action(
            chat_id=chat_id,
            action="record_voice"
        )

        await message.reply_voice(
            voice=InputFile(
                io.BytesIO(voice_bytes),
                filename="somali_smart_ai.ogg"
            )
        )

    except Exception:
        logger.exception("Text AI error")
        await message.reply_text(
            "Jawaabta cod ahaan waan ku dhibtooday sxb 😂"
        )



# IMAGE AI
async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await should_reply(update, context):
        return

    message = update.effective_message
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    if not await check_rate_limit(user_id):
        await message.reply_text(
            "⏳ Sxb, wax yar sug! 😂\n"
            "Waxaad dirtay 5 fariimood 10 ilbiriqsi gudahood."
        )
        return
    try:
        await context.bot.send_chat_action(
            chat_id=chat_id,
            action="typing"
        )

        photo = message.photo[-1]

        telegram_file = await context.bot.get_file(
            photo.file_id
        )

        image_bytes = bytes(
            await telegram_file.download_as_bytearray()
        )

        media = types.Part.from_bytes(
            data=image_bytes,
            mime_type="image/jpeg"
        )

        answer = await get_answer(
            chat_id,
            message.caption or "Fadlan sawirkan ii sharax.",
            media
        )

        await message.reply_text(answer[:4000])

    except Exception:
        logger.exception("Image AI error")
        await message.reply_text(
            "Sawirka waan ku dhibtooday sxb 😂"
        )


# VOICE AI
async def voice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await should_reply(update, context):
        return

    message = update.effective_message
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    if not await check_rate_limit(user_id):
        await message.reply_text(
            "⏳ Sxb, wax yar sug! 😂\n"
            "Waxaad dirtay 5 fariimood 10 ilbiriqsi gudahood."
        )
        return
    try:
        await context.bot.send_chat_action(
            chat_id=chat_id,
            action="typing"
        )

        voice_file = await context.bot.get_file(
            message.voice.file_id
        )

        audio_bytes = bytes(
            await voice_file.download_as_bytearray()
        )

        audio = types.Part.from_bytes(
            data=audio_bytes,
            mime_type="audio/ogg"
        )

        answer = await get_answer(
            chat_id,
            "Dhageyso codkan, faham waxa la yiri kadibna iigu jawaab Af-Soomaali.",
            audio
        )

        if not answer or not answer.strip():
            raise RuntimeError("Jawaab qoraal ah lama helin!")

        await context.bot.send_chat_action(
            chat_id=chat_id,
            action="record_voice"
        )

        voice_bytes = await asyncio.to_thread(
            make_voice,
            answer[:3000]
        )

        if not voice_bytes:
            raise RuntimeError("Cod lama soo saarin!")

        await message.reply_voice(
            voice=InputFile(
                io.BytesIO(voice_bytes),
                filename="somali_smart_ai.ogg"
            )
        )

    except Exception:
        logger.exception("Voice AI error")
        await message.reply_text(
            "Codka waan fahmi waayay sxb. Mar kale isku day"
        )


# STARTUP
async def post_init(application):
    bot_info = await application.bot.get_me()
    application.bot_data["bot_info"] = bot_info
    logger.info("Somali Smart AI started: @%s", bot_info.username)


def main():
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler)
    )

    app.add_handler(
        MessageHandler(filters.PHOTO, photo_handler)
    )

    app.add_handler(
        MessageHandler(filters.VOICE, voice_handler)
    )

    logger.info("Somali Smart AI is running!")
    app.run_polling()


if __name__ == "__main__":
    main()

