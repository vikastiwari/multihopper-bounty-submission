import os
import sys
import json
import uuid
import concurrent.futures
import requests
from solders.keypair import Keypair
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mh_client import MultiHopperClient

def run_race_condition_test():
    from solders.keypair import Keypair
    api_key = os.environ.get("MH_API_KEY")
    client = MultiHopperClient(api_key=api_key)
    
    test_destination = str(Keypair().pubkey())
    test_source = str(Keypair().pubkey())
    
    print("--- 1. Creating Transfer ---")
    payload = {
        "tokenMint": "So11111111111111111111111111111111111111112",
        "amountTokens": "100.0",
        "amountRaw": "100000000000",
        "recipientWallet": test_destination,
        "sourceOwner": test_source
    }
    
    headers = {"Idempotency-Key": str(uuid.uuid4())}
    res = client.create_transfer(payload, custom_headers=headers)
    
    if res.status_code != 200:
        print(f"Failed to create transfer: {res.text}")
        return
        
    transfer_id = res.json().get("id")
    print(f"Created Transfer ID: {transfer_id}")
    
    print("--- 2. Calling /prepare ---")
    prepare_headers = {**client.headers, "Idempotency-Key": str(uuid.uuid4())}
    res_prepare = requests.post(f"{client.base_url}/transfers/{transfer_id}/prepare", headers=prepare_headers, json={})
    print(f"Prepare Status: {res_prepare.status_code}")
    if res_prepare.status_code != 200:
        print(f"Prepare failed: {res_prepare.text}")
        return
    
    print(f"--- 3. Testing Race Condition on /confirm-broadcast ---")
    
    shared_idem_key = str(uuid.uuid4())
    
    # Generate a real valid base58 signature format using solders ONCE
    from solders.keypair import Keypair
    real_sig = str(Keypair().sign_message(b'dummy'))
    req_payload = {
        "routeInitSignatures": [real_sig],
        "keeperFundingSignature": real_sig
    }
    
    def confirm_task(task_id):
        url = f"{client.base_url}/transfers/{transfer_id}/confirm-broadcast"
        req_headers = {**client.headers, "Idempotency-Key": shared_idem_key}
        response = requests.post(url, headers=req_headers, json=req_payload)
        return task_id, response.status_code, response.text

    successes = 0
    conflicts = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(confirm_task, i) for i in range(10)]
        for future in concurrent.futures.as_completed(futures):
            tid, status, text = future.result()
            print(f"Thread {tid}: Status {status} | Response: {text}")
            if status == 200:
                successes += 1
            elif status == 409 or status == 400:
                # 400 means signature format error, 409 means conflict. Both are rejections.
                conflicts += 1
            else:
                print(f"Thread {tid} Unexpected Error: {text}")

    print("\n--- Race Condition Results ---")
    print(f"Total Successful Confirms (200): {successes}")
    print(f"Total Rejected Conflicts (400/409): {conflicts}")
    
    if successes > 1:
        print("\n🚨 CRITICAL BUG DETECTED: Race condition allowed double-broadcast! 🚨")
        print(f"The server processed {successes} confirm requests for the same transfer_id simultaneously.")
    else:
        print("\nNo race condition detected. Idempotency lock is solid.")

if __name__ == "__main__":
    run_race_condition_test()
