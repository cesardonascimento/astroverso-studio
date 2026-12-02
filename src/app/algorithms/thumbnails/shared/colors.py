def shade(color: str, factor: float) -> str:
    red, green, blue = (int(color[index:index + 2], 16) for index in (1, 3, 5))
    return "#" + "".join(f"{round(channel * factor):02X}" for channel in (red, green, blue))
