import os
from google import genai

os.environ["GOOGLE_API_KEY"] = "AIzaSyCkH0DDZkD4U3zEn8JksBji3HHvkTl9qRw"
client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])

print("Modèles disponibles :")
for m in client.models.list():
    print(f"- {m.name}")
