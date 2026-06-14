import logging
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from groq import Groq

# Configuration
TELEGRAM_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"
GROQ_API_KEY = "YOUR_GROQ_API_KEY"
SHEET_NAME = "Dental Bot"

# Google Sheets setup
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)
sheet = client.open(SHEET_NAME)
bookings_sheet = sheet.worksheet("Bookings")
memory_sheet = sheet.worksheet("Memory")

# Groq setup
groq_client = Groq(api_key=GROQ_API_KEY)

SYSTEM_PROMPT = """You are a friendly booking assistant for Demo Dental Clinic.

Services and prices:
Checkup: 300 rupees
Teeth Cleaning: 500 rupees
Filling: 800 rupees
Root Canal: 3000 rupees
Whitening: 1500 rupees

Clinic hours: Monday to Saturday, 10am to 7pm.

Collect patient name, service, date and time through friendly conversation.

When patient confirms appointment reply with this message:
Your appointment is confirmed!
Name: [name]
Service: [service]
Price: [price] rupees
Date: [date]
Time: [time]
We look forward to seeing you at Demo Dental Clinic!

Then on a new line add exactly:
CONFIRMED|[name]|[service]|[price]|[date]|[time]

For all other messages reply normally and keep collecting missing details."""

logging.basicConfig(level=logging.INFO)

def get_conversation_history(chat_id):
    records = memory_sheet.get_all_records()
    history = []
    for record in records:
        if str(record["Chat ID"]) == str(chat_id):
            history.append({
                "role": record["Role"],
                "content": record["Message"]
            })
    return history

def save_message(chat_id, role, message):
    memory_sheet.append_row([str(chat_id), role, message])

def save_booking(name, service, price, date, time):
    bookings_sheet.append_row([name, service, price, date, time, "Pending"])

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    user_message = update.message.text

    save_message(chat_id, "user", user_message)
    history = get_conversation_history(chat_id)

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages
    )

    bot_reply = response.choices[0].message.content
    save_message(chat_id, "assistant", bot_reply)

    if "CONFIRMED|" in bot_reply:
        parts = bot_reply.split("CONFIRMED|")[1].strip().split("|")
        if len(parts) == 5:
            save_booking(parts[0], parts[1], parts[2], parts[3], parts[4])
        clean_reply = bot_reply.split("CONFIRMED|")[0].strip()
        await update.message.reply_text(clean_reply)
    else:
        await update.message.reply_text(bot_reply)

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()