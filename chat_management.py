from pymongo import MongoClient, ASCENDING
import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["ServiceDeckDB"]  
messages = db["messages"]
chats = db["chats"]

def send_whatsapp_message(to_phone, message_body):
    try:
        from twilio.rest import Client
        
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        twilio_phone = os.getenv('TWILIO_WHATSAPP_NUMBER')
        
        if not all([account_sid, auth_token, twilio_phone]):
            print("Error: Missing Twilio credentials in environment variables")
            return False, None
        
        client = Client(account_sid, auth_token)
        
        if not to_phone.startswith('whatsapp:'):
            to_phone = f'whatsapp:{to_phone}'
        
        message = client.messages.create(
            body=message_body,
            from_=twilio_phone,
            to=to_phone
        )
        
        print(f"WhatsApp message sent successfully. SID: {message.sid}")
        return True, message.sid
        
    except Exception as e:
        print(f"Error sending WhatsApp message: {e}")
        return False, None

def get_chat_dictionary(phone_number):
    try:
        chat = chats.find_one({
            "channel": "whatsapp",
            "userPhone": phone_number
        })
        
        if not chat:
            return None
        
        chat_id = str(chat["_id"])

        chat_messages = list(messages.find(
            {"chatId": chat_id},
            {"_id": 0} 
        ).sort("createdAt", ASCENDING))
        
        chat_dictionary = {
            "phone_number": phone_number,
            "chat_id": chat_id,
            "message_count": len(chat_messages),
            "messages": chat_messages
        }
        
        return chat_dictionary
        
    except Exception as e:
        print(f"Error extracting chat for {phone_number}: {e}")
        return None