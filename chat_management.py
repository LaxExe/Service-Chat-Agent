from pymongo import MongoClient, ASCENDING
import os
from dotenv import load_dotenv

load_dotenv()

# Database connection
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["ServiceDeckDB"]  
messages = db["messages"]
chats = db["chats"]

def get_chat_dictionary(phone_number):
    """Extract entire chat history for a phone number and return as dictionary"""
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

        print(f"Chat for {phone_number}:")
        print(f"Total messages: {chat_dictionary['message_count']}")
        for message in chat_dictionary['messages']:
            print(f"[{message['direction']}] {message['role']}: {message['body']}")

        
        return chat_dictionary
        
    except Exception as e:
        print(f"Error extracting chat for {phone_number}: {e}")
        return None