from flask import Flask, request, jsonify
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError
import hashlib
import os
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)


MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["ServiceDeckDB"]  
messages = db["messages"]
chats = db["chats"]  

def create_indexes():
    """Create required indexes on startup"""

    print ("Start")

    try:
        # Chats collection indexes
        chats.create_index(
            [("channel", ASCENDING), ("userPhone", ASCENDING)], 
            unique=True
        )
        chats.create_index([("lastUserTs", DESCENDING)])
        
        # Messages collection indexes
        messages.create_index([("chatId", ASCENDING), ("createdAt", ASCENDING)])
        messages.create_index([("providerMsgId", ASCENDING)], unique=True, sparse=True)
        
        print("MongoDB indexes created successfully")

    except Exception as e:

        print(f"Warning: Could not create indexes: {e}")

def strip_whatsapp_prefix(phone_with_prefix):
    """Remove 'whatsapp:' prefix from phone number"""
    if phone_with_prefix.startswith("whatsapp:"):
        return phone_with_prefix[9:]
    return phone_with_prefix

def now_utc():
    """Get current UTC timestamp"""
    return datetime.now(timezone.utc)

def ensure_chat(user_phone_raw):
    """Ensure a chat document exists for the user"""
    user_phone = strip_whatsapp_prefix(user_phone_raw)
    
    # Try to find existing chat
    chat = chats.find_one({
        "channel": "whatsapp",
        "userPhone": user_phone
    })
    
    if chat:
        # Update lastUserTs and updatedAt
        chats.update_one(
            {"_id": chat["_id"]},
            {
                "$set": {
                    "lastUserTs": now_utc(),
                    "updatedAt": now_utc()
                }
            }
        )
        return chat
    else:
        # Create new chat document
        new_chat = {
            "channel": "whatsapp",
            "userPhone": user_phone,
            "createdAt": now_utc(),
            "updatedAt": now_utc(),
            "lastUserTs": now_utc()
        }
        
        result = chats.insert_one(new_chat)
        new_chat["_id"] = result.inserted_id
        return new_chat

def store_bot_message(chat_id, bot_response, customer_phone):
    """Store bot's outbound message in database"""
    bot_message = {
        "chatId": chat_id,
        "direction": "outbound",     # Bot sending to customer
        "role": "bot",               # Bot role
        "body": bot_response,        # What bot actually sent
        "providerMsgId": None,       # No Twilio ID for outbound
        "from": "bot",               # Bot identifier
        "to": customer_phone,        # Customer's phone
        "createdAt": now_utc(),      # When bot sent it
        "meta": {
            "messageType": "bot_reply",
            "storedAt": now_utc()
        }
    }
    
    try:
        messages.insert_one(bot_message)
        print(f"Bot message stored: {bot_response[:50]}...")
        return True
    except Exception as e:
        print(f"Error storing bot message: {e}")
        return False

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.form.to_dict()
    
    # Extract message data
    from_number = data.get("From", "")
    to_number = data.get("To", "")
    body = data.get("Body", "")
    message_sid = data.get("MessageSid", "")
    
    # Ensure chat exists and get chat document
    chat = ensure_chat(from_number)
    chat_id = str(chat["_id"])
    
    # Create message document with proper structure
    message = {
        "chatId": chat_id,
        "direction": "inbound",
        "role": "user",
        "body": body,
        "providerMsgId": message_sid,  # Twilio MessageSid for duplicate prevention
        "from": from_number,
        "to": to_number,
        "createdAt": now_utc(),
        "meta": {
            "rawTimestamp": data.get("Timestamp") or data.get("DateSent")
        }
    }
    
    # Insert message (handle duplicates)
    try:
        messages.insert_one(message)
        print(f"Message stored: {message_sid}")
    except DuplicateKeyError:
        print(f"Duplicate message (Twilio retry): {message_sid}")
        # Message already exists, this is fine
    
    # Generate and store bot reply 
    user_phone = strip_whatsapp_prefix(from_number)
    bot_response = f"Thanks for your message: '{body}'. How can I help you today?"
    
    # Store bot's reply in same chat
    store_bot_message(chat_id, bot_response, user_phone)
    
    # TODO: Twilio send functionality
    # send_whatsapp_reply(to_number, bot_response)
    
    return jsonify({"status": "stored", "chat_id": chat_id}), 200

@app.route("/bot/reply", methods=["POST"])
def bot_reply():
    """Endpoint for storing bot replies from external systems"""
    try:
        data = request.json
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        chat_id = data.get("chat_id")
        bot_response = data.get("message")
        customer_phone = data.get("customer_phone")
        
        # Validate required fields
        if not all([chat_id, bot_response, customer_phone]):
            return jsonify({"error": "Missing required fields: chat_id, message, customer_phone"}), 400
        
        # Store bot message
        if store_bot_message(chat_id, bot_response, customer_phone):
            return jsonify({"status": "stored", "chat_id": chat_id}), 200
        else:
            return jsonify({"error": "Failed to store bot message"}), 500
            
    except Exception as e:
        print(f"Error in bot reply endpoint: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/chat/<phone_number>", methods=["GET"])
def get_chat(phone_number):
    """Get chat messages for a specific phone number (E.164 format)"""
    try:
        # Find chat by phone number
        chat = chats.find_one({
            "channel": "whatsapp",
            "userPhone": phone_number
        })
        
        if not chat:
            return jsonify({"error": "Chat not found"}), 404
        
        chat_id = str(chat["_id"])
        
        # Get messages for this chat, sorted by creation time
        chat_messages = list(messages.find(
            {"chatId": chat_id},
            {"_id": 0}  # Exclude MongoDB _id
        ).sort("createdAt", ASCENDING))
        
        # Convert ObjectId to string for JSON serialization
        for message in chat_messages:
            if "chatId" in message:
                message["chatId"] = str(message["chatId"])
        
        return jsonify({
            "chat_id": chat_id,
            "user_phone": phone_number,
            "channel": "whatsapp",
            "message_count": len(chat_messages),
            "messages": chat_messages
        }), 200
        
    except Exception as e:
        print(f"Error retrieving chat: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/chats", methods=["GET"])
def list_chats():
    """List all chats with basic info"""
    try:
        all_chats = list(chats.find(
            {},
            {
                "_id": 1,
                "userPhone": 1,
                "lastUserTs": 1,
                "createdAt": 1
            }
        ).sort("lastUserTs", DESCENDING))
        
        # Convert ObjectIds to strings and add message counts
        for chat in all_chats:
            chat["_id"] = str(chat["_id"])
            chat["messageCount"] = messages.count_documents({"chatId": chat["_id"]})
        
        return jsonify({
            "total_chats": len(all_chats),
            "chats": all_chats
        }), 200
        
    except Exception as e:
        print(f"Error listing chats: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/chat/<chat_id>/messages", methods=["GET"])
def get_chat_messages(chat_id):
    """Get all messages for a specific chat ID"""
    try:
        chat_messages = messages.find(
            {"chatId": chat_id},
            {"_id": 0}
        ).sort("createdAt", ASCENDING) 

        message_list = []
        for msg in chat_messages:

            if "createdAt" in msg:
                msg["createdAt"] = msg["createdAt"].isoformat()
            if "meta" in msg and "rawTimestamp" in msg["meta"]:
                msg["meta"]["rawTimestamp"] = str(msg["meta"]["rawTimestamp"])
            message_list.append(msg)

        return jsonify({
            "success": True,
            "chat_id": chat_id,
            "messages": message_list
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

if __name__ == "__main__":
    create_indexes()

    app.run(port=5000, debug=True)

