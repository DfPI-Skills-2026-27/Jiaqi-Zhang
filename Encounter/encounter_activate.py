import json
import os as encounter_os
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import encounter_bridge as bridge
import encounter_search as site

site.HTML = site.HTML.replace("</script>", """
const activate = document.createElement('button');
activate.id = 'compose';
activate.type = 'button';
activate.textContent = 'Activate';
const blenderStatus = document.createElement('p');
blenderStatus.setAttribute('role', 'status');

const view3D = document.createElement('button');
view3D.id = 'view-in-3d';
view3D.type = 'button';
view3D.textContent = 'View in 3D';
view3D.style.cssText = 'margin-left:8px;padding:9px 13px;background:#101412;color:inherit;border:1px solid #c7bba67a;cursor:pointer';
compose.after(activate, view3D, blenderStatus);
view3D.onclick = () => sendEncounter(true);
activate.onclick = () => sendEncounter(false);


async function sendEncounter(multiple) {
  if (multiple ? ![2,3].includes(selected.size) : selected.size !== 1) {
    blenderStatus.textContent = multiple ? 'Select two or three artworks first.' : 'Select one artwork first.';
    return;
  }
  activate.disabled = view3D.disabled = true;
  blenderStatus.textContent = 'Sending to Blender...';
  try {
    const response = await fetch('/activate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({id: selected.keys().next().value, views: multiple ? Array.from(selected.keys()) : []})
    });
    const job = await response.json();
    if (!response.ok) throw new Error(job.error);
    for (let i = 0; i < 45; i++) {
      await new Promise(resolve => setTimeout(resolve, 1000));
      const check = await fetch('/activate-status?id=' + job.id, {cache: 'no-store'});
      const result = await check.json();
      if (result.error) throw new Error(result.error);
      if (result.scene) {
        blenderStatus.textContent = 'Created in Blender: ' + result.scene;
        return;
      }
    }
    blenderStatus.textContent = 'No reply from Blender. Check that the bridge is active.';
  } catch (error) {
    blenderStatus.textContent = error.message;
  } finally {
    activate.disabled = view3D.disabled = false;
  }
};
</script>""", 1)

original_handler = site.handler_for

def handler_for(catalog, files, visual):
    base = original_handler(catalog, files, visual)

    class Handler(base):
        def reply(self, payload, status=200):
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == "/activate-status":
                key = parse_qs(url.query).get("id", [""])[0]
                self.reply(bridge.read_status(key))
                return
            super().do_GET()

        def do_POST(self):
            if self.path != "/activate":
                self.send_error(404)
                return
            try:
                origin = "http://127.0.0.1:" + str(self.server.server_port)
                if self.headers.get("Origin") != origin:
                    raise ValueError("Open Encounter using its 127.0.0.1 address.")
                if self.headers.get("Content-Type") != "application/json":
                    raise ValueError("Expected an Encounter request.")
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 1024:
                    raise ValueError("Invalid request length.")
                request = json.loads(self.rfile.read(length))
                filename = files[request["id"]].name
                view_ids = request.get("views", [])
                if view_ids and (not isinstance(view_ids, list) or len(view_ids) not in (2, 3) or len(set(view_ids)) != len(view_ids)):
                    raise ValueError("Select two or three different artworks.")
                view_names = [files[key].name for key in view_ids]
                messages = [
                    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                        "protocolVersion": "2024-11-05", "capabilities": {},
                        "clientInfo": {"name": "Encounter", "version": "1"}}},
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                        "name": "generate_artwork", "arguments": {"filename": filename}}},
                ]
                call = subprocess.run(
                    [sys.executable, str(Path(__file__).with_name("encounter_bridge.py")), "--mcp"],
                    input="\n".join(map(json.dumps, messages)) + "\n",
                    env={**encounter_os.environ, "ENCOUNTER_VIEWS": json.dumps(view_names)},
                    capture_output=True, text=True, encoding="utf-8", timeout=10, check=True,
                )
                response = json.loads(call.stdout.splitlines()[-1])
                if "error" in response:
                    raise ValueError(response["error"]["message"])
                self.reply(json.loads(response["result"]["content"][0]["text"]))
            except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as error:
                self.reply({"error": str(error)}, 400)

    return Handler

site.handler_for = handler_for

if __name__ == "__main__":
    site.main()

# Encounter multi-view installed
