import io
import mimetypes
import os
from pathlib import Path
import uuid
from flask import current_app, send_file
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
    },
    ".zip": {"application/zip", "application/x-zip-compressed"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".webp": {"image/webp"},
}

MAGIC_SIGNATURES = {
    ".pdf": [b"%PDF-"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".webp": [b"RIFF"],
    ".zip": [b"PK\x03\x04", b"PK\x05\x06"],
    ".docx": [b"PK\x03\x04"],
}


def validate_file_header(ext: str, header_bytes: bytes) -> bool:
    signatures = MAGIC_SIGNATURES.get(ext, [])
    if not signatures:
        return False
    return any(header_bytes.startswith(sig) for sig in signatures)


def _get_s3_client():
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=current_app.config["S3_ENDPOINT_URL"] or None,
        aws_access_key_id=current_app.config["S3_ACCESS_KEY_ID"],
        aws_secret_access_key=current_app.config["S3_SECRET_ACCESS_KEY"],
        region_name=current_app.config.get("S3_REGION", "auto"),
    )


def save_private_upload(file_storage, storage_root: str, subfolder: str, max_bytes: int) -> dict:
    if not file_storage or not file_storage.filename:
        raise ValueError("No file provided.")

    original_name = secure_filename(file_storage.filename)
    if not original_name:
        raise ValueError("Invalid filename.")

    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Unsupported file type. Allowed formats: PDF, DOCX, ZIP, PNG, JPG, JPEG, WEBP."
        )

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size_bytes = stream.tell()
    stream.seek(0)

    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")

    header_bytes = stream.read(16)
    stream.seek(0)
    if not validate_file_header(ext, header_bytes):
        raise ValueError("File contents do not match its declared file extension.")

    mime_type = file_storage.mimetype or mimetypes.guess_type(original_name)[0] or "application/octet-stream"
    if mime_type not in ALLOWED_EXTENSIONS[ext] and mime_type != "application/octet-stream":
        raise ValueError("MIME type does not match allowed file format.")

    stored_key = f"{subfolder}/{uuid.uuid4().hex}{ext}"

    if current_app.config.get("STORAGE_BACKEND") == "s3":
        client = _get_s3_client()
        client.upload_fileobj(
            stream,
            current_app.config["S3_BUCKET"],
            stored_key,
            ExtraArgs={"ContentType": mime_type},
        )
    else:
        target_dir = Path(storage_root) / subfolder
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = (Path(storage_root) / stored_key).resolve()
        if not str(target_path).startswith(str(Path(storage_root).resolve())):
            raise ValueError("Invalid storage path.")
        file_storage.save(str(target_path))

    return {
        "original_filename": original_name,
        "stored_filename": stored_key,
        "mime_type": mime_type,
        "size_bytes": size_bytes,
    }


def resolve_private_file_path(storage_root: str, stored_filename: str) -> Path:
    root = Path(storage_root).resolve()
    resolved = (root / stored_filename).resolve()
    if not str(resolved).startswith(str(root)) or not resolved.is_file():
        raise FileNotFoundError("File not found.")
    return resolved


def send_private_file(storage_root: str, stored_filename: str, original_filename: str, mime_type: str):
    if current_app.config.get("STORAGE_BACKEND") == "s3":
        client = _get_s3_client()
        buf = io.BytesIO()
        client.download_fileobj(current_app.config["S3_BUCKET"], stored_filename, buf)
        buf.seek(0)
        resp = send_file(buf, as_attachment=True, download_name=original_filename, mimetype=mime_type)
    else:
        path = resolve_private_file_path(storage_root, stored_filename)
        resp = send_file(path, as_attachment=True, download_name=original_filename, mimetype=mime_type)

    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp
