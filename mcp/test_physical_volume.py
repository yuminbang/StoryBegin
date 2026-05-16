import urllib.request
import urllib.parse
import json
import os

base_url = os.getenv("API_BASE_URL", "http://localhost:8000/api")
username = os.getenv("STORYBEGIN_MCP_USERNAME", "")
password = os.getenv("STORYBEGIN_MCP_PASSWORD", "")
if not username or not password:
    raise RuntimeError("请先配置 STORYBEGIN_MCP_USERNAME 和 STORYBEGIN_MCP_PASSWORD 环境变量")

# Login
data = urllib.parse.urlencode({"username": username, "password": password}).encode("utf-8")
req = urllib.request.Request(f"{base_url}/auth/login", data=data)
with urllib.request.urlopen(req) as resp:
    token = json.loads(resp.read().decode())["access_token"]

headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
novel_id = "9838501e-2371-4544-a1d5-af5bd213aeab"

# Create physical volume
vol_data = {"novel_id": novel_id, "title": "第一卷 (物理卷)", "order": 1}
req = urllib.request.Request(f"{base_url}/volumes/", data=json.dumps(vol_data).encode("utf-8"), headers=headers)
try:
    with urllib.request.urlopen(req) as resp:
        res = json.loads(resp.read().decode())
        print("Physical Volume Created:", res)
        with open("phys_volume_id.txt", "w") as f:
            f.write(res["id"])
except Exception as e:
    print(e.read().decode())
