from pydantic import BaseModel, Field


class CaseOutput(BaseModel):
    who: str = Field(description="a conta ou canal, com a rede")
    what: str = Field(description="o que fez: formato, frequência, tipo de conteúdo")
    numbers: str = Field(description="seguidores, views ou renda, com a data")
    timeframe: str = Field(description="em quanto tempo; vazio se a fonte não diz")
    source_url: str


class BenchmarkOutput(BaseModel):
    metric: str = Field(description="o que foi medido, como tempo até os requisitos ou ritmo de postagem")
    value: str
    source_url: str


class PrecedentOutput(BaseModel):
    category: str = Field(description="o identificador da categoria, exatamente como veio no pedido")
    country: str = Field(description="o código do país, exatamente como veio no pedido")
    network: str = Field(description="o identificador da rede, exatamente como veio no pedido")
    verified: bool = Field(description="true só se há caso ou referência com fonte desta pesquisa")
    cases: list[CaseOutput]
    benchmarks: list[BenchmarkOutput]
    lessons: str = Field(description="o que os casos têm em comum e o que deu errado, em 2 ou 3 frases")


class PrecedentsOutput(BaseModel):
    summary: str = Field(description="o que os precedentes mostram, em 2 ou 3 frases")
    items: list[PrecedentOutput]


class PathAccountOutput(BaseModel):
    account_id: int = Field(description="o id de uma conta existente; 0 para uma conta nova")
    name: str = Field(description="o nome da conta existente ou um nome sugerido para a nova")
    network: str = Field(description="o identificador de uma rede do catálogo")
    country: str = Field(description="o código ISO do país-alvo")
    niche_key: str = Field(description="o identificador de uma categoria da base; ou um novo, curto, em minúsculas")
    niche_name: str
    audience: str = Field(description="o público-alvo: quem é, idade, interesse")
    editorial_line: str = Field(description="tom, formato, duração e o que entra e o que não entra no nicho")
    videos_per_week: int
    strategies: list[str] = Field(description="nomes exatos de estratégias do catálogo da rede")
    role: str = Field(description="o papel da conta no caminho, em 1 frase")


class EvidenceOutput(BaseModel):
    claim: str = Field(description="a afirmação do caminho")
    basis: str = Field(description="estudo, precedente ou inferido")
    reference: str = Field(description="o número do estudo, a URL do precedente ou vazio se inferido")


class PathOutput(BaseModel):
    goal: str = Field(description="o identificador do objetivo, exatamente como veio no pedido")
    title: str = Field(description="o caminho em poucas palavras")
    pitch: str = Field(description="a aposta e por que ela serve ao objetivo, em 2 ou 3 frases")
    accounts: list[PathAccountOutput]
    time_to_monetize: str = Field(description="prazo estimado até monetizar, em faixa")
    income_range: str = Field(description="renda mensal estimada depois de monetizar, em faixa e com a moeda")
    payback: str = Field(description="quando o esforço se paga: em quanto tempo, em faixa, a renda acumulada cobre o "
                                     "trabalho e os custos do caminho, e com que base")
    income_measured: bool = Field(description="true se prazo e renda vêm de precedentes com fonte")
    risks: list[str]
    evidence: list[EvidenceOutput]


class PathsOutput(BaseModel):
    summary: str = Field(description="a comparação entre os caminhos, em 2 ou 3 frases")
    paths: list[PathOutput]
