from datetime import datetime
import praw
import re
from auths import *
import traceback

def is_valid_subreddit(reddit, name: str) -> bool:
    
    try:
        sub = reddit.subreddit(name)
        # Trigger a request to validate existence and visibility
        sub.id  # Will raise if subreddit is banned/private/nonexistent
        return True
    except Exception as e:
        print(f"Subreddit '{name}' is invalid or inaccessible: {e}")
        traceback.print_exc()
        return False

import re
import traceback
from datetime import datetime
import praw

def scrape_sub(subreddit: str, config: dict, sort="best", top_within="day", max_pages=100000, page_size=100):
    try:
        r = praw.Reddit(
            client_id=REDDIT_CLIENT_ID,
            client_secret=REDDIT_CLIENT_SECRET,
            user_agent=REDDIT_USER_AGENT 
        )
    except Exception as e:
        print("❌ Failed to initialize PRAW Reddit instance:")
        traceback.print_exc()
        return None

    try:
        subreddit_obj = r.subreddit(subreddit)
    except Exception as e:
        print(f"❌ Failed to fetch subreddit: {subreddit}")
        traceback.print_exc()
        return None

    sort = sort.lower()
    fetch_method = None
    if sort == "hot":
        fetch_method = subreddit_obj.hot
    elif sort == "new":
        fetch_method = subreddit_obj.new
    elif sort == "rising":
        fetch_method = subreddit_obj.rising
    elif sort == "top":
        fetch_method = lambda **kwargs: subreddit_obj.top(time_filter=top_within, **kwargs)
    else:
        print(f"❌ Unsupported sort type: {sort}")
        return None

    videos = []
    running_duration = 0
    after = None
    page = 0

    while page < max_pages:
        print(f"Switching to page number {page}")
        try:
            kwargs = {"limit": page_size}
            if after:
                kwargs["params"] = {"after": after}

            posts = fetch_method(**kwargs)
            page += 1
            last_post = None

            for post in posts:
                last_post = post  # Needed for pagination

                if not post.is_video or not post.media or "reddit_video" not in post.media:
                    continue

                media = post.media["reddit_video"]
                video_url = media["fallback_url"].split("?")[0]
                audio_url = re.sub(r'DASH_[^/]+\.mp4$', 'DASH_audio.mp4', video_url)

                url = "https://www.reddit.com" + post.permalink
                title = post.title
                filename = re.sub(r'[\\/*?:"<>|]', "", title[:30]).strip() + ".mp4"
                duration = media.get("duration")
                width = media.get("width")
                height = media.get("height")
                aspect_ratio = f"{width}:{height}" if width and height else None

                if config["filter aspect ratio"]:
                    if not width or not height or width == 0 or height == 0:
                        continue
                    actual_ratio = height / width
                    if abs(actual_ratio - config["target_ratio"]) > config["ratio tolerance"]:
                        continue

                if config["max duration"] != -1 and duration and config["max duration"] < duration:
                    continue

                if url in config["already posted"] and not config["reuse videos"]:
                    continue

                upvotes = post.score
                posted = datetime.fromtimestamp(post.created_utc).isoformat()
                username = post.author.name if post.author else "[deleted]"
                has_audio = media.get("has_audio", False)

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

                running_duration += duration if duration else 0
                if config["short length"] != -1 and running_duration > config["short length"]:
                    return sorted(videos, key=lambda v: v["upvotes"], reverse=True)

            if last_post:
                after = last_post.fullname
            else:
                break  # No more posts

        except Exception as e:
            print("⚠️ Pagination error:")
            traceback.print_exc()
            break

    if not videos:
        print("⚠️ No valid videos found from subreddit scrape.")

    return sorted(videos, key=lambda v: v["upvotes"], reverse=True)