from datetime import timezone

from gemini import router as gemini_router
from drive import *
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel
from typing import List
from reddit import *  # assuming your scrape_sub is here
from gemini import *
from gist import *
import threading
import time


app = FastAPI()

SESSIONS = {}


app.include_router(gemini_router)
def verify_admin_key(x_api_key: str = Header(...)):
    if x_api_key != ADMIN_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")

class VidListRequest(BaseModel):
    user: str
    account: str
    posted: List[str]


class ScrapeRequest(BaseModel):
    subreddit: str
    config: dict
    sort: str = "hot"
    top_within: str = "day"


class SubredditRequest(BaseModel):
    name: str
def log_request(session_id: str, request_type: str):
    meta = SESSIONS.get(session_id)
    if not meta:
        return
    log = {
        "user": meta["user"],
        "account": meta["account"],
        "request": request_type,
        "time": str(datetime.now()),
        "IP": meta["ip"],
        "MAC": meta["mac"],
        "sessionID": session_id,
    }
    add_pending_history(log)

def start_flushing_thread():
    def flush_loop():
        while True:
            time.sleep(60)  # wait 60 seconds
            try:
                flush_pending_history()
            except Exception as e:
                print(f"❌ Error flushing history: {e}", flush=True)

    t = threading.Thread(target=flush_loop, daemon=True)
    t.start()

# Start the background thread when FastAPI launches
start_flushing_thread()
@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/init_session")
def init_session_endpoint(
    user: str = Form(...),
    account: str = Form(...),
    ip: str = Form(...),
    mac: str = Form(...),
    session_id: str = Form(...)
):
    SESSIONS[session_id] = {
        "user": user,
        "account": account,
        "ip": ip,
        "mac": mac,
    }
    return {"status": "session initialized"}

@app.get("/fetch_vid_list")
def fetch_vid_list_endpoint(session_id: str):
    log_request(session_id, "fetch_vid_list")
    meta = SESSIONS.get(session_id)
    return fetch_vid_list(meta["user"], meta["account"])  

@app.post("/update_vid_list")
def update_vid_list_endpoint(
    data: VidListRequest,
    session_id: str = Query(...)
):
    log_request(session_id, "update_vid_list")
    meta = SESSIONS.get(session_id)
    update_vid_list(meta["user"], meta["account"], data.posted)
    return {"status": "success"}
@app.post("/scrape_sub")
def scrape_sub_endpoint(
    subreddit: str = Form(...),
    config: str = Form(...),
    sort: str = Form("hot"),
    top_within: str = Form("day"),
    session_id: str = Form(...)
):
    log_request(session_id, "scrape_sub")
    config_dict = json.loads(config)
    videos = scrape_sub(subreddit, config_dict, sort, top_within)
    return {"videos": videos}

@app.post("/is_valid_subreddit")
def is_valid_subreddit_endpoint(name: str = Form(...), session_id: str = Form(...)):
    log_request(session_id, "is_valid_subreddit")
    r = praw.Reddit(client_id=REDDIT_CLIENT_ID, client_secret=REDDIT_CLIENT_SECRET, user_agent=REDDIT_USER_AGENT)
    return {"valid": is_valid_subreddit(r, name)}

@app.get("/")
def read_root():
    return {"message": "Scraper backend is running"}






@app.post("/store_short")
def store_short_endpoint(
    gemini_output: str = Form(...),
    mp4: UploadFile = File(...),
    folder_id: str = Form("[]"),
    session_id: str = Form(...)
):

    try:
        folder_path = json.loads(folder_id)
        assert isinstance(folder_path, list), "folder_id must be a list"
        resolved_folder_id = get_or_create_nested_folder(folder_path)
    except Exception as e:
        return {"status": "error", "message": f"Invalid folder_id: {e}"}
    
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            contents = mp4.file.read() 
            tmp.write(contents)
            tmp_path = tmp.name

        print("Uploading to drive:", flush=True)
        upload_result = upload_to_drive(tmp_path, mp4.filename, resolved_folder_id)
        print("Removing tmp file", flush=True)
        os.remove(tmp_path)

        timestamp = datetime.now(timezone.utc).isoformat()
        entry = {
            "google drive path": upload_result["url"],
            "drive_id": upload_result["id"],
            "gemini output": json.loads(gemini_output),
            "timestamp": timestamp
        }
        print(f"✅ Upload result: {upload_result}", flush=True)
        short_to_gist(entry)
        log_request(session_id, "store_short_endpoint")

        return {"status": "success", **upload_result}

    except Exception as e:
        return {"status": "error", "message": str(e)}
    
@app.post("/reset_database")
def reset_database(
    session_id: str = Form(...),
    x_api_key: str = Depends(verify_admin_key)
):
    
    
    # Clear all drive files referenced in the gist
    try:
        gist = Gist("SHORTS_QUEUE")
        for entry in gist.fetch_dict():
            drive_id = entry.get("drive_id")
            if drive_id:
                delete_from_drive(drive_id)
        
    except Exception as e:

        
        return {"status": "error", "message": f"Failed to delete some drive files: {e}"}

    # Reset all gists
    try:
        clear_gists()
        log_request(session_id, "reset_database")
        return {"status": "cleared"}
    except Exception as e:
        
        add_history("admin", "system", "reset_database", ip, mac, session_id)
        return {"status": "error", "message": f"Failed to clear gists: {e}"}
    