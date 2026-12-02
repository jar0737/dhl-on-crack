
import random


def make_demo_coordinate() -> tuple[float, float]:
    # Temporary random point near Berlin; later replace with route waypoint simulation.
    longitude = random.uniform(13.30, 13.55)
    latitude = random.uniform(52.45, 52.58)
    return longitude, latitude
