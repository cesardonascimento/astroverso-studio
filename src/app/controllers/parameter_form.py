def parameter_form(form) -> dict[str, str]:
    return {key.removeprefix("parameter."): str(value) for key, value in form.items() if key.startswith("parameter.")}
