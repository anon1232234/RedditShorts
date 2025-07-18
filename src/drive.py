import os
import base64
import json
import pickle
import tempfile
import traceback
from fastapi.responses import JSONResponse
from google.oauth2 import service_account
from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from google_auth_oauthlib.flow import InstalledAppFlow

from auths import *

SCOPES = ["https://www.googleapis.com/auth/drive"]


def get_drive_service():
    b64_token = os.getenv("GOOGLE_TOKEN_PKL_B64")
    if not b64_token:
        raise EnvironmentError("Missing GOOGLE_TOKEN_PKL_B64 environment variable")

    # Decode the base64 pickle into credentials
    token_bytes = base64.b64decode(b64_token)
    creds = pickle.loads(token_bytes)

    # Refresh if expired
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        # Re-serialize and re-store if needed (you can print or upload it somewhere)
        # NOTE: On Render, this part won’t persist unless you manually update the env var again
        updated_b64 = base64.b64encode(pickle.dumps(creds)).decode("utf-8")
        print("🔁 Refreshed token. New base64 (save this in your environment!):")
        print(updated_b64)

    service = build("drive", "v3", credentials=creds)
    return service


def get_or_create_nested_folder(path_parts: list[str], parent_id: str = REDDIT_SCRAPES_ROOT_ID) -> str:
    """
    Takes a list of folder names and returns the ID of the final folder.
    Creates the path RedditScrapes/part1/part2/... as needed.
    """
    current_parent = parent_id
    drive_service = get_drive_service()
    for name in path_parts:
        name = name.strip()  # Clean up whitespace
        if not name:
            continue
        # Check if folder already exists
        query = (
            f"'{current_parent}' in parents and "
            f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        )
        results = (
            drive_service.files()
            .list(q=query, fields="files(id, name)", spaces="drive")
            .execute()
        )
        files = results.get("files", [])
        if files:
            current_parent = files[0]["id"]
        else:
            # Create new folder
            file_metadata = {
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [current_parent],
            }
            folder = drive_service.files().create(body=file_metadata, fields="id").execute()
            current_parent = folder.get("id")

    return current_parent


def upload_to_drive(filepath, filename, folder_id=None):
    try:
        service = get_drive_service()

        file_metadata = {"name": filename}
        if folder_id:
            file_metadata["parents"] = [folder_id]

        media = MediaFileUpload(filepath, mimetype="video/mp4")
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields="id, webViewLink"
        ).execute()

        # 🔓 Make the file publicly viewable
        service.permissions().create(
            fileId=file["id"],
            body={"type": "anyone", "role": "reader"},
        ).execute()

        return {"id": file["id"], "url": file["webViewLink"]}
    except Exception as e:
        print("❌ Gemini Endpoint Error:")
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})

def delete_from_drive(file_id: str) -> bool:
    """
    Deletes a file from Google Drive using its file ID.
    If the file doesn't exist, skips deletion and returns False.
    Returns True if the file was successfully deleted.
    """
    try:
        drive_service = get_drive_service()

        # Check if the file exists
        try:
            drive_service.files().get(fileId=file_id, fields="id").execute()
        except HttpError as e:
            if e.resp.status == 404:
                print(f"⚠️ File {file_id} does not exist. Skipping deletion.")
                return False
            else:
                raise  # Re-raise other errors

        # File exists — delete it
        drive_service.files().delete(fileId=file_id).execute()
        print(f"✅ Deleted file {file_id}")
        return True

    except Exception as e:
        print(f"❌ Failed to delete file {file_id}: {e}")
        return False
if __name__ == '__main__':
    get_drive_service()