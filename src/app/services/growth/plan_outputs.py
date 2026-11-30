from pydantic import BaseModel, Field


class MilestoneOutput(BaseModel):
    label: str = Field(description="o marco em poucas palavras")
    metric: str = Field(description="followers, views_30d ou manual")
    target: int = Field(description="o número a alcançar; 0 quando a métrica é manual")
    basis: str = Field(description="oficial, precedente, estudo ou inferido")
    source_url: str = Field(description="a URL de onde veio o número; vazio se inferido")


class PhaseOutput(BaseModel):
    name: str
    focus: str = Field(description="o objetivo da fase, em 1 frase")
    content_focus: str = Field(description="o conteúdo da fase, dentro do nicho, em 1 ou 2 frases")
    videos_per_week: int
    expected_weeks: int = Field(description="quantas semanas a fase deve durar")
    strategies: list[str] = Field(description="nomes exatos de estratégias do catálogo da rede")
    milestones: list[MilestoneOutput]
    checkpoint: str = Field(description="o que fazer se o prazo vencer sem os marcos")


class PlanOutput(BaseModel):
    summary: str = Field(description="o plano em 2 ou 3 frases; numa revisão, o que mudou e por quê")
    current_phase: int = Field(description="o índice da fase em que a conta está hoje, começando em 0")
    phases: list[PhaseOutput]
