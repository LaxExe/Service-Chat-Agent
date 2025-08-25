import os
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from flask import Flask, request, jsonify, current_app
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError
from datetime import datetime, timezone
from dotenv import load_dotenv
from chat_management import get_chat_dictionary

load_dotenv()

app = Flask(__name__)
latest_phone_number = None
latest_phones = {}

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
        
        # Drop the problematic index first if it exists
        try:
            messages.drop_index([("providerMsgId", ASCENDING)])
            print("Dropped old providerMsgId index")
        except:
            pass  # Index might not exist
        
        # Create new index that only applies to non-null providerMsgId values
        messages.create_index(
            [("providerMsgId", ASCENDING)], 
            unique=True, 
            partialFilterExpression={"providerMsgId": {"$ne": None}}
        )
        
        print("MongoDB indexes created successfully")

    except Exception as e:
        print(f"Warning: Could not create indexes: {e}")

@app.route("/latest-phones", methods=["GET"])
def get_latest_phones():
    """Get all latest phone numbers that sent messages"""
    return jsonify({
        "phones": list(latest_phones.keys()),
        "details": latest_phones
    }), 200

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

def store_bot_message(chat_id, bot_response, customer_phone, twilio_message_sid=None):
    """Store bot's outbound message in database"""
    bot_message = {
        "chatId": chat_id,
        "direction": "outbound",     # Bot sending to customer
        "role": "bot",               # Bot role
        "body": bot_response,        # What bot actually sent
        "providerMsgId": twilio_message_sid or f"bot_{uuid.uuid4().hex}",  # Use Twilio SID if available
        "from": "bot",               # Bot identifier
        "to": customer_phone,        # Customer's phone
        "createdAt": now_utc(),      # When bot sent it
        "meta": {
            "messageType": "bot_reply",
            "storedAt": now_utc(),
            "twilioSid": twilio_message_sid
        }
    }
    
    try:
        messages.insert_one(bot_message)
        print(f"Bot message stored: {bot_response[:50]}...")
        return True
    except Exception as e:
        print(f"Error storing bot message: {e}")
        return False

def message_already_processed(message_sid):
    """Check if we've already processed this message"""
    return messages.find_one({"providerMsgId": message_sid}) is not None

@app.route("/webhook", methods=["POST"])
def webhook():
   global latest_phone_number
   
   data = request.form.to_dict()
   from_number = data.get("From", "")
   message_sid = data.get("MessageSid", "")
   
   # Check if we've already processed this message (Twilio retry)
   if message_already_processed(message_sid):
       print(f"Message already processed: {message_sid}")
       return jsonify({"status": "already_processed", "message_sid": message_sid}), 200
   
   # Store the latest sender number globally
   latest_phone_number = strip_whatsapp_prefix(from_number)
   current_app.last_sender = latest_phone_number
   
   # Extract message data
   to_number = data.get("To", "")
   body = data.get("Body", "")
   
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
       return jsonify({"status": "duplicate", "message_sid": message_sid}), 200
   
   # Store a placeholder bot message that will be replaced by AI
   user_phone = strip_whatsapp_prefix(from_number)
   placeholder_response = f"Thanks for your message: '{body}'. How can I help you today?"
   
   # Store placeholder with special marker
   placeholder_id = f"placeholder_{uuid.uuid4().hex}"
   store_bot_message(chat_id, placeholder_response, user_phone, placeholder_id)
   
   print(f"New message from {latest_phone_number}: {body}")
   print(f"Placeholder response stored with ID: {placeholder_id}")
   
   return jsonify({
       "status": "stored", 
       "chat_id": chat_id,
       "placeholder_id": placeholder_id
   }), 200

@app.route("/latest-phone", methods=["GET"])
def get_latest_phone():
    """Get the latest phone number that sent a message"""
    return jsonify({"phone_number": latest_phone_number}), 200

@app.route("/chat/<phone_number>/dictionary", methods=["GET"])
def get_chat_as_dictionary(phone_number):
    """Get chat as dictionary format for a specific phone number"""
    try:
        chat_dict = get_chat_dictionary(phone_number)
        if chat_dict:
            return jsonify(chat_dict), 200
        else:
            return jsonify({"error": "Chat not found"}), 404
    except Exception as e:
        return jsonify({"error": f"Error getting chat dictionary: {str(e)}"}), 500

def send_whatsapp_message(to_phone, message_body):
   """Send a WhatsApp message via Twilio"""
   try:
       from twilio.rest import Client
       
       # Get Twilio credentials from environment variables
       account_sid = os.getenv('TWILIO_ACCOUNT_SID')
       auth_token = os.getenv('TWILIO_AUTH_TOKEN')
       twilio_phone = os.getenv('TWILIO_WHATSAPP_NUMBER')  # e.g., 'whatsapp:+14155238886'
       
       if not all([account_sid, auth_token, twilio_phone]):
           print("Error: Missing Twilio credentials in environment variables")
           return False, None
       
       client = Client(account_sid, auth_token)
       
       # Ensure phone number has whatsapp: prefix
       if not to_phone.startswith('whatsapp:'):
           to_phone = f'whatsapp:{to_phone}'
       
       # Send message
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

@app.route("/bot/send", methods=["POST"])
def bot_send_message():
    """Endpoint for sending bot messages and storing them properly"""
    try:
        data = request.json
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        chat_id = data.get("chat_id")
        bot_response = data.get("message")
        customer_phone = data.get("customer_phone")
        replace_placeholder = data.get("replace_placeholder", False)
        
        # Validate required fields
        if not all([chat_id, bot_response, customer_phone]):
            return jsonify({"error": "Missing required fields: chat_id, message, customer_phone"}), 400
        
        # If replacing placeholder, find and delete the most recent placeholder message
        if replace_placeholder:
            placeholder_deleted = messages.delete_one({
                "chatId": chat_id,
                "direction": "outbound",
                "role": "bot",
                "providerMsgId": {"$regex": "^placeholder_"}
            })
            if placeholder_deleted.deleted_count > 0:
                print(f"Replaced placeholder message in chat {chat_id}")
        
        # Send message via Twilio first
        success, twilio_sid = send_whatsapp_message(customer_phone, bot_response)
        
        if success:
            # Store the message with Twilio SID
            if store_bot_message(chat_id, bot_response, customer_phone.replace('whatsapp:', ''), twilio_sid):
                return jsonify({
                    "status": "sent_and_stored", 
                    "chat_id": chat_id,
                    "twilio_sid": twilio_sid,
                    "replaced_placeholder": replace_placeholder
                }), 200
            else:
                return jsonify({"error": "Message sent but failed to store in database"}), 500
        else:
            return jsonify({"error": "Failed to send message via Twilio"}), 500
            
    except Exception as e:
        print(f"Error in bot send endpoint: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/bot/reply", methods=["POST"])
def bot_reply():
    """Endpoint for storing bot replies from external systems (DEPRECATED - use /bot/send)"""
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
    app.run(port=5000)