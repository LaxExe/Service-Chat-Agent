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
    """Convert datetime objects to ISO format strings for JSON serialization"""
    if isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {k: serialize_datetime(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [serialize_datetime(item) for item in obj]
    return obj

def make_message(chat_history):
    # Serialize datetime objects before converting to JSON
    serialized_history = serialize_datetime(chat_history)
    
    message = client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "user",
                    "content": Message_based_of_history + json.dumps(serialized_history, indent=2)
                }
            ]
        )
    
    message = message.choices[0].message.content.strip()
    return message

def create_message(phone_number, chat_history):
    """Create and send a message to the user based on chat history."""
    try:
        # Generate AI response
        ai_response = make_message(chat_history)
        
        # Truncate message if it's too long for WhatsApp (1600 char limit)
        max_length = 1500  # Leave some buffer
        if len(ai_response) > max_length:
            ai_response = ai_response[:max_length] + "..."
            print(f"Message truncated to {max_length} characters")
        
        # Prepare data for the API call
        chat_id = chat_history.get('chat_id')
        
        # Make sure phone number has whatsapp: prefix for sending
        if not phone_number.startswith('whatsapp:'):
            whatsapp_phone = f'whatsapp:{phone_number}'
        else:
            whatsapp_phone = phone_number
        
        # Call the Flask API to send and store the message, replacing the placeholder
        api_url = "http://localhost:5000/bot/send"
        payload = {
            "chat_id": chat_id,
            "message": ai_response,
            "customer_phone": whatsapp_phone,
            "replace_placeholder": True  # This will replace the default message
        }
        
        response = requests.post(api_url, json=payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"AI message sent and stored successfully to {phone_number}")
            print(f"Message: {ai_response[:50]}...")
            print(f"Twilio SID: {result.get('twilio_sid', 'N/A')}")
            if result.get('replaced_placeholder'):
                print("✅ Replaced placeholder message with AI response")
            return True
        else:
            print(f"Failed to send message. Status: {response.status_code}")
            print(f"Error: {response.text}")
            return False
        
    except requests.exceptions.RequestException as e:
        print(f"Network error in create_message: {e}")
        return False
    except Exception as e:
        print(f"Error in create_message: {e}")
        return False