"""One time, on your own computer: get the GDRIVE_REFRESH_TOKEN for drive_backup.py.

  1. console.cloud.google.com > new project > APIs & Services > Library > enable "Google Drive API".
  2. OAuth consent screen: External, add yourself as a test user, then PUBLISH the app ("In production"), or the token expires after 7 days.
  3. Credentials > Create credentials > OAuth client ID > type "Desktop app". Copy the client id and secret.
  4. python drive_auth.py CLIENT_ID CLIENT_SECRET   > open the link, allow, and the refresh token is printed.
Needs: pip install requests
"""
import sys, urllib.parse, http.server, threading, requests, webbrowser

cid, sec = sys.argv[1], sys.argv[2]
PORT, got = 8085, {}
redirect = f"http://127.0.0.1:{PORT}"

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        got.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
        self.send_response(200); self.send_header("Content-Type", "text/plain"); self.end_headers()
        self.wfile.write(b"Done. You can close this tab and go back to the terminal.")
    def log_message(self, *a): pass

srv = http.server.HTTPServer(("127.0.0.1", PORT), H)
url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
    "client_id": cid, "redirect_uri": redirect, "response_type": "code", "access_type": "offline", "prompt": "consent",
    "scope": "https://www.googleapis.com/auth/drive.file"})
print("Open this link and allow access:\n" + url); webbrowser.open(url)
srv.handle_request()
if "code" not in got: sys.exit("No code received: " + str(got))
r = requests.post("https://oauth2.googleapis.com/token", data={"code": got["code"][0], "client_id": cid, "client_secret": sec,
                                                               "redirect_uri": redirect, "grant_type": "authorization_code"}, timeout=60).json()
if "refresh_token" not in r: sys.exit("No refresh token: " + str(r))
print("\nGDRIVE_REFRESH_TOKEN =", r["refresh_token"])
