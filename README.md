# Torrent.ai new releases for Home Assistant

Browse recent uploads from your Torrent.LT / Torrent.ai indexer in Prowlarr. The dashboard card has Movies, TV shows and Animacija tabs, an LT title filter and a configurable row limit. When the indexer supplies a cover, its poster appears beside the title. Each row shows the release title, upload age, size and reported seeder count. Select a linked title to open its Torrent.ai details page in a new tab. The integration refreshes every 15 minutes and keeps the Prowlarr key on the Home Assistant server.

## Install

1. In HACS, open Custom repositories, add `https://github.com/akugiz/torrentai` as **Integration**, and download **Torrent.ai New Releases**. For manual installation, copy `custom_components/torrentai` into Home Assistant's `config/custom_components/`.
2. Restart Home Assistant. Under **Settings → Devices & services → Add integration**, select **Torrent.ai New Releases**.
3. Enter the Prowlarr base URL reachable from Home Assistant, its API key (Prowlarr **Settings → General**) and the numeric Torrent.LT indexer ID. In Prowlarr, use the indexer's **Copy Torznab Feed** button. In a URL ending in `/7/api`, the ID is `7`. Keep the feed URL private.
4. In **Settings → Dashboards → Resources**, add `/torrentai-assets/torrentai-card.js?v=7` as a JavaScript module. Turn on Advanced mode in your Home Assistant profile if Resources is hidden.
5. Refresh the dashboard and add the **Torrent.ai new releases** card. Select its sensor in the visual editor. The editor also lets you choose categories, set the number of rows (1–50 per tab) and enable the LT filter by default.

The sensor reports the number of releases in the latest three feed pages (up to 50 per category). TV shows requests Serialai and Serialai HD. Animacija requests Animacija and Animacija HD, including Anime and 3D. For existing cards with a saved tab selection, add Animacija in the card editor under Categories. The LT switch matches language markers in release titles, including LT/EN and 2xLT. An upload date is the date the release was posted to the tracker.

## Example card

```yaml
type: custom:torrentai-card
entity: sensor.torrent_ai_new_releases
categories:
  - movies
  - tv
  - animation
limit: 10
lt_only: false
```

Choose the actual entity ID shown on your integration page if it differs.

## Torrent.ai categories

Open **Categories** on any tab. Tick a group (Filmai, Filmai HD, Animacija, Animacija HD, Serialai or Serialai HD) to include all its variants, or tick individual languages. Clearing the selections for a tab shows its full feed. Use **Default Torrent.ai filters** in the card editor to keep a selection after a reload.

Filters apply to the latest 50 rows fetched for each broad tab. Exact matches use the indexer-specific category IDs returned by Prowlarr. The separate LT only switch still filters release titles.

## Downloads

For Home Assistant administrators, **Download** submits the selected Movies release to Radarr or the selected TV shows release to Sonarr. Set up one Home Assistant integration for each manager you use. Each manager needs a configured download client and network access to the Prowlarr download URL. The card uses the manager connection already stored in Home Assistant.

Add and monitor the movie or series first (e.g. through Seerr). The manager evaluates the exact release against its library and profiles. If accepted, it handles the transfer through its download client and can import the completed files. A rejection appears under the button. Previously submitted standalone qBittorrent jobs are unaffected.
