"""Keep an investigation report in a private Google Drive folder and check what was stored."""
import json
import uuid

FILES = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"


def default_session():
    """Session of the service account of the host; the folder must be shared with that account."""
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
    return AuthorizedSession(credentials)


def save(payload, report_id, folder, session):
    """Store the bytes as <report_id>.json and return the file id once the content reads back equal."""
    name = str(uuid.UUID(report_id)) + ".json"
    boundary = uuid.uuid4().hex
    metadata = json.dumps({"name": name, "parents": [folder], "mimeType": "application/json"})
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{metadata}\r\n"
            f"--{boundary}\r\nContent-Type: application/json\r\n\r\n").encode() + payload + f"\r\n--{boundary}--\r\n".encode()
    created = session.post(UPLOAD, params={"uploadType": "multipart", "supportsAllDrives": "true", "fields": "id"},
                           headers={"Content-Type": "multipart/related; boundary=" + boundary}, data=body, timeout=60)
    created.raise_for_status()
    file_id = created.json()["id"]
    stored = session.get(FILES + "/" + file_id, params={"alt": "media", "supportsAllDrives": "true"}, timeout=60)
    stored.raise_for_status()
    if stored.content != payload:
        raise RuntimeError("El archivo guardado no coincide con el informe")
    return file_id


def discard(file_id, session):
    """Move to the trash a file created by a test."""
    session.patch(FILES + "/" + file_id, params={"supportsAllDrives": "true"}, json={"trashed": True}, timeout=60).raise_for_status()
