from datetime import datetime
import praw
import re
from auths import *


def is_valid_subreddit(reddit, name: str) -> bool:
    
    try:
        sub = reddit.subreddit(name)
        # Trigger a request to validate existence and visibility
        sub.id  # Will raise if subreddit is banned/private/nonexistent
        return True
    except Exception as e:
        print(f"Subreddit '{name}' is invalid or inaccessible: {e}")
        return False

def scrape_sub(subreddit: str, config: dict, sort="best", top_within="day"):
    r = praw.Reddit(
        client_id=REDDIT_CLIENT_ID,
        client_secret=REDDIT_CLIENT_SECRET,
        user_agent=REDDIT_USER_AGENT 
    )

    subreddit_obj = r.subreddit(subreddit)
    sort = sort.lower()

    if sort == "hot":
        posts = subreddit_obj.hot(limit=None)
    elif sort == "new":
        posts = subreddit_obj.new(limit=None)
    elif sort == "rising":
        posts = subreddit_obj.rising(limit=None)
    elif sort == "top":
        posts = subreddit_obj.top(time_filter=top_within, limit=None)
    
    else:
        raise ValueError(f"Unsupported sort type: {sort}")
    
    videos = []
    running_duration = 0
    for post in posts:
        '''if len(videos) >= gvars.config["videos per sub"]:
            break'''
        
        if post.is_video and post.media and "reddit_video" in post.media:
            try:
                media = post.media["reddit_video"]
                video_url = media["fallback_url"].split("?")[0]
                audio_url = re.sub(r'DASH_[^/]+\.mp4$', 'DASH_audio.mp4', video_url)
                url = "https://www.reddit.com" + post.permalink
                # Extract metadata
                title = post.title
                filename = re.sub(r'[\\/*?:"<>|]', "", title[:30]).strip() + ".mp4"
                duration = media.get("duration", None)
                width = media.get("width", None)
                height = media.get("height", None)
                aspect_ratio = f"{width}:{height}" if width and height else None
                if config["filter aspect ratio"]:
                    if not width or not height or width == 0:
                        continue
                    actual_ratio = height / width
                    difference = abs(actual_ratio - config["target_ratio"])
                    if not difference <= config["ratio tolerance"]:
                        continue
                if config["max duration"] != -1 and config["max duration"] < duration:
                        continue
                
                if url in config["already posted"] and not config["reuse videos"]:
                    continue
                
                upvotes = post.score
                posted = datetime.fromtimestamp(post.created_utc).isoformat()
                username = post.author.name if post.author else "[deleted]"
                has_audio = media["has_audio"]
                videos.append({
                    "title": title,
                    "filename": filename,
                    "url": url,
                    "duration": duration,
                    "aspect_ratio": aspect_ratio,
                    "upvotes": upvotes,
                    "posted": posted,
                    "username": username,
                    "has_audio": has_audio
                })
                running_duration += duration
                if config["short length"] != -1 and running_duration > config["short length"]:
                        break
            except Exception as e:
                print(f"Skipping a post due to error: {e}")
    videos.sort(key=lambda v: v["upvotes"], reverse=True)
    return videos