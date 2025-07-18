import base64, json
from dotenv import load_dotenv
import os


load_dotenv()

with open("token.pickle", "rb") as f:
    b64_creds = base64.b64encode(f.read()).decode("utf-8")


print(b64_creds)



b64 = os.getenv("GOOGLE_OAUTH_TOKEN_B64")
decoded_json = json.loads(base64.b64decode(b64).decode())
print(decoded_json)