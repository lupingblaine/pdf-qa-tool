# PDF Q&A

Ask questions about a text-based PDF in Streamlit. Choose OpenAI GPT or
Google Gemini in the sidebar. The app uses the OpenAI Responses API and
the Gemini Interactions API.

## Run locally

Use Python 3.11 or newer. Tested on Python 3.14.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run main.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501 and choose a provider. Enter an
[OpenAI key](https://platform.openai.com/api-keys) or a
[Gemini key](https://aistudio.google.com/apikey) in the sidebar.
Only the selected provider needs a key. Alternatively, set
`OPENAI_API_KEY` or `GEMINI_API_KEY` before starting the server.
Gemini also accepts `GOOGLE_API_KEY` as a fallback. A sidebar key
overrides the corresponding environment value for this session.

Select a preset or type a compatible model ID and press Enter. Defaults
are `gpt-5.4-mini` and `gemini-3.8-flash`. Model access and charges depend
on your API account. Upload a PDF, then submit a question in the chat box.
Switching providers restores each provider's model and conversation.
Changing the PDF clears both chats.

## Document handling

- Text is extracted in memory. Scanned pages require OCR before upload.
- Each question sends up to ten overlapping text excerpts with page numbers,
  the question and up to four recent turns from the same provider to the
  selected API. Both requests use `store=False`.
- Long documents use local keyword ranking or a sample of passages for broad
  questions. This can miss paraphrases and details outside the selected
  passages. Check citations against the original PDF.
- Keep the server local when using personal environment keys. Anyone with
  access to the app can make requests with those keys.

## Tests

Run `python -m unittest -v` from the activated environment. The tests use a
generated PDF and simulated model responses. They require no API credentials.
## Packaged distribution and automatic updates

Requires Python 3.12 (with pip/venv) and Internet access for dependencies. Download the versioned ZIP from GitHub Releases, extract it, and run `python launcher.py`. The first run installs an isolated virtual environment, runs the original app's tests, and launches Streamlit locally. No API keys or user files are packaged; configure API credentials in the UI as before.

On later starts the launcher checks the latest stable GitHub release. A newer release is downloaded, SHA-256-checked against GitHub asset metadata, checked for exact archive contents and version, installed into a new isolated directory, and tested before the active pointer is atomically changed. Network or validation failures retain the previous installed version. This is a Python source ZIP distribution, not a native executable or OS installer; digest checking is not code signing.

- `python launcher.py --no-update`: run without checking for updates.
- `python launcher.py --install-only`: install/check without opening Streamlit.
- `python launcher.py --rollback --no-update`: activate the previous successful installation.
- `python launcher.py --home /path/to/app-data`: customize install location.

Keep the extracted launcher as the entry point. Do not start multiple installers against the same install directory simultaneously. The release assets contain application sources and pinned direct dependencies; dependency resolution still uses pip and requires access to its package index.

## Maintainer workflow

Run `python -m unittest -v test_app test_release`, then `python build_release.py` to produce a ZIP/checksum. Increment VERSION for each stable release. GitHub Actions tests on branch pushes and PRs, then publishes new versions from main only after passing tests. Existing releases are not replaced. A manually published release must use the same asset naming scheme and GitHub-provided digest. The current launcher protocol must remain backward compatible or be distributed as a new bootstrap.

The release smoke job exercises the real published v1.0.0 package as a bootstrap, installs it into an isolated directory, downloads the newer stable release through the launcher, checks the active version, and rolls back. v1.0.1 is a release-engineering validation increment; it does not change the app's business features.
