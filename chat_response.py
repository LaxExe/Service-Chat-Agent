from app import send_whatsapp_message
from openai import OpenAI
from dotenv import load_dotenv
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

import os
import json

"""This is a test file!"""


load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.sambanova.ai/v1"
)

Message_based_of_history = """ You will be give a chat history in JSON format. Your task is to ensure that the customer is satisfied with the service provided. """

def make_message(chat_history):

    message = client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "user",
                    "content": Message_based_of_history + json.dumps(chat_history, indent=2)
                }
            ]
        )
    
    message = message.choices[0].message.content.strip()

    return message



def create_message(phone_number, chat_history):
    """Create a message to send to the user based on chat history."""
    set_message = make_message(chat_history)


    result = send_whatsapp_message(phone_number, set_message)
    return result