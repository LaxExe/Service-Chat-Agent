from openai import OpenAI
from dotenv import load_dotenv
import requests
import json
from datetime import datetime
from chat_management import send_whatsapp_message, create_chat_summary
load_dotenv()
import os

api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.sambanova.ai/v1"
)

# Keep the find_requirements function strict for accurate file selection
find_requirment_prompt = """ You will analyze the chat history and determine which files from the Master JSON are needed to respond to the customer's message.

CRITICAL: You must ONLY return a Python list of file names. NO explanations, NO text, NO formatting - ONLY the list.

Example correct response: ["company_information", "services", "contact_info"]

DO NOT include .json extensions. DO NOT add any other text or explanations."""

def serialize_datetime(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {k: serialize_datetime(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [serialize_datetime(item) for item in obj]
    return obj



def find_requirment(chat_history, options):
    serialized_history = serialize_datetime(chat_history)
    
    print(f"Sending to AI: {len(serialized_history.get('messages', []))} messages")
    if serialized_history.get('messages'):
        print(f"Last message in history: {serialized_history['messages'][-1].get('body', 'No body')}")

    # Convert options to string if it's a dictionary
    options_str = json.dumps(options, indent=2) if isinstance(options, dict) else str(options)

    # Keep this AI call strict for accurate file selection
    requirments = client.chat.completions.create(
        model="Meta-Llama-3.1-8B-Instruct",
        messages=[
            {
                "role": "user",
                "content": f"""Customer's latest message: "{serialized_history['messages'][-1]['body'] if serialized_history.get('messages') else 'No message'}"

                    Available files: {options_str}

                    Select files based on the customer's question:

                    Return ONLY the list likethis with file names without the .json extension, find the clossest files from the original list that can help the user out, make sure to match exactly the file names from the list of available files:

                    provide no further explanation on why you selected the files, just return the list with the closest files that can be used to help the user out(do not provide navigation).

                    Sample Output: ["company_information", "services"]
                    """

            }
        ]
    )

    Requirment = requirments.choices[0].message.content.strip()
    print(f"Raw AI requirement response: '{Requirment}'")

    # Clean up the response - remove any extra text and extract just the list
    import re
    
    # Try to find a list pattern in the response
    list_pattern = r'\[([^\]]+)\]'
    match = re.search(list_pattern, Requirment)
    
    if match:
        list_content = match.group(1)
        # Parse the list content
        try:
            # Clean up and split the content
            items = [item.strip().strip('"').strip("'") for item in list_content.split(',')]
            Requirment_list = [item for item in items if item]  # Remove empty items
        except:
            Requirment_list = ["navigation"]  # Fallback
    else:
        # If no list found, try to parse as JSON directly
        try:
            Requirment_list = json.loads(Requirment.replace("'", '"'))
            if not isinstance(Requirment_list, list):
                Requirment_list = [Requirment_list]
        except:
            # Ultimate fallback
            Requirment_list = ["navigation"]
    
    print(f"Final requirement list: {Requirment_list}")

    # Load the requested files directly from the memories folder
    data_to_use = {}
    memories_folder = "memories"
    
    print(f"Looking for files in {memories_folder} folder...")
    
    try:
        # Check what files are available in the memories folder
        if os.path.exists(memories_folder):
            available_files = [f.replace('.json', '') for f in os.listdir(memories_folder) if f.endswith('.json')]
            print(f"Available files in memories folder: {available_files}")
        else:
            print(f"Memories folder '{memories_folder}' not found")
            available_files = []
        
        for req in Requirment_list:
            json_filename = f"{req}.json"
            file_path = os.path.join(memories_folder, json_filename)
            
            if os.path.exists(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        file_content = json.load(f)
                        # Convert the JSON content to string for the AI
                        data_to_use[req] = json.dumps(file_content, indent=2) if isinstance(file_content, (dict, list)) else str(file_content)
                        print(f"Successfully loaded {json_filename}")
                except Exception as e:
                    print(f"Error reading {json_filename}: {e}")
            else:
                print(f"File {json_filename} not found in {memories_folder}")
        
        # If no files were loaded, try to load any available file as fallback
        if not data_to_use and available_files:
            fallback_file = available_files[0]
            fallback_path = os.path.join(memories_folder, f"{fallback_file}.json")
            try:
                with open(fallback_path, 'r', encoding='utf-8') as f:
                    file_content = json.load(f)
                    data_to_use[fallback_file] = json.dumps(file_content, indent=2) if isinstance(file_content, (dict, list)) else str(file_content)
                    print(f"Using fallback file: {fallback_file}.json")
            except Exception as e:
                print(f"Error reading fallback file {fallback_file}.json: {e}")
                
    except Exception as e:
        print(f"Error accessing memories folder: {e}")
    
    # Final fallback if no data was loaded
    if not data_to_use:
        data_to_use = {"fallback": "I'm here to help you with any questions you may have. Please let me know how I can assist you."}
        print("No data files found, using fallback response")

    # Convert the data_to_use to a string format for the AI
    data_to_use_str = json.dumps(data_to_use, indent=2)
    print(f"Data being sent to AI: {len(data_to_use_str)} characters")
 
    # Relaxed AI call for natural customer service responses
    message_response = client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "system",
                    "content": """You are a friendly customer service representative for Oakville Windows and Doors. 
                    
                    Keep responses SHORT and conversational - aim for 1-3 sentences maximum.
                    Be helpful and direct. Answer the specific question asked.
                    
                    For WhatsApp, people prefer quick, easy-to-read messages."""
                },
                {
                    "role": "user",
                    "content": f"""Customer asked: "{serialized_history['messages'][-1]['body'] if serialized_history.get('messages') else 'No message'}"

                        Company info: {data_to_use_str}

                        Give a SHORT, direct answer (1-3 sentences max). Be friendly but concise."""
                }
            ]
        )
    

    message = message_response.choices[0].message.content.strip()
    print(f"Final AI response: '{message}'")

    print(f"AI generated: {message}")
    return message

def create_message(phone_number, chat_history):
    try:
        print(f"Processing {len(chat_history.get('messages', []))} messages for {phone_number}")
        if chat_history.get('messages'):
            latest_msg = chat_history['messages'][-1]
            print(f"Latest message: {latest_msg.get('body', 'No body')}")

        with open("memories/Master_Json.json", 'r', encoding='utf-8') as f:
            master_json = json.load(f)
        
        ai_response = find_requirment(chat_history, master_json)
        
        # Keep messages short for WhatsApp - people prefer quick responses
        max_length = 300  # Much shorter for better WhatsApp experience
        if len(ai_response) > max_length:
            ai_response = ai_response[:max_length] + "..."
            print(f"Message truncated to {max_length} characters")
        
        if not phone_number.startswith('whatsapp:'):
            whatsapp_phone = f'whatsapp:{phone_number}'
        else:
            whatsapp_phone = phone_number
        

        create_chat_summary(phone_number, chat_history)

        # Use the send_whatsapp_message function directly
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