import pickle
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

RUN_DIR = Path(__file__).parent.parent / "credentials"
TOKEN_PATH = RUN_DIR / "token.pickle"
CLIENT_SECRETS = RUN_DIR / "client_secrets.json"

SCOPES = [
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/yt-analytics-monetary.readonly",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtubepartner",
]

BLOCKED_METHODS = ["insert", "update", "delete", "set", "bind", "rate"]


def get_credentials():
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    if not CLIENT_SECRETS.exists():
        raise FileNotFoundError(f"OAuth client secrets not found at {CLIENT_SECRETS}")
    creds = None
    if TOKEN_PATH.exists():
        try:
            with open(TOKEN_PATH, "rb") as f:
                creds = pickle.load(f)
        except Exception:
            TOKEN_PATH.unlink(missing_ok=True)
            creds = None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "wb") as f:
            pickle.dump(creds, f)
        TOKEN_PATH.chmod(0o600)
    return creds


def get_service(api_name: str, api_version: str):
    creds = get_credentials()
    return build(api_name, api_version, credentials=creds, cache_discovery=False)


def safe_api_call(resource, method: str, **kwargs):
    if any(b in method.lower() for b in BLOCKED_METHODS):
        raise PermissionError(f"Write blocked: {method}")
    return getattr(resource, method)(**kwargs).execute()
