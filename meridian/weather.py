"""A seekable weather clock. No dependence on previous samples, cuts or FPS."""

import math

import numpy as np

from .geo import rgb


def stroke(t, decay):
    if t < -0.016 or t > decay * 12:
        return 0
    if t < 0:
        return (t / 0.016 + 1) ** 2
    return math.exp(-t / decay)


def energy(flash, seconds):
    return flash.strength * (
        stroke(seconds - flash.at_s, flash.decay_s)
        + 0.51 * stroke(seconds - flash.at_s - flash.echo_s, flash.decay_s * 0.57)
    )


def lightning(spec, seconds):
    if not spec:
        return 0.0
    return min(8.0, sum(energy(f, seconds) for f in spec.flashes))


def state(env, seconds):
    """Transient sky and directional light drive real shading and occlusion.

    Precomputed indirect light remains the steady overcast component. The
    flash adds direct light, sky radiance and a short ambient response.
    """
    t = seconds + (env.rain.offset_s if env.rain else 0)
    w = env.weather
    energy = lightning(w, t)
    blue = energy * np.array([0.72, 0.84, 1.0])
    x, z = w.wind if w else (0.0, 0.0)
    return dict(
        fieldTime=t,
        airFlow=(x, z, w.gust if w else 0.0),
        mistProfile=(w.mist, w.base_m, w.falloff_m) if w else (0, 0, 1),
        cloudCover=w.clouds if w else 0.0,
        sunlight=np.array(env.sun_rgb) + 6.8 * blue,
        skyColor=rgb(env.sky) ** 2.2 + 3.75 * blue,
        fill=np.array(env.fill) + blue * 2.07,
        ambient=np.array(env.ambient) + blue * 0.073,
        flash=energy,
    )
