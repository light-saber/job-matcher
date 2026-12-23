"""Fetch public job pages without guessing around blocked sites."""

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

from .extract import extract_job_description


class BlockedJobPage(Exception):
    pass


def _check_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Enter a valid public http or https job URL.")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, None)
    except OSError as exc:
        raise BlockedJobPage("The job site could not be reached.") from exc
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("Enter a public job URL.")


def fetch_job_text(url: str) -> str:
    _check_url(url)
    try:
        with httpx.Client(timeout=12, follow_redirects=False, headers={"User-Agent": "Mozilla/5.0 JobMatcher/1.0"}) as client:
            response = client.get(url)
    except httpx.HTTPError as exc:
        raise BlockedJobPage("The job site could not be reached or blocked this request.") from exc
    if response.status_code in {403, 429, 999} or response.status_code >= 400 or response.is_redirect:
        raise BlockedJobPage("The job site blocked access to this description.")
    text = extract_job_description(response.text)
    if not text:
        raise BlockedJobPage("The job page did not contain a readable description.")
    return text
