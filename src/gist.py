import requests
import json
import os
import socket
from datetime import datetime
from getmac import get_mac_address

from auths import *


headers = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json"
}

def fetch_vid_dict():
    response = requests.get(f"https://api.github.com/gists/{GIST_ID}", headers=headers)
    response.raise_for_status()
    content = response.json()["files"][GIST_FILENAME]["content"]
    return json.loads(content)

def update_vid_dict(new_data: dict):
    updated_content = json.dumps(new_data, indent=2)
    payload = {
        "files": {
            GIST_FILENAME: {
                "content": updated_content
            }
        }
    }
    response = requests.patch(f"https://api.github.com/gists/{GIST_ID}", headers=headers, json=payload)
    response.raise_for_status()
    return response.json()


def get_local_ip_outbound():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Connect to an external server (e.g., Google's DNS)
        s.connect(("8.8.8.8", 80))
        ip_address = s.getsockname()[0]
    finally:
        s.close()
    return ip_address



def add_history(user: str, account: str, request_type: str):
    log = {
        "user": user,
        "account": account,
        "request": request_type,
        "time": str(datetime.now()),
        "IP": get_local_ip_outbound(),
        "MAC": get_mac_address()
    }

    vid_dict = fetch_vid_dict()
    if "history" not in vid_dict:
        vid_dict["history"] = []
    vid_dict["history"].insert(0, log)
    update_vid_dict(vid_dict)

def fetch_vid_list(user: str, account: str):

    vid_dict = fetch_vid_dict()
    add_history(user, account, "FETCH")
    if user not in vid_dict:
        return []
    if account not in vid_dict[user]:
        return []
    return vid_dict[user][account]

def update_vid_list(user: str, account: str, posted: list[str]):

    vid_dict = fetch_vid_dict()
    add_history(user, account, "UPDATE")
    if user not in vid_dict:
        vid_dict[user] = {}
    if account not in vid_dict[user]:
        vid_dict[user][account] = []
    vid_dict[user][account] = posted
    update_vid_dict(vid_dict)
# Example usage
if __name__ == "__main__":
    added_videos = fetch_vid_dict()
    print("Video dict:", added_videos)
    print("✅ Gist updated!")