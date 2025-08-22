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



def company_name_logo(data, logos):

    company_name = client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "user",
                    "content": data + " from the above data, find out what is most likely the company name and return it, do not return any other information or formating, just the company name"
                }
            ]
        )
    
    company_name = company_name.choices[0].message.content.strip()
    
    logo = find_right_logo(logos, company_name)

    return {"company_name": company_name, "logo": logo}



find_logo = """You will be given a list of logo URLs and a company name. Your task is to determine which logo best represents the company based on the provided URLs and find the most appropriate logo. Output only the URL of the selected logo, with no extra text, explanation, or formatting. you must pick 1 of the logos fromt the list which will be given to you The company name is: """

def find_right_logo(logos, company_name):

    logo_options = ''.join(map(str, logos))

    response = client.chat.completions.create(
        model="Meta-Llama-3.1-8B-Instruct",
        messages=[
            {
                "role": "user",
                "content": find_logo + company_name +  logo_options
            }
        ]
    )

    return response.choices[0].message.content.strip()
