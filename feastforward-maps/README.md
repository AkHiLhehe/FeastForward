# FeastForward interactive maps and intelligent pickup planner

This add-on extends the existing redesigned React frontend, including the optional Bedrock update. No additional AWS resources or backend deployment are required.

## Install

From the FeastForward project root (not the frontend folder):

```bash
cd ~/Downloads/AWS-HACK/FeastForward
unzip -o ~/Downloads/FeastForward_Maps_Pickup.zip -d .
python feastforward-maps/install_maps.py
cd frontend
npm install leaflet@1.9.4 --save-exact
node --test tests/pickupPlanner.test.js
npm run dev
```

The installer checks expected source anchors and backs up the frontend before editing. It preserves .env, AWS infrastructure, Cognito and Bedrock. If the installer reports an anchor mismatch, stop and send the error instead of replacing files manually.

## Features

- Donor donation map, and optional point-and-click map picker when creating a donation.
- NGO food map: pan/zoom, clickable markers and donation details, urgency colours, registered radius overlay, search, city and compatibility filters; claim via the existing authenticated API.
- NGO pickup planner uses already claimed donations awaiting collection and asks for the remaining vehicle capacity. Select up to 10. The exact subset dynamic programming algorithm maximizes servings collected under the entered constraints, then number of stops, then earliest finish. It uses Haversine distances with constant assumed speed and handoff time, considers pickup deadlines and NGO availability cutoff, and shows excluded stops and estimated time buffers.
- Planner runs on the client using authenticated data, does not save or change any claims, and must be recalculated before departure. It assumes one trip starting at registered NGO location now, no unloading en route, and does not include return time in the suggested collection time.
- Dashed lines are straight-line planning legs, not road routing, actual ETA, GPS tracking, or traffic. Check actual routes and storage/food safety independently.
- Leaflet uses OpenStreetMap standard tiles for a low-traffic hackathon demo, with attribution. Internet access is required for the map imagery; markers and lists still work when tiles fail. Tile requests reveal map viewport to the third-party map provider. Use synthetic donation coordinates for demo. Use an appropriate managed or self-hosted tile provider for production; optional VITE_MAP_TILE_URL and VITE_MAP_ATTRIBUTION can configure a provider. Do not prefetch bulk tiles.
- Node unit tests and production build, mocked NGO map markers, selection, route planning and mobile viewport were checked. Actual AWS records and live tile availability still require testing on your Mac.
