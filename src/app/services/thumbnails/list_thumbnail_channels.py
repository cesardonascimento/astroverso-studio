from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Account
from app.services.accounts import ListAccounts
from app.services.thumbnails.describe_channel_style import DescribeChannelStyle


@dataclass
class ThumbnailChannel:
    account: Account
    ready: bool


class ListThumbnailChannels:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[ThumbnailChannel]:
        channels = []
        for account in ListAccounts(self.session).execute():
            channel = DescribeChannelStyle().execute(account)
            if channel.enabled:
                channels.append(ThumbnailChannel(account=account, ready=channel.style is not None))
        return channels
