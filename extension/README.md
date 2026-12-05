# EventRadar Quick Add — Browser Extension

[Türkçe Dokümantasyon](README.tr.md)

Save tech events from any webpage to **EventRadar** in one click.

## How It Works

1. **Instant Extraction (<50ms):** When you click the extension icon on any webpage, it immediately reads structured metadata (`schema.org/Event` JSON-LD, OpenGraph tags, `<time>` elements, and page title/URL) to populate the form.
2. **Silent Background Autofill:** If the event date or description is missing from the page's metadata, the extension quietly runs a local WebGPU engine (`@mlc-ai/web-llm` in an offscreen document) to extract and fill only the missing, untouched fields—without interrupting your workflow or showing any AI setup dialogs.
3. **Graceful Fallback:** On pages without WebGPU support or restricted browser pages (`chrome://`), it seamlessly falls back to instant metadata extraction and manual entry.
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
