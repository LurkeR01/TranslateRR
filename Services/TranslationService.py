class TranslationService(object):
    def __init__(self, client):
        self.client = client

    def translate(self, text, lang):
        result = self.client.translate_text(text, target_lang=lang)
        return result.text