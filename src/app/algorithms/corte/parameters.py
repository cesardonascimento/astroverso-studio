from app.algorithms.base import Parameter, resolve_parameters

SPEED = Parameter("speed", "Acelerar", 1.0, minimum=1.0, maximum=2.0, step=0.05, unit="x",
                  help="Acelera o vídeo original sem afinar a voz. 1 deixa na velocidade normal.")

PARAMETERS = [SPEED]


def cut_parameters(saved: dict) -> dict:
    return resolve_parameters(PARAMETERS, saved)
