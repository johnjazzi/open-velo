"""Strava OAuth2 authentication flow."""

import logging
import webbrowser
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

STRAVA_AUTH_URL = "https://www.strava.com/oauth/authorize"
STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"
STRAVA_DEAUTH_URL = "https://www.strava.com/oauth/deauthorize"

# Redirect URI for "native" app flow (no local server)
REDIRECT_URI = "http://localhost:8080/exchange_token"


@dataclass
class StravaTokens:
    """OAuth2 token pair."""

    access_token: str
    refresh_token: str
    expires_at: int = 0  # Unix timestamp
    athlete_id: int = 0
    athlete_name: str = ""


class StravaAuth:
    """Manages Strava OAuth2 token lifecycle."""

    def __init__(self, client_id: str, client_secret: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.tokens: StravaTokens | None = None

    @property
    def authorized(self) -> bool:
        return self.tokens is not None and bool(self.tokens.access_token)

    @property
    def access_token(self) -> str:
        return self.tokens.access_token if self.tokens else ""

    def get_authorize_url(self) -> str:
        """Generate the URL users open to authorize OpenVelo.

        Scope: activity:write (upload rides), activity:read (fetch athlete info).
        """
        return (
            f"{STRAVA_AUTH_URL}"
            f"?client_id={self.client_id}"
            f"&redirect_uri={REDIRECT_URI}"
            f"&response_type=code"
            f"&approval_prompt=auto"
            f"&scope=activity:write,activity:read"
        )

    def open_auth_in_browser(self) -> None:
        """Open the Strava authorization page in the default browser."""
        url = self.get_authorize_url()
        logger.info(f"Opening Strava auth: {url}")
        webbrowser.open(url)

    async def exchange_code(self, code: str) -> StravaTokens:
        """Exchange authorization code for tokens."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                STRAVA_TOKEN_URL,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                },
                timeout=10.0,
            )

        if resp.status_code != 200:
            raise StravaAuthError(f"Token exchange failed: {resp.status_code} {resp.text}")

        data = resp.json()
        athlete = data.get("athlete", {})

        self.tokens = StravaTokens(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            expires_at=data.get("expires_at", 0),
            athlete_id=athlete.get("id", 0),
            athlete_name=(
                f"{athlete.get('firstname', '')} {athlete.get('lastname', '')}".strip()
            ),
        )

        logger.info(f"Strava auth successful: {self.tokens.athlete_name}")
        return self.tokens

    async def refresh(self) -> bool:
        """Refresh the access token using the refresh token.

        Returns True if successful, False otherwise.
        """
        if not self.tokens or not self.tokens.refresh_token:
            return False

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                STRAVA_TOKEN_URL,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                    "refresh_token": self.tokens.refresh_token,
                },
                timeout=10.0,
            )

        if resp.status_code != 200:
            logger.error(f"Token refresh failed: {resp.status_code}")
            return False

        data = resp.json()
        self.tokens.access_token = data["access_token"]
        self.tokens.refresh_token = data["refresh_token"]
        self.tokens.expires_at = data.get("expires_at", 0)

        logger.info("Strava token refreshed")
        return True

    async def deauthorize(self) -> None:
        """Revoke Strava access."""
        if not self.tokens or not self.tokens.access_token:
            return

        async with httpx.AsyncClient() as client:
            await client.post(
                STRAVA_DEAUTH_URL,
                headers={"Authorization": f"Bearer {self.tokens.access_token}"},
                timeout=10.0,
            )

        self.tokens = None
        logger.info("Strava deauthorized")


class StravaAuthError(Exception):
    """Strava authentication error."""
    pass
