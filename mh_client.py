import os
import requests
from dotenv import load_dotenv

load_dotenv()

class MultiHopperClient:
    def __init__(self, api_key: str, env: str = "devnet"):
        self.api_key = api_key
        self.env = env
        if self.env == "devnet":
            self.base_url = "https://devnet.multihopper.com/api/v1"
        else:
            self.base_url = "https://multihopper.com/api/v1"
            
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def create_transfer(self, payload: dict, custom_headers: dict = None):
        """Creates a new transfer request."""
        url = f"{self.base_url}/transfers"
        headers = {**self.headers}
        if custom_headers:
            headers.update(custom_headers)
        response = requests.post(url, headers=headers, json=payload)
        return response

    def prepare_transfer(self, transfer_id: str):
        url = f"{self.base_url}/transfers/{transfer_id}/funding/refresh"
        return requests.post(url, headers=self.headers, json={})

    def confirm_broadcast(self, transfer_id: str, signature: str):
        url = f"{self.base_url}/transfers/{transfer_id}/confirm-broadcast"
        payload = {"keeperFundingSignature": signature}
        response = requests.post(url, headers=self.headers, json=payload)
        return response

    def get_transfer_status(self, transfer_id: str):
        url = f"{self.base_url}/transfers/{transfer_id}"
        response = requests.get(url, headers=self.headers)
        return response
