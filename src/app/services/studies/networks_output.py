from pydantic import BaseModel, Field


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
    key: str = Field(description="o identificador da rede, exatamente como veio no pedido")
    name: str
    verified: bool = Field(description="true só se a nota e os requisitos vêm de fontes achadas nesta pesquisa")
    monetization_score: int = Field(description="0 a 100, pela escala")
    rationale: str = Field(description="por que essa nota, em 2 ou 3 frases")
    trend: str = Field(description="o que mudou recentemente e para onde a monetização está indo")
    programs: list[ProgramOutput]
    sources: list[SourceOutput]


class NetworksOutput(BaseModel):
    summary: str = Field(description="o panorama das redes estudadas, em 2 ou 3 frases")
    networks: list[NetworkOutput]
