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

def create_requests(chat_history, update_data=None):
    
    # This function should create a folder with a JSON request file with the client name as the file name
    # Two Modes; create or append

    folder_path = os.path.join(os.getcwd(), "Requests")
    file_path = os.path.join(folder_path, "request.json")

    # Request Template
    request_template = {
        "Sender": None,
        "is_a_request": True,
        "client_name": None,
        "management_name": None,
        "project_title": None,
        "service_description": None,
        "budget": None,
        "category": None,
        "preferred_time": None,
        "preferred_day": None,
        "alternate_day": None,
        "preferred_arrival_time": None,
        "address": {
            "unit_number": None,
            "street_number": None,
            "street_name": None,
            "city": None,
            "province": None,
            "country": None,
            "postal_code": None
        }
    }

    # MODE 1: Create the JSON - triggered by a request initiation
    if not os.path.exists(file_path):
        os.makedirs(folder_path, exist_ok=True)
        with open(file_path, "w") as f:
            json.dump(request_template, f, indent=4)
        print("Created request.json with default values")
        return

    # MODE 2: Append to the existing JSON
    # Mode 2: APPEND / UPDATE (subsequent calls)
    with open(file_path, "r") as f:
        current_data = json.load(f)

    # Update existing values if update_data is provided
    if update_data:
        for key, value in update_data.items():
            if key in current_data:
                current_data[key] = value
            elif key in current_data["address"]:
                current_data["address"][key] = value

    # Save the updated data
    with open(file_path, "w") as f:
        json.dump(current_data, f, indent=4)

    print("Updated request.json successfully")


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
            Requirment_list = ["company_information"]
    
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
        # EXTRACT LATEST MESSAGE
        print(f"Processing {len(chat_history.get('messages', []))} messages for {phone_number}")
        if chat_history.get('messages'):
            latest_msg = chat_history['messages'][-1]
            print(f"Latest message: {latest_msg.get('body', 'No body')}")

        # OPEN MASTER JSON
        with open("memories/Master_Json.json", 'r', encoding='utf-8') as f:
            master_json = json.load(f)
        
        message_response = client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "user",
                    "content": f"""
        You are a classifier that labels a customer message as either 'support' or 'request'.

        User's message: {latest_msg.get('body', 'No body')}

        Rules:
        - Respond ONLY with 'support' or 'request'
        - A 'request' means the user is **asking the business to do something** (e.g., repair, replacement, booking, installation, delivery).
        - A 'support' means the user is **asking for information, clarification, or general help** (e.g., policies, hours, pricing, product details).
        - If unsure, default to 'support'.

        Do not explain. Return only one word.
        """
                }
            ],
            temperature=0,
        )

        identify_mode = message_response.choices[0].message.content.strip()
        print("IDENTIFY MODE:", identify_mode)

        # Once the Latest message has been identified, the workflow will examine if this message is entertaining a request
        # If it is a request, it will use create_request() function to override find_requirements() - (which generates a response)

        # Essentially it will toggle between the two modes of responding to the user. 

        # MODE 1: REQUEST MODE
        if identify_mode == "request":
            ai_response = create_requests(chat_history)
        
        # MODE 2: SUPPORT MODE
        elif identify_mode == "support":     
            ai_response = find_requirment(chat_history, master_json)
        
        else:
            identify_mode == "none"
        
        # Keep messages short for WhatsApp - people prefer quick responses
        max_length = 300  # Much shorter for better WhatsApp experience
        """
        if len(ai_response) > max_length:
            ai_response = ai_response[:max_length] + "..."
            print(f"Message truncated to {max_length} characters")
        """
        if not phone_number.startswith('whatsapp:'):
            whatsapp_phone = f'whatsapp:{phone_number}'
        else:
            whatsapp_phone = phone_number
        
        # Use the send_whatsapp_message function directly
        from chat_management import send_whatsapp_message
        success, twilio_sid = send_whatsapp_message(whatsapp_phone, identify_mode)
        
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