from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import Generation, Output


class StepFailed(RuntimeError):
    pass


@dataclass
class InputField:
    name: str
    label: str
    kind: str = "text"
    required: bool = False
    help: str = ""


@dataclass
class ParameterChoice:
    value: float
    label: str


@dataclass
class Parameter:
    name: str
    label: str
    default: float
    kind: str = "number"
    minimum: float = 0
    maximum: float = 0
    step: float = 0
    unit: str = ""
    choices: list[ParameterChoice] = field(default_factory=list)
    custom: bool = False
    help: str = ""


def resolve_parameters(parameters: list[Parameter], saved: dict) -> dict:
    return {parameter.name: saved.get(parameter.name, parameter.default) for parameter in parameters}


@dataclass
class StepContext:
    session: Session
    generation: Generation
    workspace: Path
    output: Output | None = None


class Step:
    name: str = ""
    label: str = ""
    tool: str | None = None

    def execute(self, context: StepContext) -> str:
        raise NotImplementedError


class PlanEditor:
    def execute(self, generation: Generation, plan: dict, form: dict[str, list[str]], workspace: Path) -> dict:
        raise NotImplementedError


@dataclass
class Algorithm:
    id: str
    name: str
    description: str
    fields: list[InputField]
    preparation: list[type[Step]]
    planning: type[Step]
    rendering: list[type[Step]] = field(default_factory=list)
    plan_template: str = ""
    plan_editor: type[PlanEditor] | None = None
    parameters: list[Parameter] = field(default_factory=list)

    def parameter_values(self, saved: dict) -> dict:
        return resolve_parameters(self.parameters, saved)

    def step_named(self, name: str) -> type[Step]:
        for step in [*self.preparation, self.planning, *self.rendering]:
            if step.name == name:
                return step
        raise LookupError(f"etapa desconhecida no algoritmo {self.id}: {name}")

    def step_after(self, name: str) -> type[Step] | None:
        for steps in (self.preparation, self.rendering):
            names = [step.name for step in steps]
            if name in names:
                index = names.index(name)
                return steps[index + 1] if index + 1 < len(steps) else None
        return None
