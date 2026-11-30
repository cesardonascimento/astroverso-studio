from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.models import StudyView


class SourceOutput(BaseModel):
    url: str
    title: str
    official: bool


class ProgramOutput(BaseModel):
    name: str
    requirements: list[str]
    payout: str = Field(description="quanto paga e como o país do público muda o valor")
    eligible_from_creator_country: bool


class NetworkOutput(BaseModel):
    key: str = Field(description="o identificador, exatamente como veio no pedido")
    name: str
    verified: bool = Field(description="true só se a nota e os números vêm de fontes achadas nesta pesquisa")
    monetization_score: int = Field(description="0 a 100, pela escala")
    rationale: str = Field(description="por que essa nota, em 2 ou 3 frases")
    trend: str = Field(description="o que mudou recentemente e para onde a monetização está indo")
    sources: list[SourceOutput]
    programs: list[ProgramOutput]


class NetworksOutput(BaseModel):
    summary: str = Field(description="o panorama das redes estudadas, em 2 ou 3 frases")
    items: list[NetworkOutput]


class SubScoreOutput(BaseModel):
    score: int = Field(description="0 a 100, pela escala")
    evidence: str = Field(description="o dado que sustenta a nota, em 1 ou 2 frases")
    measured: bool = Field(description="true se vem de um dado com fonte desta pesquisa; false se foi inferido")


class CountryValueOutput(BaseModel):
    key: str = Field(description="o código do país, exatamente como veio no pedido")
    name: str
    value: SubScoreOutput
    raw_values: list[str] = Field(description="valores achados, com rede, moeda e ano; vazio se não achou")
    sources: list[SourceOutput]


class ValueComparisonOutput(BaseModel):
    summary: str = Field(description="o que as fontes dizem sobre quem paga mais, em 2 ou 3 frases")
    items: list[CountryValueOutput]


class NetworkProfileOutput(BaseModel):
    network: str
    users: str = Field(description="usuários ou alcance de anúncios no país, com a data; vazio se não achou")
    growth: str = Field(description="variação recente do público; vazio se não achou")


class CountryProfileOutput(BaseModel):
    key: str = Field(description="o código do país, exatamente como veio no pedido")
    name: str
    rationale: str = Field(description="o potencial do país para o criador, em 2 ou 3 frases")
    audience: SubScoreOutput
    growth: SubScoreOutput
    access: SubScoreOutput
    language: str
    networks: list[NetworkProfileOutput]
    trend: str = Field(description="novidades recentes das redes no país")
    sources: list[SourceOutput]


@dataclass(frozen=True)
class ViewSpec:
    number_parameters: tuple[str, ...]


VIEW_SPECS = {
    StudyView.NETWORKS: ViewSpec(("web_searches",)),
    StudyView.COUNTRIES: ViewSpec(("comparison_searches", "country_searches", "web_pages")),
}
