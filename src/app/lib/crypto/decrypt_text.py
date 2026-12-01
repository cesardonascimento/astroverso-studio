from cryptography.fernet import InvalidToken

from app.lib.crypto.fernet_key import fernet_for


class DecryptText:
    def __init__(self, secret: str):
        self.fernet = fernet_for(secret)

    def execute(self, token: str) -> str | None:
        try:
            return self.fernet.decrypt(token.encode()).decode()
        except InvalidToken:
            return None
