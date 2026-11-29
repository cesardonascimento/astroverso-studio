from app.algorithms.base import Parameter, ParameterChoice, resolve_parameters

SPEED = Parameter("speed", "Acelerar", 1.0, minimum=1.0, maximum=2.0, step=0.05, unit="x",
                  help="Acelera o vídeo original sem afinar a voz. 1 deixa na velocidade normal.")

REMOVE_SILENCES = Parameter(
    "remove_silences", "Limpar silêncios", 0, kind="choice", minimum=0.2, maximum=3.0, step=0.05, unit=" s",
    custom=True, help="Corta as pausas longas entre as falas. Leve corta as acima de 1 s, Médio acima de 0,6 s e "
                      "Forte acima de 0,35 s; no Personalizado, você escolhe a pausa mínima.",
    choices=[ParameterChoice(0, "Desligado"), ParameterChoice(1.0, "Leve"), ParameterChoice(0.6, "Médio"),
             ParameterChoice(0.35, "Forte")])

PARAMETERS = [SPEED, REMOVE_SILENCES]


def cut_parameters(saved: dict) -> dict:
    return resolve_parameters(PARAMETERS, saved)
