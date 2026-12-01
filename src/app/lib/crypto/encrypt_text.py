from app.lib.crypto.fernet_key import fernet_for


class EncryptText:
    def __init__(self, secret: str):
        self.fernet = fernet_for(secret)

    def execute(self, text: str) -> str:
        return self.fernet.encrypt(text.encode()).decode()
