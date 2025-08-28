from pymongo import MongoClient, ASCENDING
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["ServiceDeckDB"]  
messages = db["messages"]
chats = db["chats"]


api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.sambanova.ai/v1"
)



import os
import json

def create_chat_summary(phone_number, chat_history):
    print("\n\nCheck triggerd\n\n")
    message_count = len(chat_history)
    if message_count % 6 == 0 and message_count != 0: # This may not always be accurate, consider a time-based trigger(we got ot fix this later))
        print("\n\nCheck success\n\n")

        summary_json = """
        {
          "phone_number": "123-456-7890",
          "total_messages": 0,
          "conversation_title": "Billing Issue Complaint",
          "chat_summary": "The customer expressed frustration regarding unexpected charges on their bill. The service provider explained the charges and offered a resolution.",
          "conversation_details": {
              "sentiment": "negative",
              "main_topic": "billing",
              "is_complaint": true,
              "resolution_status": "resolved",
              "customer_satisfaction_guess": "neutral",
              "keywords": ["billing", "charges", "refund"]
          },
          "context": {
              "first_messages": [
                  "Hi, I just noticed an extra charge on my bill.",
                  "Can you explain why this is there?",
                  "I wasn’t told about this fee before."
              ]
          },
          "stats": {
              "messages_sent_by_customer": 0,
              "messages_sent_by_agent": 0 - look for the roles in the messages, that may help to identify the customer messages vs agent messages
          },
          "last_message_time": "2025-08-28 12:00:00"
        }
        """

        summary_prompt = f"You will be given a phone number and a list of chat messages between a customer and a service agent. Your task is to create a concise summary of the conversation, including key details such as sentiment, main topics discussed, and any resolutions offered. The summary should be in JSON format with the following structure:\n\n{summary_json}\n\nEnsure that the JSON is properly formatted and includes all required fields. If certain information is not available from the chat history, make reasonable assumptions based on the context of the conversation.\n\nPhone Number: {phone_number}\nChat Messages: {chat_history}\n\nProvide only the JSON output without any additional text or explanations."

        ai_summary_response = client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "user",
                    "content": summary_prompt
                }
            ]
        )

        ai_summary_response = ai_summary_response.choices[0].message.content.strip()
        ai_summary_response = clean_ai_response(ai_summary_response)

        print(f"AI Summary Response: {ai_summary_response}\n\n")

        try: # this was incorrect make sure to add this, it was missing
            summary_data = json.loads(ai_summary_response)
        except json.JSONDecodeError: # good practice to handle JSON errors
            raise ValueError("AI did not return valid JSON")

        os.makedirs("Chat_Summaries", exist_ok=True)

        filename = f"Chat_Summaries/chat_summary_{phone_number}.json"

        with open(filename, "w", encoding="utf-8") as f:
            json.dump(summary_data, f, indent=4, ensure_ascii=False)

        return filename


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
    

def clean_ai_response(response_text: str) -> str:
    text = response_text.strip()
    if text.startswith("```"):
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1:]
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()