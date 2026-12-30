# md2pdf — macOS Finder Quick Actions & Local-First Document/Media Toolkit

A suite of **macOS Finder Quick Actions**, **Services**, and **CLI tools** for converting documents, transcribing audio/video, generating audio narration, decoding QR codes, and speeding up everyday Finder workflows — built **local-first** for privacy and speed.

## What Gets Installed

Everything is selectable during `./install.sh` — install all of it or pick only the actions you want.

| Action / Power | CLI | How It Runs |
|---|---|---|
| **Convert MD to PDF** — Themed PDFs (7 CSS themes + Mermaid diagram rendering) | `md2pdf` | 100% local (Node.js) |
| **Convert PDF to MD** — Text extraction, OCR fallback, per-page AI cleanup, diagram-to-Mermaid | `pdf2md` | Local OCR; optional local LLM (Ollama / LM Studio / llama.cpp) or cloud LLM |
| **Transcribe Audio to MD** — Audio & video transcription with automatic speaker diarization | `audio2md` | Local Whisper + local `pyannote` on Apple Silicon MPS; prompts before any optional ElevenLabs cloud upload |
| **Create Audio Narration** — Turn `.md` files into spoken MP3 (exact or AI-summarized) | `md2audio` | Local macOS voice (or optional ElevenLabs TTS); optional local or cloud LLM for summaries |
| **Decode QR Code On Screen** — Global hotkey to drag-select any QR code on screen → clipboard | `qr2clip` | 100% local (`zxing-cpp`, handles center logos) |
| **Decode QR Code in Image** — Right-click any image file to decode QR → clipboard | `qr2clip` | 100% local (`zxing-cpp`) |
| **Copy File Contents** — Copy text as text, images as image data, binaries/PDFs as Finder references | — | 100% local |
| **Copy Path** — Copy full POSIX path of any file or folder | — | 100% local |
| **New Text File Here... / Next To This...** — Create and open a new `.txt` file right in Finder | — | 100% local |
| **Open Folder with VS Code / Cursor / Devin / Fork** — Launch your editor or git client directly on a folder | — | 100% local |

### Contextual Finder Quick Actions

macOS automatically filters the Quick Actions menu by what you right-click — folder actions only appear on folders, `Convert PDF to MD` only appears on PDFs, and `Decode QR Code in Image` only appears on images:

| Right-click a Folder | Right-click a PDF |
|---|---|
| ![Folder Quick Actions](docs/images/qa-folder.png) | ![PDF Quick Actions](docs/images/qa-pdf.png) |

| Right-click a Markdown / Audio File | Right-click an Image |
|---|---|
| ![File Quick Actions](docs/images/qa-file.png) | ![Image Quick Actions](docs/images/qa-image.png) |

## Local Models & Privacy First

This toolkit is designed to keep your files on your Mac by default:

- **Audio & Video Transcription (`audio2md`):** Runs `faster-whisper` and `pyannote/speaker-diarization-3.1` locally (accelerated on Apple Silicon **MPS** when available). If you also configure an optional ElevenLabs API key, `audio2md` **always pops up a confirmation dialog** (defaulting to **Keep Local**) before uploading any audio — declining keeps multi-speaker diarization 100% local.
- **Local LLMs for PDF Cleanup, Vision & Summaries (`pdf2md`, `md2audio`):** Point to any OpenAI-compatible local server (Ollama, LM Studio, `llama-server` / `model_serve`, vLLM) via `~/.config/md2pdf/.env`:
  ```bash
  MD2PDF_LLM_BASE_URL=http://127.0.0.1:5846/v1
  MD2PDF_LLM_MODEL=your-text-model
  # Optional: separate vision model for PDF images/diagrams (defaults to MD2PDF_LLM_MODEL)
  MD2PDF_LLM_VISION_MODEL=your-vision-model
  # Optional: strict local-only mode — never fall back to cloud LLMs if the local server is down
  MD2PDF_LLM_LOCAL_ONLY=1
  ```
  When configured, the local endpoint takes top priority over cloud providers (`Anthropic` → `OpenAI` → `OpenRouter`).
- **macOS Keychain for API Keys:** `./install.sh` stores optional API keys/tokens (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `HUGGINGFACE_TOKEN`, `ELEVENLABS_API_KEY`) in your macOS login **Keychain** (`md2pdf:<KEY>`, also reading existing `apikey:<KEY>` entries) rather than plaintext files. Non-secret preferences (voice ID, local LLM URL/model) live in `~/.config/md2pdf/.env`.

## Installation

### Requirements

- **macOS** (Finder Services / Shortcuts Quick Actions)
- **Node.js** (v14+) — for `md2pdf` and Mermaid rendering
- **Python 3.12–3.14** — managed automatically in an isolated `~/.md2pdf-venv` (`install.sh` prefers a standalone `uv`-managed Python so Homebrew Python upgrades cannot break the venv, falling back to `PATH`/Homebrew)
- **tesseract** — OCR engine for image-based PDFs (installed via Homebrew by `install.sh` if missing)
- **ffmpeg** — required for video transcription and long audio narration (`brew install ffmpeg`)

All Python packages (`pymupdf4llm`, `pytesseract`, `Pillow`, `faster-whisper`, `zxing-cpp`, plus optional `anthropic`, `openai`, `pyannote.audio`, `elevenlabs`) and Node tools (`md-to-pdf`, `@mermaid-js/mermaid-cli`) are installed automatically into isolated `~/.md2pdf-venv` and `~/.md2pdf-node` directories.

### Install

```bash
git clone https://github.com/FellowTraveler/md2pdf.git
cd md2pdf
./install.sh
```

This installs:
- CLI scripts (`md2pdf`, `pdf2md`, `audio2md`, `md2audio`, `qr2clip`) to `~/bin/`
- Isolated Python venv (`~/.md2pdf-venv`) and Node tools (`~/.md2pdf-node`)
- Theme CSS files to `~/.md2pdf-themes/` and helpers to `~/.config/md2pdf/`
- Selected Finder Quick Actions as Finder Services (`~/Library/Services/`) and/or macOS Shortcuts

If `~/bin` is not in your PATH, add `export PATH="$HOME/bin:$PATH"` to your shell profile.

### Uninstall

```bash
cd md2pdf
./uninstall.sh
```

This removes scripts, themes, and Automator workflows. **Shortcuts must be removed manually** — open the Shortcuts app, select the shortcuts you want to remove, and press Delete. macOS does not provide a way to remove Shortcuts from the command line.

## Usage

```
md2pdf - Convert Markdown to beautiful PDFs

USAGE:
    md2pdf <file.md> [theme]     Convert markdown to PDF
    md2pdf --list                List available themes
    md2pdf --help                Show this help

OUTPUT:
    Creates a PDF file with the same name as the input file.
    Example: README.md -> README.pdf

THEMES:
    academic
    claude
    dark
    executive
    github
    minimal
    modern

EXAMPLES:
    md2pdf README.md             # -> README.pdf (default: executive)
    md2pdf README.md minimal     # -> README.pdf (minimal theme)
    md2pdf docs/guide.md modern  # -> docs/guide.pdf (modern theme)
```

### Output

Creates a PDF with the same name as the input file:
- `README.md` → `README.pdf`
- `docs/guide.md` → `docs/guide.pdf`

### Examples

```bash
md2pdf README.md              # Uses default theme (executive)
md2pdf README.md minimal      # Uses minimal theme
md2pdf docs/guide.md modern   # Convert with modern theme
```

### Commands

```bash
md2pdf --list    # List available themes with descriptions
md2pdf --help    # Show help
```

### Mermaid Diagrams

Mermaid diagram blocks are automatically pre-rendered before PDF conversion:

````markdown
```mermaid
graph TD
    A[Start] --> B{Decision}
    B -->|Yes| C[Do it]
    B -->|No| D[Skip]
```
````

Requires Node.js. `install.sh` installs `md-to-pdf` and `@mermaid-js/mermaid-cli` into `~/.md2pdf-node`, fetching the latest versions on every run — re-run `./install.sh` periodically to pick up security patches.

## Themes

| Theme | Description |
|-------|-------------|
| **executive** | Professional corporate style with navy blue accents. Default. |
| **minimal** | Clean, sparse design with maximum whitespace. |
| **academic** | Traditional serif typography for papers and articles. |
| **modern** | Contemporary tech documentation style. |
| **github** | GitHub's markdown rendering style. |
| **dark** | Dark background with light text. |
| **claude** | Claude Desktop's warm, clean aesthetic. |

Run `md2pdf --list` for detailed theme descriptions.

## Custom Themes

Add your own CSS files to `~/.md2pdf-themes/` and they'll appear in the theme list.

## pdf2md

Convert PDF files to Markdown. Handles both text-based and image-based (scanned) PDFs.

```
pdf2md - Convert PDF files to Markdown

USAGE:
    pdf2md <file.pdf>     Convert PDF to Markdown
    pdf2md --help         Show this help

OUTPUT:
    Creates a Markdown file with the same name as the input file.
    Example: README.pdf -> README.md
```

### How It Works

1. **Text extraction** — Uses `pymupdf4llm` (`page_chunks=True`) to extract per-page text and formatting, with built-in Tesseract OCR for embedded text images.
2. **OCR fallback** — If no text is found (scanned PDFs), renders pages at 300 DPI and runs local `tesseract` OCR.
3. **AI cleanup** (optional) — If a local LLM (`MD2PDF_LLM_BASE_URL` + `MD2PDF_LLM_MODEL`) or cloud API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `OPENROUTER_API_KEY`) is configured, cleans up one page chunk at a time with an anti-drop guard so sections are never silently omitted.
4. **Image & diagram extraction** (optional) — Uses your configured local or cloud vision model to classify embedded images and vector drawings:
   - **Technical diagrams** — saved as `<name>_p<page>_img<n>.png` alongside the `.md` file and converted to a `\`\`\`mermaid` block
   - **Data tables / non-duplicate figures** — converted to Markdown tables (text screenshots already extracted in step 1–3 are automatically skipped and deduplicated)

### Examples

```bash
pdf2md document.pdf              # -> document.md
pdf2md scanned-doc.pdf           # OCR + optional local/cloud AI cleanup
```

### Configuring AI Cleanup & Vision

You can use a **local OpenAI-compatible LLM** (see [Local Models & Privacy First](#local-models--privacy-first)) or a **cloud API key** (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `OPENROUTER_API_KEY`).

`./install.sh` stores cloud keys securely in macOS Keychain (`md2pdf:<KEY>`), so they work in both Terminal and Finder Quick Actions. You can also export keys in your terminal or place them in `~/.config/md2pdf/.env`. Without any LLM configured, `pdf2md` still works locally using `pymupdf4llm` + `tesseract`.

## Transcribe Audio to MD

Right-click any audio or video file in Finder → Quick Actions → **Transcribe Audio to MD**

Transcribes the audio and saves a `.md` file with the same name next to the original. Select multiple files to batch-transcribe. **No API keys or accounts required** — works out of the box using local `faster-whisper`.

**Supported audio:** `.aac`, `.mp3`, `.m4a`, `.wav`, `.ogg`, `.flac`, `.opus`, `.wma`, `.caf`
**Supported video:** `.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`, `.m4v`, `.wmv`, `.flv`, `.ts`, `.mts` (audio track extracted locally via `ffmpeg`)

### How it works

Whisper always runs locally first. If `HUGGINGFACE_TOKEN` is configured, speaker detection runs locally via `pyannote/speaker-diarization-3.1` (accelerated on Apple Silicon **MPS** when available). If multiple speakers are detected and `ELEVENLABS_API_KEY` is configured, a confirmation dialog asks whether to **Keep Local** (default) or **Upload to ElevenLabs** — sensitive recordings never leave your Mac without explicit approval.

| Setup | What you get |
|---|---|
| Nothing (default) | Raw transcript via local Whisper — 100% local, no signup |
| `HUGGINGFACE_TOKEN` | Automatic speaker identification via local `pyannote` (MPS-accelerated) — still 100% local |
| `HUGGINGFACE_TOKEN` + `ELEVENLABS_API_KEY` | Prompts before uploading multi-speaker recordings to ElevenLabs; declining stays 100% local |

### Optional: speaker identification

Skip this if you just want a plain transcript. Only needed if you record conversations with multiple people and want them labeled by speaker.

1. Create a free account at [huggingface.co](https://huggingface.co)
2. Get a token at <https://huggingface.co/settings/tokens>
3. Accept model terms (while signed in) at:
   - <https://huggingface.co/pyannote/speaker-diarization-3.1>
   - <https://huggingface.co/pyannote/segmentation-3.0>
4. Add to `~/.config/md2pdf/.env`:
   ```
   HUGGINGFACE_TOKEN=hf_your_token_here
   ```

### Optional: ElevenLabs cloud transcription

Skip this unless you want higher-quality transcription on multi-speaker recordings. ElevenLabs is never called for single-speaker audio.

1. Create an account at [elevenlabs.io](https://elevenlabs.io)
2. Get your API key at <https://elevenlabs.io/app/settings/api-keys>
3. Add to `~/.config/md2pdf/.env`:
   ```
   ELEVENLABS_API_KEY=sk_your_key_here
   ```

## Create Audio Narration

Right-click any `.md` file in Finder → Quick Actions → **Create Audio Narration**

Converts a Markdown file to an MP3 audio narration saved next to the original. Works out of the box using the macOS system voice — no API keys required.

**Supported input:** `.md` files only. Running on other file types shows an error dialog.

### How it works

Each time you run the action, two dialogs appear:

1. **Narration style** — Choose between:
   - *Exact transcript* — narrates the document word for word (markdown formatting stripped)
   - *Summary narration* — uses an LLM to condense the document before narrating (requires an LLM API key)

2. **Voice** — Choose from a curated list of ElevenLabs voices, macOS system voice, or search ElevenLabs for any voice by name

Output is saved as `<filename>.mp3` next to the source file.

### Optional: ElevenLabs TTS

For higher-quality narration, add an ElevenLabs API key:

1. Get a key at <https://elevenlabs.io/app/settings/api-keys>
2. Add to `~/.config/md2pdf/.env`:
   ```
   ELEVENLABS_API_KEY=sk_your_key_here
   ELEVENLABS_VOICE_ID=0hh7H4ZVAtaGpm1VZyEN   # David (default)
   ```

Or re-run `./install.sh` to configure interactively.

### Long documents

Long Markdown files are automatically split into chunks and concatenated — no manual splitting needed. Requires `ffmpeg` (`brew install ffmpeg`).

## Decode QR Code On Screen

Press a hotkey, drag a box around a QR code anywhere on screen — a browser tab, a PDF, a photo — and the decoded text is copied to your clipboard. A notification confirms what was copied; nothing is opened automatically.

Decoding uses [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp), which reads QR codes that have a logo or image in the center (a style `zbar` often fails on).

```bash
qr2clip                # drag-select on screen -> clipboard
qr2clip poster.png     # decode an image file -> stdout
qr2clip --copy poster.png   # decode an image file -> clipboard + notification
```

For QR codes saved as image files, right-click the file in Finder and choose **Decode QR Code in Image** (under Quick Actions or Services). It copies the decoded text the same way and never opens it — a QR code can point anywhere.

### Setup

1. Select **Decode QR Code On Screen** when running `./install.sh`. It installs as a Service that works in every app (it is not a Finder right-click action and has no Shortcuts-app version).
2. Bind a hotkey: **System Settings → Keyboard → Keyboard Shortcuts → Services → General → Decode QR Code On Screen**. The installer never touches this binding, so reinstalling does not reset it.
3. The first time you use it, grant **Screen Recording** permission when System Settings opens, then try again.

### Troubleshooting: "Screen Recording permission needed"

Screen capture is gated by a system-level privacy permission (`kTCCServiceScreenCapture`). The process that launches the capture needs its own explicit grant under **System Settings → Privacy & Security → Screen Recording** — being an automation tool does not grant it. Without it, macOS shows no prompt and no error: the capture simply comes back empty. `qr2clip` detects this and tells you, rather than reporting "no QR code found".

**System Audio Recording** is a separate, adjacent permission. Having it does not enable screen capture.

| Notification | Meaning |
|---|---|
| QR code copied: … | Success — paste anywhere |
| No QR code found in that selection | The capture worked, but no code could be read. Select the whole code with a little margin. |
| Capture cancelled | You pressed Esc |
| Screen Recording permission needed | The capture was blocked; grant the permission and retry |

## Finder Quick Actions

The installer adds right-click context menu actions for macOS Finder:

- **Convert MD to PDF** — Right-click any `.md` file to convert it to PDF
- **Convert PDF to MD** — Right-click any `.pdf` file to convert it to Markdown
- **Transcribe Audio to MD** — Right-click any audio or video file to transcribe it locally (with optional diarization)
- **Create Audio Narration** — Right-click any `.md` file to generate an MP3 narration (local macOS voice or ElevenLabs)
- **Decode QR Code in Image** — Right-click any image file to copy its QR payload to the clipboard
- **Decode QR Code On Screen** — Global hotkey-driven Service available in any app (see [Decode QR Code On Screen](#decode-qr-code-on-screen))
- **Copy File Contents** — Copy a file's contents to the clipboard (text files as text, images as images, PDFs/binaries as file references)
- **Copy Path** — Copy the full path of any file or folder
- **New Text File Here...** — Right-click a folder to create a new text file inside it
- **New Text File Next To This...** — Right-click any file or folder to create a new text file next to it
- **Open Folder with VS Code / Cursor / Devin / Fork** — Open a folder directly in your editor or git client

On older macOS, these appear under **Services** in the Finder right-click menu. On modern macOS (Sequoia+), the installer offers to install them as **Shortcuts**, which appear under **Quick Actions** in the right-click menu. You can selectively choose which actions to install.

### Shortcuts Setup (Sequoia+)

After the installer finishes, complete these steps:

1. Open the **Shortcuts** app → **Settings** (Cmd+,) → **Advanced** → check **Allow Running Scripts**
2. **Restart your Mac** — macOS requires a restart for newly installed shortcuts to appear in Finder's Quick Actions menu
3. Right-click any file or folder in Finder → **Quick Actions** → **Customize...** → toggle on the actions you want

You can safely enable all of them — macOS automatically shows only the relevant shortcuts based on what you right-click (folder-only actions appear for folders, PDF actions appear for PDFs, etc.).

The first time you run each shortcut, macOS will ask for permission to run a script. Click **Always Allow** to avoid being asked again.

### Known Limitations

- **Folder-only actions** (like "Open Folder with VS Code") only appear when right-clicking folders, even though they show in the Customize list for all contexts.
- **Convert MD to PDF** and other file actions may appear for all file types in the Quick Actions menu. macOS Shortcuts does not support filtering by file extension — only by broad categories (files, folders, PDFs, images, etc.). The scripts handle incorrect file types gracefully.
- **Convert PDF to MD** is restricted to PDF files only via the `WFPDFContentItem` content class.
- **Removing Shortcuts** must be done manually — open the Shortcuts app, select the shortcuts, and press Delete. macOS does not provide a way to remove Shortcuts from the command line.

## Author

- Chris Odom - [GitHub](https://github.com/fellowtraveler)
- Contact: [chris@texasfortress.ai](mailto:chris@texasfortress.ai)
- [Become a sponsor for Chris](https://github.com/sponsors/fellowtraveler)
- [![Tip Chris in Crypto](https://tip.md/badge.svg)](https://tip.md/FellowTraveler)

## License

MIT
