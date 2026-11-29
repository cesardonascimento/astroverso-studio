from sqlalchemy.orm import Session

from app.algorithms import get_algorithm
from app.services.events import RecordEvent
from app.services.generations.describe_parameter import DescribeParameter
from app.services.generations.get_generation import GetGeneration
from app.services.generations.read_parameters import ReadParameters


class UpdateParameters:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, generation_id: int, form: dict[str, str]) -> bool:
        generation = GetGeneration(self.session).execute(generation_id)
        algorithm = get_algorithm(generation.algorithm)
        before = algorithm.parameter_values(generation.parameters)
        sent = {name: value for name, value in ReadParameters().execute(algorithm, form).items() if name in form}
        after = {**before, **sent}
        changes = [f"{parameter.label} {DescribeParameter().execute(parameter, before[parameter.name])} → "
                   f"{DescribeParameter().execute(parameter, after[parameter.name])}"
                   for parameter in algorithm.parameters if before[parameter.name] != after[parameter.name]]
        if not changes:
            return False
        generation.parameters = after
        RecordEvent(self.session).execute(generation.id, "parâmetros", ", ".join(changes))
        return True
