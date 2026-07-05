import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json
from mh_client import MultiHopperClient

def run_tests():
    api_key = os.environ.get("MH_API_KEY")
    client = MultiHopperClient(api_key=api_key)
    import uuid
    from solders.keypair import Keypair
    
    test_destination = str(Keypair().pubkey())
    test_source = str(Keypair().pubkey())
    idem_key = str(uuid.uuid4())
    
    print("--- Running Idempotency Bug Test ---")
    payload_1 = {
        "tokenMint": "So11111111111111111111111111111111111111112",
        "amountTokens": "1.5",
        "amountRaw": "1500000000",
        "recipientWallet": test_destination,
        "sourceOwner": test_source
    }
    
    headers = {"Idempotency-Key": idem_key}
    
    print(f"\n1. First request with Idempotency-Key: {idem_key}")
    res1 = client.create_transfer(payload_1, custom_headers=headers)
    print(f"Status Code: {res1.status_code}")
    print(json.dumps(res1.json(), indent=2))
    
    print(f"\n2. Second request with SAME Idempotency-Key and SAME body")
    res2 = client.create_transfer(payload_1, custom_headers=headers)
    print(f"Status Code: {res2.status_code}")
    if res2.status_code == res1.status_code:
        print("Idempotency working correctly for exact same request.")
    else:
        print("BUG FOUND: Server did not return identical response for idempotent request!")
        
    print(f"\n3. Third request with SAME Idempotency-Key but DIFFERENT body")
    payload_2 = {**payload_1, "amountTokens": "2.0"}
    res3 = client.create_transfer(payload_2, custom_headers=headers)
    print(f"Status Code: {res3.status_code}")
    print(json.dumps(res3.json(), indent=2))
    
    if res3.status_code == 409 and res3.json().get("error", {}).get("code") == "MH_071":
        print("Idempotency working correctly: Server rejected different body with MH_071.")
    else:
        print(f"BUG FOUND: Server allowed mutation with different body but same Idempotency-Key or returned wrong error! Status: {res3.status_code}")


if __name__ == "__main__":
    run_tests()
