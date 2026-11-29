"""Ask Amazon (Selling Partner API, "SP-API") whether your seller account can sell an ASIN.

Uses the Listings Restrictions API. Needs four environment variables, set in the cloud
environment's settings (never printed):
  SPAPI_CLIENT_ID       LWA client ID      (Seller Central > Develop Apps > View credentials)
  SPAPI_CLIENT_SECRET   LWA client secret  (same place)
  SPAPI_REFRESH_TOKEN   refresh token      (from "Authorize" on your app)
  SPAPI_SELLER_ID       your Merchant Token (Settings > Account Info > Business Information)
The app needs the "Product Listing" role.
"""

from __future__ import annotations

import os
import sys
import time
from typing import Iterable

import requests

TOKEN_URL = "https://api.amazon.com/auth/o2/token"
API = "https://sellingpartnerapi-na.amazon.com"
US_MARKETPLACE = "ATVPDKIKX0DER"
ENV_VARS = ("SPAPI_CLIENT_ID", "SPAPI_CLIENT_SECRET", "SPAPI_REFRESH_TOKEN", "SPAPI_SELLER_ID")

YES = "Yes"
NEEDS_APPROVAL = "No - approval required"
NOT_ELIGIBLE = "No - not eligible"
NOT_FOUND = "ASIN not found"
NOT_CHECKED = "Not checked (connect Amazon SP-API)"
RESTRICTED = (NEEDS_APPROVAL, NOT_ELIGIBLE)


class AmazonError(RuntimeError):
    pass


def configured(env=os.environ) -> bool:
    return all(env.get(v, "").strip() for v in ENV_VARS)


def status_from_restrictions(restrictions: list[dict]) -> str:
    """Turn the API's restrictions list into one plain answer."""
    codes = {r.get("reasonCode") for x in restrictions for r in x.get("reasons") or []}
    if not restrictions:
        return YES
    if "ASIN_NOT_FOUND" in codes:
        return NOT_FOUND
    if "NOT_ELIGIBLE" in codes:
        return NOT_ELIGIBLE
    return NEEDS_APPROVAL


class AmazonClient:
    def __init__(self, env=os.environ, marketplace: str = US_MARKETPLACE, timeout: int = 30,
                 log=lambda msg: print(msg, file=sys.stderr)):
        missing = [v for v in ENV_VARS if not env.get(v, "").strip()]
        if missing:
            raise AmazonError(f"Amazon check not set up: missing {', '.join(missing)} in the "
                              "cloud environment's settings (environment variables).")
        self.client_id, self.client_secret, self.refresh_token, self.seller_id = (
            env[v].strip() for v in ENV_VARS)
        self.marketplace, self.timeout, self.log = marketplace, timeout, log
        self.session = requests.Session()
        self._token, self._token_expires = "", 0.0
        self._last_call = 0.0

    def _access_token(self) -> str:
        if self._token and time.time() < self._token_expires - 60:
            return self._token
        r = self.session.post(TOKEN_URL, timeout=self.timeout, data={
            "grant_type": "refresh_token", "refresh_token": self.refresh_token,
            "client_id": self.client_id, "client_secret": self.client_secret})
        if r.status_code != 200:
            try:
                why = r.json().get("error_description") or r.json().get("error") or ""
            except ValueError:
                why = ""
            raise AmazonError(f"Amazon login failed (HTTP {r.status_code}). Check the client ID, "
                              f"client secret and refresh token. {why}".strip())
        d = r.json()
        self._token, self._token_expires = d["access_token"], time.time() + d.get("expires_in", 3600)
        return self._token

    def restrictions(self, asin: str) -> list[dict]:
        params = {"asin": asin, "sellerId": self.seller_id, "marketplaceIds": self.marketplace,
                  "conditionType": "new_new"}
        for attempt in range(8):
            wait = 0.21 - (time.time() - self._last_call)  # stay under 5 requests/second
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.time()
            r = self.session.get(f"{API}/listings/2021-08-01/restrictions", params=params,
                                 headers={"x-amz-access-token": self._access_token()},
                                 timeout=self.timeout)
            if r.status_code == 200:
                return r.json().get("restrictions") or []
            if r.status_code in (429, 500, 503):
                time.sleep(min(30, 2 ** attempt))
                continue
            if r.status_code in (401, 403):
                raise AmazonError(f"Amazon refused the check (HTTP {r.status_code}). The app "
                                  "may be missing the 'Product Listing' role, or the seller ID "
                                  "(Merchant Token) may be wrong.")
            raise AmazonError(f"Amazon error HTTP {r.status_code}: {r.text[:200]}")
        raise AmazonError("Amazon kept saying 'too many requests'; try again in a few minutes.")

    def can_sell(self, asin: str) -> str:
        return status_from_restrictions(self.restrictions(asin))

    def check_many(self, asins: Iterable[str]) -> dict[str, str]:
        asins = [a for a in dict.fromkeys(str(x).strip() for x in asins) if a]
        out = {}
        for i, a in enumerate(asins, 1):
            out[a] = self.can_sell(a)
            if i % 50 == 0 or i == len(asins):
                ok = sum(v == YES for v in out.values())
                self.log(f"Amazon: checked {i}/{len(asins)} ({ok} you can sell)")
        return out
