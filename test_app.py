import json
import os
import unittest
from io import BytesIO
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from streamlit.testing.v1 import AppTest

from utils import select_chunks


def sample_pdf(text):
    writer = PdfWriter()
    page = writer.add_blank_page(400, 400)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = stream
    data = BytesIO()
    writer.write(data)
    return ("sample.pdf", data.getvalue(), "application/pdf")


class AppTests(unittest.TestCase):
    def test_retrieval(self):
        chunks = [(i, "ordinary text") for i in range(1, 100)]
        chunks[73] = (74, "The code is LIME42.")
        self.assertIn(chunks[73], select_chunks(chunks, "What is the code?", []))

    @patch.dict(os.environ, {"OPENAI_API_KEY": "", "GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""})
    @patch("utils.genai.Client")
    @patch("utils.OpenAI")
    def test_provider_switch(self, openai, gemini):
        gpt = openai.return_value.__enter__.return_value.responses.create
        google = gemini.return_value.__enter__.return_value.interactions.create
        gpt.return_value.output_text = "LIME42 [p. 1]"
        google.return_value.output_text = "Gemini answer"
        app = AppTest.from_file("main.py", default_timeout=10).run()
        app.file_uploader[0].set_value(sample_pdf("The code is LIME42.")).run()
        self.assertTrue(app.chat_input[0].disabled)
        app.text_input[0].set_value("first").run()
        app.chat_input[0].set_value("What is the code?").run()
        self.assertIn("LIME42", gpt.call_args.kwargs["input"])
        self.assertEqual(app.chat_message[-1].markdown[0].value, "LIME42 [p. 1]")
        app.radio[0].set_value("Gemini").run()
        self.assertFalse(app.chat_message)
        self.assertTrue(app.chat_input[0].disabled)
        app.text_input[0].set_value("second").run()
        app.selectbox[0].set_value("gemini-3.6-flash").run()
        app.chat_input[0].set_value("Summarize").run()
        self.assertEqual(google.call_args.kwargs["model"], "gemini-3.6-flash")
        self.assertEqual(gemini.call_args.kwargs["api_key"], "second")
        self.assertFalse(json.loads(google.call_args.kwargs["input"])["previous_turns"])
        self.assertEqual(app.chat_message[-1].markdown[0].value, "Gemini answer")
        app.radio[0].set_value("OpenAI").run()
        self.assertEqual(app.text_input[0].value, "first")
        self.assertEqual(len(app.chat_message), 2)
        gpt.assert_called_once()
        app.chat_input[0].set_value("Repeat it").run()
        self.assertEqual(len(json.loads(gpt.call_args.kwargs["input"])["previous_turns"]), 1)
        app.file_uploader[0].set_value(sample_pdf("New document")).run()
        self.assertFalse(app.chat_message)
        app.radio[0].set_value("Gemini").run()
        self.assertEqual(app.selectbox[0].value, "gemini-3.6-flash")
        self.assertFalse(app.chat_message)
        google.side_effect = RuntimeError("private error details")
        app.chat_input[0].set_value("Try again").run()
        self.assertNotIn("private", app.error[0].value)
        self.assertFalse(app.exception)

    def test_empty_pdf(self):
        app = AppTest.from_file("main.py", default_timeout=10).run()
        app.file_uploader[0].set_value(sample_pdf("")).run()
        self.assertIn("OCR", app.warning[0].value)
        self.assertFalse(app.chat_input)
