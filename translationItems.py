import os
import json
import time
from azure.core.credentials import AzureKeyCredential
from azure.ai.translation.text import TextTranslationClient

AZURE_TRANSLATOR_KEY = os.getenv("AZURE_TRANSLATOR_KEY")

AZURE_TRANSLATOR_ENDPOINT = os.getenv("AZURE_TRANSLATOR_ENDPOINT", "https://salahalali.cognitiveservices.azure.com/")
AZURE_TRANSLATOR_REGION = os.getenv("AZURE_TRANSLATOR_REGION", "qatarcentral")

translator_client = TextTranslationClient(
    endpoint=AZURE_TRANSLATOR_ENDPOINT,
    credential=AzureKeyCredential(AZURE_TRANSLATOR_KEY)
    
)

def translate_text(text, to_language):
    """
    Translate text using Azure Translator (latest SDK).
    text: str, text in English
    to_language: str, e.g., "ar", "he", "zh"
    """
    response = translator_client.translate(
        body=[{"text": text}],  # list of dicts with "text"
        to_language=[to_language]         # target language(s)
        # no source_language argument
    )
    return response[0].translations[0].text