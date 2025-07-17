from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
from reddit import *  # assuming your scrape_sub is here
from gemini import *
app = FastAPI()


from gemini import router as gemini_router 


app.include_router(gemini_router)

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


@app.post("/update_vid_list")
def update_vid_list_endpoint(data: VidListRequest):
    from gist import update_vid_dict, fetch_vid_dict, add_history

    vid_dict = fetch_vid_dict()
    add_history(data.user, data.account, "UPDATE")

    if data.user not in vid_dict:
        vid_dict[data.user] = {}
    vid_dict[data.user][data.account] = data.posted
    update_vid_dict(vid_dict)
    return {"status": "success"}

@app.get("/fetch_vid_list")
def fetch_vid_list(user: str, account: str):
    from gist import fetch_vid_dict, add_history

    vid_dict = fetch_vid_dict()
    add_history(user, account, "FETCH")

    return vid_dict.get(user, {}).get(account, [])

@app.post("/scrape_sub")
def scrape_sub_endpoint(req: ScrapeRequest):
    videos = scrape_sub(req.subreddit, req.config, req.sort, req.top_within)
    return {"videos": videos}

@app.post("/is_valid_subreddit")
def is_valid_subreddit_endpoint(payload: SubredditRequest):
    from reddit import is_valid_subreddit
    r = praw.Reddit(
        client_id=REDDIT_CLIENT_ID,
        client_secret=REDDIT_CLIENT_SECRET,
        user_agent=REDDIT_USER_AGENT
    )
    is_valid = is_valid_subreddit(r, payload.name)
    return {"valid": is_valid}
@app.get("/")
def read_root():
    return {"message": "Scraper backend is running"}