from flask import Flask, request, jsonify
import hashlib
import os
from twilio.rest import Client
from dotenv import load_dotenv
from pymongo import MongoClient


load_dotenv() 

account_sid = os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
twilio_whatsapp = os.getenv("TWILIO_WHATSAPP_NUMBER")

client = Client(account_sid, auth_token)

def send_whatsapp_message(to, body):
    message = client.messages.create(
        from_=twilio_whatsapp, 
        to=f"whatsapp:{to}",   
        body=body
    )
    return message.sid

app = Flask(__name__)

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["twilio_chat"]
messages = db["messages"]

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.form.to_dict()

    chat_id = hashlib.sha256(data.get("From", "").encode()).hexdigest()[:16]

    message = {
        "chat_id": chat_id,
        "from": data.get("From"),
        "to": data.get("To"),
        "body": data.get("Body"),
        "timestamp": data.get("Timestamp") or data.get("DateSent")
    }

    messages.insert_one(message)

    print("\n New Message:")
    for k, v in message.items():
        print(f"  {k}: {v}")

    return jsonify({"status": "received", "chat_id": message["chat_id"]}), 200

@app.route("/chat/<chat_id>", methods=["GET"])
def get_chat(chat_id):
    chat_messages = list(messages.find({"chat_id": chat_id}, {"_id": 0}))
    return jsonify({"chat_id": chat_id, "messages": chat_messages}), 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)

