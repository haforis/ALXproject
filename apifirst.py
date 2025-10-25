# legal_doc_analyzer.py
import streamlit as st
import os
import requests
import io
from docx import Document
from PyPDF2 import PdfReader
from langdetect import detect
from azure.ai.translation.text import TextTranslationClient
from azure.core.credentials import AzureKeyCredential
import openai
# ------------------------------------------------------------
# ⚙️ CONFIGURATION
# ------------------------------------------------------------
HF_MODEL_ID = "mrm8488/T5-base-finetuned-cuad" 
HF_TOKEN = os.getenv("HF_TOKEN")
  
AZURE_TRANSLATOR_KEY = os.getenv("AZURE_TRANSLATOR_KEY")
AZURE_TRANSLATOR_ENDPOINT = "https://salahalali.cognitiveservices.azure.com/"
AZURE_TRANSLATOR_REGION = "qatarcentral"
api_key= os.getenv("OPENAI_API_KEY")
client = openai.OpenAI(api_key)
def get_chatgpt_response(prompt, model_name="gpt-4o-mini"):
    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "Answer the user's question in 3–4 sentences only. Be clear about which side you support, or the closest stance."},
                {"role": "user", "content": prompt}
            ]
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error getting ChatGPT response: {e}")
        return "Error"
# ------------------------------------------------------------
# ⚙️ API CLIENTS
# ------------------------------------------------------------

TemplatewithConutry = """
Based on the following text that is taken from a contract document, and based on the laws of the country
specified, I want you to analyze it and produce the following:
1 - Extracted contract information (eg. contracting parties, effective dates, governing laws, financial terms, etc),
2-  Give me details on the missing information from the document if there is any,
3 - Analysis of potenial risks, such as non-standard clauses,
4 - Give me legal advice on what to change in the document, opinions, or law comparisons,
5 - Summarized overview of extracted infromation, missing items, and potential risks.
The country/region is: {country}
text from legal document: {text}
"""

Template = """
Based on the following text that is taken from a contract document, and based on the laws of the country
specified, I want you to analyze it and produce the following:
1 - Extracted contract information (eg. contracting parties, effective dates, governing laws, financial terms, etc),
2-  Give me details on the missing information from the document if there is any,
3 - Analysis of potenial risks, such as non-standard clauses,
4 - Give me legal advice on what to change in the document, opinions, or law comparisons,
5 - Summarized overview of extracted infromation, missing items, and potential risks.
text from contract document: {text}
"""

translator_client = TextTranslationClient(
    endpoint=AZURE_TRANSLATOR_ENDPOINT,
    credential=AzureKeyCredential(AZURE_TRANSLATOR_KEY)
)

def query_huggingface(model_id, token, text):
    country = ""
    user_country = True
    if country == "":
        user_country = True
    """Send text to the Hugging Face inference API."""
    headers = {"Authorization": f"Bearer {token}"}
    API_URL = f"https://api-inference.huggingface.co/models/{model_id}"
    if user_country ==True:
        prompt = TemplatewithConutry.format(country=country, text=text)
    else:
        prompt = Template.format(text=text)
    
    payload = {"inputs": f"For the following text from a legal : {text}", "parameters": {"max_new_tokens": 256}}
    response = requests.post(API_URL, headers=headers, json=payload, timeout=120)
    return response

def translate_text(text, to_language="en"):
    """Translate text to target language using Azure Translator."""
    response = translator_client.translate(
        body=[{"text": text}],
        to_language=[to_language]
    )
    return response[0].translations[0].text

def extract_text_from_file(file):
    """Extract text from DOCX, PDF, or TXT file."""
    if file.name.endswith(".pdf"):
        pdf = PdfReader(io.BytesIO(file.read()))
        return "\n".join([page.extract_text() or "" for page in pdf.pages])
    elif file.name.endswith(".docx"):
        doc = Document(io.BytesIO(file.read()))
        return "\n".join([para.text for para in doc.paragraphs])
    else:
        return file.read().decode("utf-8", errors="ignore")

# ------------------------------------------------------------
# 🧠 STREAMLIT INTERFACE
# ------------------------------------------------------------
st.title("⚖️ Multilingual Legal Document Analyzer")
st.write("Upload a contract (Arabic or English). The app detects language, translates if needed, and summarizes key insights.")

user_token = st.text_input("Enter your Hugging Face API Token (optional)", type="password")
if user_token:
    HF_TOKEN = user_token

uploaded_file = st.file_uploader("📂 Upload your contract (DOCX, PDF, or TXT)", type=["docx", "pdf", "txt"])
if st.button("🔍 Analyze Document") and uploaded_file:
    with st.spinner("Extracting and analyzing document..."):
        text = extract_text_from_file(uploaded_file)

        if not text.strip():
            st.error("The file appears to be empty or unreadable.")
            st.stop()

        try:
            lang = detect(text[:500])
        except Exception:
            lang = "unknown"

        st.info(f"Detected language: **{lang.upper()}**")

        # Step 1: Translate if Arabic
        if lang == "ar":
            st.write("🌐 Translating Arabic contract to English...")
            try:
                text_en = translate_text(text, to_language="en")
            except Exception as e:
                st.error(f"Translation failed: {e}")
                st.stop()
        else:
            text_en = text

        # Step 2: Send to legal model
        st.write("🤖 Analyzing legal content using CUAD model...")
        resp = query_huggingface(HF_MODEL_ID, HF_TOKEN, text_en[:4000])  # limited to 4k chars

        if resp.status_code == 200:
            try:
                data = resp.json()
                summary = data[0]["generated_text"] if isinstance(data, list) else str(data)

                st.subheader("📜 Legal Summary / Analysis")
                st.write(summary)

                # Step 3: Optional re-translate back to Arabic
                if lang == "ar":
                    st.write("🔁 Translating summary back to Arabic...")
                    summary_ar = translate_text(summary, to_language="ar")
                    st.subheader("📄 Arabic Summary")
                    st.write(summary_ar)

                # Step 4: Suggested review points
                st.subheader("💬 Suggested Next Steps")
                st.write(
                    "- Review key obligations and liabilities.\n"
                    "- Verify party names, dates, and jurisdictions.\n"
                    "- Check for missing clauses or ambiguous terms.\n"
                    "- Ensure all references comply with local regulations."
                )

            except Exception as e:
                st.error(f"Error parsing model output: {e}")
                st.text(resp.text)
        else:
            st.error(f"Request failed ({resp.status_code}): {resp.text}")
