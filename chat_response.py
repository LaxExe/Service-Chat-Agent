from openai import OpenAI
from dotenv import load_dotenv
import requests
import json
from datetime import datetime

load_dotenv()
import os

api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.sambanova.ai/v1"
)

Message_based_of_history = """ You will be given a chat history in JSON format. Your task is to provide helpful customer service responses. You should directly communicate with the customer. 

IMPORTANT: Keep your response under 200 characters as this will be sent via WhatsApp. Be concise and helpful. Focus on addressing the customer's most recent message while being aware of the conversation context. """

def serialize_datetime(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {k: serialize_datetime(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [serialize_datetime(item) for item in obj]
    return obj

def make_message(chat_history):
    serialized_history = serialize_datetime(chat_history)
    
    print(f"Sending to AI: {len(serialized_history.get('messages', []))} messages")
    if serialized_history.get('messages'):
        print(f"Last message in history: {serialized_history['messages'][-1].get('body', 'No body')}")
    
    message = client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "user",
                    "content": Message_based_of_history + json.dumps(serialized_history, indent=2)
                }
            ]
        )
    
    ai_response = message.choices[0].message.content.strip()
    print(f"AI generated: {ai_response}")
    return ai_response

def create_message(phone_number, chat_history):
    try:
        print(f"Processing {len(chat_history.get('messages', []))} messages for {phone_number}")
        if chat_history.get('messages'):
            latest_msg = chat_history['messages'][-1]
            print(f"Latest message: {latest_msg.get('body', 'No body')}")
        
        ai_response = make_message(chat_history)
        
        max_length = 1500
        if len(ai_response) > max_length:
            ai_response = ai_response[:max_length] + "..."
            print(f"Message truncated to {max_length} characters")
        
        if not phone_number.startswith('whatsapp:'):
            whatsapp_phone = f'whatsapp:{phone_number}'
        else:
            whatsapp_phone = phone_number
        
        # Use the send_whatsapp_message function directly
        from chat_management import send_whatsapp_message
        success, twilio_sid = send_whatsapp_message(whatsapp_phone, ai_response)
        
        if success:
            print(f"AI message sent successfully to {phone_number}")
            print(f"Message: {ai_response[:50]}...")
            print(f"Twilio SID: {twilio_sid}")
            return True
        else:
            print(f"Failed to send message to {phone_number}")
            return False
        
    except Exception as e:
        print(f"Error in create_message: {e}")
        return False