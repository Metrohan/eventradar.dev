# EventRadar Quick Add — Browser Extension

[Türkçe Dokümantasyon](README.tr.md)

Save tech events from any webpage to **EventRadar** in one click.

## How It Works

1. **Instant Extraction (<50ms):** When you click the extension icon on any webpage, it immediately reads structured metadata (`schema.org/Event` JSON-LD, OpenGraph tags, `<time>` elements, and page title/URL) to populate the form.
2. **Opt-in Smart Autofill:** Disabled by default. Users can opt in via the **Smart Autofill** toggle in the popup (with a clear notice about the one-time ~350 MB on-device download). When enabled and a page is missing its date or description, an on-device model fills only the missing, untouched fields. Nothing is downloaded or executed unless you opt in.
3. **Graceful Fallback:** On devices without WebGPU support or restricted browser pages (`chrome://`), it falls back to instant metadata extraction and manual entry.
4. **Direct Submission:** Submits the event to `POST /api/event-requests` on EventRadar.

## Installation (Chrome / Chromium)

1. Install dependencies and build the extension:
   ```bash
   cd extension
   npm install
   npm run build
   ```
   *(For local backend testing against `http://localhost:8000`, run `npm run build:local` instead.)*
2. Open `chrome://extensions` in your browser.
3. Enable **Developer mode** (top right).
4. Click **Load unpacked** and select the `extension/dist` directory.
5. Pin **EventRadar Quick Add** to your toolbar.

## Usage

1. Navigate to any event page, blog post, or announcement.
2. Click the **EventRadar Quick Add** icon in your toolbar.
3. Review the pre-filled fields (URL, Title, Date, Description) and optionally add your email.
4. Click **Submit Event**.

## Development & Testing

- **Watch mode:** `npm run dev`
- **Unit tests:** `npm test`
- **Production build:** `npm run build` (`https://eventradar.dev`)
- **Local backend build:** `npm run build:local` (`http://localhost:8000`)
