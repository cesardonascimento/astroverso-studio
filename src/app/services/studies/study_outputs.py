from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.models import StudyView


class SourceOutput(BaseModel):
    url: str
    title: str
    official: bool


class ItemOutput(BaseModel):
    key: str = Field(description="o identificador, exatamente como veio no pedido")
    name: str
    verified: bool = Field(description="true só se a nota e os números vêm de fontes achadas nesta pesquisa")
    monetization_score: int = Field(description="0 a 100, pela escala")
    rationale: str = Field(description="por que essa nota, em 2 ou 3 frases")
    trend: str = Field(description="o que mudou recentemente e para onde a monetização está indo")
    sources: list[SourceOutput]


class ProgramOutput(BaseModel):
    name: str
    requirements: list[str]
    payout: str = Field(description="quanto paga e como o país do público muda o valor")
    eligible_from_creator_country: bool


class NetworkOutput(ItemOutput):
    programs: list[ProgramOutput]


class NetworkPayoutOutput(BaseModel):
    network: str
    payout: str = Field(description="quanto rende mil views de público desse país, com a moeda da fonte")


class CountryOutput(ItemOutput):
    language: str = Field(description="o idioma em que o conteúdo precisa estar")
    audience: str = Field(description="tamanho e perfil do público de vídeos curtos nesse país")
    payouts: list[NetworkPayoutOutput]
    reach: str = Field(description="o que muda para alcançar esse público morando no país do criador")


class NetworksOutput(BaseModel):
    summary: str = Field(description="o panorama das redes estudadas, em 2 ou 3 frases")
    items: list[NetworkOutput]


@dataclass(frozen=True)
class ViewSpec:
    output: type[BaseModel]
    one_call_per_subject: bool
    searches_label: str


VIEW_SPECS = {
    StudyView.NETWORKS: ViewSpec(NetworksOutput, False, "Máximo de buscas"),
    StudyView.COUNTRIES: ViewSpec(CountryOutput, True, "Buscas por país"),
}
COMMON_FIELDS = {"key", "name", "verified", "monetization_score", "rationale", "sources"}
