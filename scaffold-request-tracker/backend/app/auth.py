"""Single place where the current user is resolved. Routes only call get_current_user()."""
from fastapi import Request
from . import config
from .repository import AppError


def get_current_user(request: Request) -> dict:
    if config.APP_ENV == "local":
        return {"email": config.LOCAL_DEV_USER_EMAIL}
    if config.APP_ENV == "hosted":
        token = request.headers.get("x-goog-iap-jwt-assertion")
        if not token:
            raise AppError(401, "You are not signed in. Please open the app through the company login.")
        try:
            from google.auth.transport import requests as grequests
            from google.oauth2 import id_token
            claims = id_token.verify_token(
                token, grequests.Request(), audience=config.IAP_AUDIENCE or None,
                certs_url="https://www.gstatic.com/iap/verify/public_key")
        except Exception:
            raise AppError(401, "Your login could not be verified. Please reload the page.")
        email = (claims.get("email") or "").replace("accounts.google.com:", "")
        if not email:
            raise AppError(401, "Your login did not include an email address.")
        return {"email": email}
    raise AppError(500, f"Unknown APP_ENV '{config.APP_ENV}'. Use 'local' or 'hosted'.")
