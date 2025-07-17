import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import JSONResponse
import tempfile
import json
from pathlib import Path
from datetime import datetime
from google import genai

router = APIRouter()
'''
def wait_until_file_active(client, file, timeout=60):
    """Wait until the uploaded file is processed and in ACTIVE state."""
    file_id = file.name
    start = time.time()
    while time.time() - start < timeout:
        status = client.files.get(name=file_id).state
        if status == "ACTIVE":
            return
        elif status == "FAILED":
            raise RuntimeError(f"File {file_id} processing failed.")
        time.sleep(1)
    raise TimeoutError(f"Timeout waiting for file {file_id} to become ACTIVE.")




def send_to_gemini(client: genai.Client, prompt: str, mp4_path: Path, concat_list_text: Path):
    file_ref = client.files.upload(file=str(mp4_path))

    wait_until_file_active(client, file_ref)
    # Build the detailed prompt including the concat metadata
    full_prompt = (
        f"{prompt}\n\n"
        f"Here is the concat list:\n{concat_list_text}\n\n"
        "Please reorder these clips to create the most attention-grabbing sequence "
        "and suggest a short, viral-style title."
    )

    # Generate using the video plus your text instructions
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=[file_ref, full_prompt]
    )
    return response.text'''


def build_gemini_prompt(subreddit: str, vids_to_add: list[str]) -> str:
    return f"""
    You are helping create viral YouTube Shorts.

    You're given:
    - A subreddit name: {subreddit}
    - An MP4 compilation of driving clips
    - A list of the individual video clips included in the MP4 (with metadata below)

    Your task:
    1. Suggest a **title** for the compilation that is **short**, **clickable**, and **engaging**.
    2. Reorder the videos to start with the most attention-grabbing ones, based on your analysis of each clip and their metadata. Do **not** simply sort by upvotes — prioritize clips that are likely to immediately grab a viewer’s attention.
    3. Based on the **reordered list** and your **viral title**, generate:
    - A list of **5–10 keywords** (tags) to maximize YouTube SEO visibility.
    - A SHORT **description** (1–2 sentences) summarizing the video’s theme or highlights.
    - **3–5 relevant hashtags**, each prefixed with `#`, suitable for YouTube Shorts.

    IMPORTANT:
    - Do **not** mention Reddit, scraping, or where the clips came from.
    - Assume this is an original compilation of driving footage.

    Metadata format:
    Each item includes: title, filename, duration, upvotes, and username.

    Return JSON **strictly** in this format:

    ```json
    {{
    "title": "your viral title here",
    "order": [list of indexes into the original vids_to_add list indicating new order],
    "keywords": ["tag1", "tag2", ...],
    "description": "your viral description here",
    "hashtags": ["#tag1", "#tag2", ...]
    }}'''
    Metadata: {json.dumps(vids_to_add, indent=2)}"""


def wait_until_file_active(client, file, timeout=60):
    """Wait until the uploaded file is processed and in ACTIVE state."""
    file_id = file.name
    start = time.time()
    while time.time() - start < timeout:
        status = client.files.get(name=file_id).state
        if status == "ACTIVE":
            return
        elif status == "FAILED":
            raise RuntimeError(f"File {file_id} processing failed.")
        time.sleep(1)
    raise TimeoutError(f"Timeout waiting for file {file_id} to become ACTIVE.")

@router.post("/gemini/generate")
async def gemini_generate(
    subreddit: str = Form(...),
    vids_to_add: str = Form(...),
    concat_text: str = Form(...),
    mp4: UploadFile = File(...)
):
    try:
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp_vid:
            content = await mp4.read()
            tmp_vid.write(content)
            tmp_vid.flush()
            os.fsync(tmp_vid.fileno())
            tmp_vid_path = Path(tmp_vid.name)
        hash_sha256 = hashlib.sha256()
        
        subprocess.run(['ffprobe' , str(tmp_vid_path)])
        vids = json.loads(vids_to_add)
        #genai.configure(api_key=os.environ["GEMINI_KEY"])
        client = genai.Client(api_key=os.environ["GEMINI_KEY"])
        prompt = build_gemini_prompt(subreddit, vids)
        file_ref = client.files.upload(file=str(tmp_vid_path))


        
        
        full_prompt = (
            f"{prompt}\n\n"
            f"Here is the concat list:\n{concat_text}\n\n"
            "Please reorder these clips to create the most attention-grabbing sequence "
            "and suggest a short, viral-style title."
        )
        
        
        wait_until_file_active(client, file_ref)
        # Build the detailed prompt including the concat metadata
        

        # Generate using the video plus your text instructions
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[file_ref, full_prompt]
        )
        response_text = response.text
        print(response)
        print()
        print(response_text)
        match = re.search(r"\{.*\}", response.text, re.DOTALL)
        if not match:
            raise ValueError("No JSON found in Gemini response.")
        print()
        print()
        print()
        print(f"final response: {response}")
        response = json.loads(match.group(0))

        
        return JSONResponse(response)

    except Exception as e:
        print("❌ Gemini Endpoint Error:")
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})
    finally:
        if tmp_vid_path and tmp_vid_path.exists():
            os.remove(tmp_vid_path)
