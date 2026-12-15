"""
Audience management.

Usage:
    from smallestai.atoms.helpers import Audience

    audience = Audience()
    audience.create(name="My Audience", phone_numbers=["+1234567890"])
    audience.list()
"""

import csv
import io
import os
from typing import Any, Dict, List, Optional, Tuple, Union

import requests

# Default API base URL
DEFAULT_BASE_URL = "https://api.smallest.ai/atoms/v1"
DEFAULT_REQUEST_TIMEOUT = 30.0


class Audience:
    """
    Manager for audience operations.

    Can be used standalone:
        audience = Audience()
        audience.create(...)
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        *,
        request_timeout: float = DEFAULT_REQUEST_TIMEOUT,
    ):
        """
        Initialize Audience manager.

        Args:
            base_url: API base URL (default: api.smallest.ai/atoms/v1)
            api_key: API key (default: SMALLEST_API_KEY env var)
            request_timeout: Per-request timeout in seconds
        """
        self.base_url = base_url or os.environ.get("SMALLEST_BASE_URL", DEFAULT_BASE_URL)
        self.api_key = api_key or os.environ.get("SMALLEST_API_KEY", "")
        self.request_timeout = request_timeout

    def _get_headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    def create(
        self,
        name: str,
        phone_numbers: List[str],
        names: Optional[List[Tuple[str, str]]] = None,
        description: str = "",
        phone_number_column_name: str = "phoneNumber",
    ) -> Dict[str, Any]:
        """
        Create a new audience.

        Args:
            name: Audience name
            phone_numbers: List of phone numbers
            names: Optional list of (firstName, lastName) tuples
            description: Optional description
            phone_number_column_name: Column name for phone in CSV

        Returns:
            Dict with audience data including _id
        """
        url = f"{self.base_url}/audience"

        # Build CSV content (columns: firstName,lastName,<phone_number_column_name>)
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["firstName", "lastName", phone_number_column_name])
        for i, phone in enumerate(phone_numbers):
            if names and i < len(names):
                first_name, last_name = names[i]
            else:
                first_name, last_name = "User", str(i + 1)
            writer.writerow([first_name, last_name, phone])

        csv_content = buf.getvalue()

        files = {"file": ("contacts.csv", csv_content.encode("utf-8"), "text/csv")}
        data = {
            "name": name,
            "phoneNumberColumnName": phone_number_column_name,
            "description": description,
        }

        response = requests.post(url, headers=self._get_headers(), files=files, data=data, timeout=self.request_timeout)
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    def get(self, audience_id: str) -> Dict[str, Any]:
        """Get audience details."""
        url = f"{self.base_url}/audience/{audience_id}"
        headers = self._get_headers()
        headers["Content-Type"] = "application/json"
        response = requests.get(url, headers=headers, timeout=self.request_timeout)
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    def get_members(
        self,
        audience_id: str,
        page: int = 1,
        offset: int = 10,
        search: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get audience members."""
        url = f"{self.base_url}/audience/{audience_id}/members"
        params: Dict[str, Union[str, int]] = {"page": page, "offset": offset}
        if search:
            params["search"] = search

        headers = self._get_headers()
        headers["Content-Type"] = "application/json"
        response = requests.get(url, headers=headers, params=params, timeout=self.request_timeout)
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    def list(self) -> Dict[str, Any]:
        """List all audiences."""
        url = f"{self.base_url}/audience"
        headers = self._get_headers()
        headers["Content-Type"] = "application/json"
        response = requests.get(url, headers=headers, timeout=self.request_timeout)
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    def delete(self, audience_id: str) -> Dict[str, Any]:
        """Delete an audience."""
        url = f"{self.base_url}/audience/{audience_id}"
        headers = self._get_headers()
        headers["Content-Type"] = "application/json"
        response = requests.delete(url, headers=headers, timeout=self.request_timeout)
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    # =========================================================================
    # Contact Management
    # =========================================================================

    def add_contacts(
        self,
        audience_id: str,
        phone_numbers: List[str],
        names: Optional[List[Tuple[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Add contacts to audience."""
        url = f"{self.base_url}/audience/{audience_id}/members"
        headers = self._get_headers()
        headers["Content-Type"] = "application/json"

        # Build members list
        members = []
        for i, phone in enumerate(phone_numbers):
            member: Dict[str, str] = {"phoneNumber": phone}
            if names and i < len(names):
                member["firstName"] = names[i][0]
                member["lastName"] = names[i][1]
            else:
                member["firstName"] = "User"
                member["lastName"] = str(i + 1)
            members.append(member)

        response = requests.post(url, headers=headers, json={"members": members}, timeout=self.request_timeout)
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]
