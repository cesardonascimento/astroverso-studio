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


class PostingOutput(BaseModel):
    network: str = Field(description="o nome da rede, exatamente como veio na lista de redes")
    reach: str = Field(description="sim, parcial ou não: um vídeo postado por uma conta do país do criador chega ao "
                                   "público deste país")
    monetization: str = Field(description="sim, parcial ou não: o criador que mora no país dele ganha com as views "
                                          "deste público, e em qual programa")
    how: str = Field(description="como a rede decide o público e o que fazer de forma legítima, em 1 ou 2 frases; "
                                 "nunca VPN nem registro falso")
    source_url: str = Field(description="a URL que sustenta a avaliação; vazio se inferida")
    official: bool = Field(description="true se a fonte é da própria rede")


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
    posting: list[PostingOutput] = Field(description="uma avaliação por rede da lista: postar morando no país do "
                                                     "criador para o público deste país")
    sources: list[SourceOutput]


class ParentCategoryOutput(BaseModel):
    key: str = Field(description="o identificador de uma categoria da lista; ou um novo, curto, em minúsculas")
    name: str


class CategoryChoiceOutput(BaseModel):
    key: str = Field(description="o identificador de uma subcategoria da lista; ou um novo, curto, em minúsculas")
    name: str
    description: str = Field(description="o que entra nessa subcategoria, em uma frase")
    parent: ParentCategoryOutput = Field(description="a categoria larga que agrupa esta subcategoria")


class TopicOutput(BaseModel):
    key: str = Field(description="identificador curto do assunto, em minúsculas e com hífens; reaproveite o da "
                                 "lista quando for o mesmo assunto")
    name: str
    category: CategoryChoiceOutput = Field(description="a subcategoria (o nicho) do assunto, com a categoria dela")
    hype: SubScoreOutput
    why: str = Field(description="por que está em alta agora, em 1 ou 2 frases")
    angle: str = Field(description="uma ideia de corte ou de ângulo para um vídeo curto sobre o assunto")
    sources: list[SourceOutput]


class TrendsOutput(BaseModel):
    summary: str = Field(description="o clima do momento, em 2 ou 3 frases")
    topics: list[TopicOutput]


class CategoryValueOutput(BaseModel):
    key: str = Field(description="o identificador da categoria, exatamente como veio no pedido")
    value: SubScoreOutput
    raw_values: list[str] = Field(description="valores achados, com rede, moeda e ano; vazio se não achou")
    sources: list[SourceOutput]


class CategoryValuesOutput(BaseModel):
    summary: str = Field(description="quais nichos pagam mais, em 1 ou 2 frases")
    items: list[CategoryValueOutput]


class SearchTermOutput(BaseModel):
    country: str = Field(description="a sigla do país, exatamente como veio no pedido")
    term: str = Field(description="o termo de busca do nicho no idioma do país")


class NicheIdentityOutput(BaseModel):
    specific: bool = Field(description="false se o texto é largo demais para ser um nicho")
    reason: str = Field(description="por que é ou não um nicho; se não for, quais subcategorias daria para estudar")
    category: CategoryChoiceOutput
    terms: list[SearchTermOutput]


class NicheNetworkOutput(BaseModel):
    key: str = Field(description="o identificador da rede, exatamente como veio no pedido")
    hype: SubScoreOutput
    monetization: SubScoreOutput = Field(description="quanto a rede paga pelas views deste público, com os "
                                                     "programas disponíveis para o criador")


class NicheTopicOutput(BaseModel):
    name: str
    why: str = Field(description="por que está rendendo agora, em 1 ou 2 frases")
    angle: str = Field(description="uma ideia de ângulo para um vídeo curto")


class NicheCountryOutput(BaseModel):
    summary: str = Field(description="o nicho neste país, em 2 ou 3 frases")
    value: SubScoreOutput
    potential: SubScoreOutput = Field(description="o potencial do país para o criador neste nicho: tamanho do "
                                                  "público, valor por view e facilidade de chegar a ele")
    posting: list[PostingOutput] = Field(description="uma avaliação por rede da lista: postar morando no país do "
                                                     "criador para o público deste país")
    raw_values: list[str] = Field(description="valores achados, com rede, moeda e ano; vazio se não achou")
    networks: list[NicheNetworkOutput] = Field(description="uma avaliação por rede da lista")
    topics: list[NicheTopicOutput] = Field(description="de 3 a 6 assuntos do momento dentro do nicho")
    sources: list[SourceOutput]


class NicheCandidateOutput(BaseModel):
    country: str = Field(description="a sigla do país com duas letras, como na lista do pedido")
    term: str = Field(description="o termo de busca do nicho no idioma do país")
    why: str = Field(description="por que este país, com o dado que sustenta, em 1 ou 2 frases")


class NicheCountriesOutput(BaseModel):
    summary: str = Field(description="por que estes países, em 2 ou 3 frases")
    countries: list[NicheCandidateOutput] = Field(description="os países, do mais promissor para o menos")
    sources: list[SourceOutput]


@dataclass(frozen=True)
class ViewSpec:
    number_parameters: tuple[str, ...]
    needs_country: bool = False
    carries_unselected: bool = True


VIEW_SPECS = {
    StudyView.NETWORKS: ViewSpec(("web_searches",)),
    StudyView.COUNTRIES: ViewSpec(("comparison_searches", "country_searches", "web_pages")),
    StudyView.TOPICS: ViewSpec(("topic_count", "trend_searches", "network_trend_searches", "category_searches",
                                "web_pages"), needs_country=True, carries_unselected=False),
    StudyView.NICHE: ViewSpec(("niche_searches", "web_pages", "country_count", "choose_searches"),
                              carries_unselected=False),
}
