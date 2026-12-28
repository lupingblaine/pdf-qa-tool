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
