import httpx
import asyncio
import json

API_BASE = "http://localhost:8010/api"

async def test_apis():
    print("--- Starting Independent API Tests ---")
    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Test Elasticsearch Health
        print("\n1. Testing ES Health (/api/es/health)")
        resp = await client.get(f"{API_BASE}/es/health")
        print(f"Status: {resp.status_code}")
        print(f"Response: {resp.json()}")

        # 2. Test OpenMetadata Health
        print("\n2. Testing OpenMetadata Health (/api/openmetadata/health)")
        resp = await client.get(f"{API_BASE}/openmetadata/health")
        print(f"Status: {resp.status_code}")
        print(f"Response: {resp.json()}")

        # 3. Test Parse Text API
        print("\n3. Testing Parse Log API (/api/parse/text)")
        log_sample = '{"method": "GET", "path": "/api/test", "status": 200, "responseTime": 45}'
        data = {'log_text': log_sample}
        resp = await client.post(f"{API_BASE}/parse/text", data=data)
        print(f"Status: {resp.status_code}")
        parse_data = resp.json()
        print(f"Response: {json.dumps(parse_data, indent=2)}")

        # 4. Test Generation (Sync)
        print("\n4. Testing Generate API (/api/generate)")
        if not parse_data.get("endpoints"):
            print("Skipping generation: no endpoints found")
        else:
            gen_payload = {
                "service_name": "test-api",
                "service_description": "Test generated spec",
                "base_url": "http://localhost:8080",
                "endpoints": parse_data["endpoints"]
            }
            resp = await client.post(f"{API_BASE}/generate", json=gen_payload)
            print(f"Status: {resp.status_code}")
            gen_data = resp.json()
            if resp.status_code == 200:
                print(f"Generated successfully. Spec JSON is valid: {gen_data.get('is_valid')}")
                spec_json = gen_data.get("spec_json")
                if not spec_json:
                    print(f"Full response: {gen_data}")
            else:
                print(f"Generation failed: {gen_data}")

            # 5. Test Push to OM (Using Generated Spec)
            if resp.status_code == 200 and gen_data.get("spec_json"):
                print("\n5. Testing OpenMetadata Push (/api/openmetadata/push)")
                push_payload = {
                    "spec_id": gen_data.get("spec_id", ""),
                    "service_name": "test-api-docs",
                    "description": "Integration test",
                    "base_url": "http://localhost:8080",
                    "spec_json": gen_data["spec_json"]
                }
                push_resp = await client.post(f"{API_BASE}/openmetadata/push", json=push_payload)
                print(f"Status: {push_resp.status_code}")
                print(f"Response: {json.dumps(push_resp.json(), indent=2)}")

if __name__ == "__main__":
    asyncio.run(test_apis())
