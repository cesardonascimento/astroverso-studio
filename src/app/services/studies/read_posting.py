from app.services.settings import studio_settings
from app.services.studies.study_options import subject_key
from app.services.studies.study_outputs import PostingOutput
from app.services.studies.study_prompt import LoadStudyPrompt

VERDICTS = {"sim": "sim", "parcial": "parcial", "não": "não", "nao": "não"}


class ReadPosting:
    def execute(self, country: str, postings: list[PostingOutput]) -> dict:
        networks = LoadStudyPrompt().execute("networks").subjects
        if country == studio_settings().creator_country:
            return {subject_key(name): {"reach": "sim", "monetization": "sim", "how": "É o país do criador.",
                                        "source_url": "", "official": False, "measured": True}
                    for name in networks}
        known = {subject_key(name) for name in networks}
        posting = {}
        for item in postings:
            network = subject_key(item.network)
            if network not in known or network in posting:
                continue
            measured = item.source_url.startswith(("https://", "http://"))
            posting[network] = {"reach": VERDICTS.get(item.reach.strip().lower(), "não"),
                                "monetization": VERDICTS.get(item.monetization.strip().lower(), "não"),
                                "how": item.how, "source_url": item.source_url if measured else "",
                                "official": item.official and measured, "measured": measured}
        return posting
