import tempfile
from fastapi import File, Form, UploadFile
import requests
import json
import os
import socket
from datetime import datetime
from getmac import get_mac_address

from auths import *
from drive import upload_to_drive

PENDING_HISTORY = []

headers = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json"
}

class Gist():
    def __init__(self, gist_name: str):
        self.id = '' 
        self.filename = ''
        self.gist_name = gist_name
        if gist_name == "POSTED":
            self.id = POSTED_GIST_ID
            self.filename = POSTED_GIST_FILENAME
        elif gist_name == "HISTORY":
            self.id = HISTORY_GIST_ID
            self.filename = HISTORY_GIST_FILENAME
        elif gist_name == "SHORTS_QUEUE":
            self.id = SHORTS_QUEUE_GIST_ID
            self.filename = SHORTS_QUEUE_GIST_FILENAME
        
        self.url = f"https://api.github.com/gists/{self.id}"
    def fetch_dict(self):
        response = requests.get(self.url, headers=headers)
        response.raise_for_status()
        content = response.json()["files"][self.filename]["content"]
        return json.loads(content)
    def update_dict(self, new_data: dict):
        #print(f"Updating {self.gist_name} gist with {json.dumps(new_data, indent=4)}", flush=True)
        updated_content = json.dumps(new_data, indent=2)

        payload = {
            "files": {
                self.filename: {
                    "content": updated_content
                }
            }
        }
        response = requests.patch(self.url, headers=headers, json=payload)
        if response.status_code != 200:
            print(f"❌ Gist update failed with {response.status_code}: {response.text}")
        response.raise_for_status()
        return response.json()


def fetch_history_dict():
    return Gist("HISTORY").fetch_dict()

def update_history_dict(new_data: dict):
    return Gist("HISTORY").update_dict(new_data)
    

def fetch_vid_dict():
    return Gist("POSTED").fetch_dict()

def update_vid_dict(new_data: dict):
    return Gist("POSTED").update_dict(new_data)




def add_pending_history(entry: dict):
    PENDING_HISTORY.append(entry)

def flush_pending_history():
    if not PENDING_HISTORY:
        return
    print(f"⏱️ Flushing {len(PENDING_HISTORY)} history entries...", flush=True)
    history_dict = fetch_history_dict()
    if "history" not in history_dict:
        history_dict["history"] = []
    history_dict["history"] = PENDING_HISTORY + history_dict["history"]
    update_history_dict(history_dict)
    PENDING_HISTORY.clear()

def add_history(user: str, account: str, request_type: str, ip: str, mac: str, session_id: str):
    log = {
        "user": user,
        "account": account,
        "request": request_type,
        "time": str(datetime.now()),
        "IP": ip,
        "MAC": mac,
        "sessionID": session_id
    }
    add_pending_history(log)



def fetch_vid_list(user: str, account: str):

    vid_dict = fetch_vid_dict()
    
    if user not in vid_dict:
        return []
    if account not in vid_dict[user]:
        return []
    return vid_dict[user][account]

def update_vid_list(user: str, account: str, posted: list[str]):

    vid_dict = fetch_vid_dict()
    
    if user not in vid_dict:
        vid_dict[user] = {}
    if account not in vid_dict[user]:
        vid_dict[user][account] = []
    vid_dict[user][account] = posted
    update_vid_dict(vid_dict)


def short_to_gist(new_entry: dict):
    print("➡️ Entering short_to_gist()", flush=True)
    gist = Gist("SHORTS_QUEUE")
    try:
        response = requests.get(gist.url, headers=headers)
        response.raise_for_status()
        content = response.json()["files"][gist.filename]["content"]
        print("📄 Fetched content from gist", flush=True)
    except Exception as e:
        print(f"❌ Error fetching gist: {e}", flush=True)
        return

    try:
        data = json.loads(content)
        print("✅ Successfully parsed JSON", flush=True)
    except json.JSONDecodeError:
        print("⚠️ JSON was invalid, starting with empty list", flush=True)
        data = []

    if not isinstance(data, list):
        print("⚠️ Data is not a list, resetting to empty list", flush=True)
        data = []

    data.append(new_entry)
    data.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

    # This call should trigger the print you're missing
    gist.update_dict(data)
    print("✅ short_to_gist complete", flush=True)
    

def clear_gists():
    for name in ["POSTED", "HISTORY","SHORTS_QUEUE"]:
        print(f"clearing gist {name}")
        Gist(name).update_dict({})
    
    
    
