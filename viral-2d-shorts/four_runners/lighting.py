# Время суток: день → золотой час → закат → ночь → рассвет. Для 2D это цвета слоёв, солнце, луна, фонари.
from scene_setup import emis, key_color, key_alpha, bake, FPS, FRAMES
import math

# (секунда, палитра)
T = [0, 8, 12, 15.5, 18.5, 21, 24.3, 26.5, 30]
PAL = {
    'sky_top':  ['#5aa9f5', '#5aa9f5', '#6f8fd8', '#4b3f8f', '#24264f', '#0c1230', '#0c1230', '#5b6fb5', '#7fb6ee'],
    'sky_bot':  ['#bfe3ff', '#bfe3ff', '#ffd3a1', '#ff9a6b', '#7a4a7a', '#1b2347', '#1b2347', '#ffb38a', '#cfe8ff'],
    'sky_hor':  ['#e8f6ff', '#e8f6ff', '#ffe0a8', '#ffc07a', '#c46b6b', '#2a2f57', '#2a2f57', '#ffd59a', '#fff1d6'],
    'cloud':    ['#ffffff', '#ffffff', '#fff1dd', '#ffc9a8', '#8f7aa8', '#3a4166', '#3a4166', '#ffd6c2', '#ffffff'],
    'city':     ['#9fb3c8', '#9fb3c8', '#a99db0', '#7d6a8c', '#3f3a5c', '#1a1d33', '#1a1d33', '#7c7ea8', '#a7bad0'],
    'window':   ['#c7d6e6', '#c7d6e6', '#d6cbd2', '#ffc46b', '#ffd47a', '#ffd47a', '#ffd47a', '#d9c7c0', '#c7d6e6'],
    'stand':    ['#5a6b86', '#5a6b86', '#5d5d7d', '#4d406a', '#2c2a49', '#161a30', '#161a30', '#4d527c', '#5d6f8c'],
    'standrow': ['#7b8ca8', '#7b8ca8', '#80789a', '#665683', '#3c3860', '#22284a', '#22284a', '#6a6f9a', '#8092ae'],
    'standroof':['#3f4c63', '#3f4c63', '#433f5c', '#372d50', '#1f1d36', '#0f1224', '#0f1224', '#373b5e', '#435068'],
    'mast':     ['#3f4c63', '#3f4c63', '#433f5c', '#372d50', '#1f1d36', '#10132a', '#10132a', '#373b5e', '#435068'],
    'floodlamp':['#d7dde6', '#d7dde6', '#e6dccf', '#ffe2a8', '#fff3cf', '#ffffff', '#ffffff', '#f1e6d8', '#d7dde6'],
    'tree':     ['#3fae6a', '#3fae6a', '#5e9b52', '#4d6a46', '#25364a', '#132235', '#132235', '#3d6a5a', '#41b06c'],
    'treehi':   ['#5cc985', '#5cc985', '#86b866', '#78774c', '#33465a', '#1a2c40', '#1a2c40', '#5e8c6c', '#5fcc88'],
    'trunk':    ['#6b4a35', '#6b4a35', '#6b4733', '#563a32', '#2f2430', '#181521', '#181521', '#4a3a3a', '#6b4a35'],
    'pole':     ['#2d3442', '#2d3442', '#30303f', '#2a2638', '#1b1a2a', '#11121e', '#11121e', '#272a3c', '#2d3442'],
    'lampbulb': ['#e6e9ee', '#e6e9ee', '#ece4d8', '#ffe2a6', '#fff1c4', '#fff6d8', '#fff6d8', '#efe2c8', '#e6e9ee'],
    'lampglow': ['#ffd98a'] * 9,
    'fence':    ['#e9edf2', '#e9edf2', '#f0e0d0', '#d9b8a6', '#6f6585', '#353a5c', '#353a5c', '#d8c6c0', '#eef1f5'],
    'fencepost':['#c3cad3', '#c3cad3', '#cbb8aa', '#b0907f', '#57506c', '#272b47', '#272b47', '#b6a39f', '#c7ced6'],
    'grass':    ['#4cbf73', '#4cbf73', '#70b25e', '#5d8a52', '#2d4a4f', '#173038', '#173038', '#4d8a64', '#4fc276'],
    'track':    ['#d8573f', '#d8573f', '#d65a3c', '#b44a3c', '#6a3a4a', '#3a2638', '#3a2638', '#b25a4a', '#d9583f'],
    'trackline':['#ffffff', '#ffffff', '#fff3e2', '#ffe0cc', '#c9b8d0', '#8f8aa8', '#8f8aa8', '#ffe6d6', '#ffffff'],
    'trackmark':['#f4b3a5', '#f4b3a5', '#f0b09c', '#d8968a', '#8c6a7a', '#5a4560', '#5a4560', '#e0a296', '#f4b3a5'],
    'sun':      ['#fff3c2', '#fff3c2', '#ffe08a', '#ffb05c', '#ff8f5c', '#ff8f5c', '#ff8f5c', '#ffc27a', '#fff1c2'],
}
ALPHA = {
    'lampglow': [0, 0, 0, 0.1, 0.25, 0.32, 0.32, 0.12, 0],
    'stars':    [0, 0, 0, 0, 0.5, 1, 1, 0.2, 0],
}


def apply_time_of_day():
    for name, cols in PAL.items():
        m = emis(name, cols[0], alpha=name in ALPHA)
        key_color(m, list(zip(T, cols)))
    for name, al in ALPHA.items():
        m = emis(name, '#ffffff', alpha=True)
        key_alpha(m, list(zip(T, al)))


def sky_bodies(lanes):
    """солнце садится за трибуны к 15,5 с, луна выходит к 21 с, на рассвете солнце снова встаёт"""
    def sun_y(t):
        if t < 8: return 0.75
        if t < 15.5: return 0.75 - 1.3 * ((t - 8) / 7.5) ** 1.3
        if t < 24.3: return -0.6
        return -0.6 + 1.0 * min(1, (t - 24.3) / 4.5) ** 0.8
    def moon_y(t):
        if t < 16: return -0.8
        if t < 21: return -0.8 + 1.7 * ((t - 16) / 5)
        if t < 24.5: return 0.9
        return 0.9 - 1.8 * min(1, (t - 24.5) / 3)
    ys = [sun_y(f / FPS) for f in range(FRAMES)]; ym = [moon_y(f / FPS) for f in range(FRAMES)]
    for L in lanes:
        bake(L['sun'], 'location', 1, ys); bake(L['moon'], 'location', 1, ym)
