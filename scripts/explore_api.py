import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("BALLDONTLIE_API_KEY")
url = "https://api.balldontlie.io/nba/v1/games"
headers = {"Authorization": API_KEY}

response = requests.get(url, headers=headers)

print(response.status_code)

if response.status_code == 200:
    print(response.json())
else:
    print("Request failed:", response.text)