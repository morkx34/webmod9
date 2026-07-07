import io
import random
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.colors import LinearSegmentedColormap
from flask import Flask, render_template, request, send_file

app = Flask(__name__)

def get_poly_points(s, x, y, cx, cy):
    if s == 0: return [(cx, cy), (x+1, cy), (x+1, y+1)]
    if s == 1: return [(cx, cy), (cx, y+1), (x+1, y+1)]
    if s == 2: return [(cx, cy), (x, y+1), (cx, y+1)]
    if s == 3: return [(cx, cy), (x, y+1), (x, cy)]
    if s == 4: return [(cx, cy), (x, cy), (x, y)]
    if s == 5: return [(cx, cy), (cx, y), (x, y)]
    if s == 6: return [(cx, cy), (x+1, y), (cx, y)]
    return [(cx, cy), (x+1, y), (x+1, cy)]

def mod9_color_count_addition(index):
    return ((index // 9) + (index % 9)) % 9

def mod9_color_count_multiplication(index):
    return ((index // 9) * (index % 9)) % 9

def create_pattern(grid_count, mode='multiplication', seed=42):
    rng = random.Random(seed)
    pattern_by_r = {0: ()}
    for r in range(1, 9):
        pattern_by_r[r] = tuple(rng.sample(range(8), r))
    data = {}
    for row in range(grid_count):
        for col in range(grid_count):
            index = row * grid_count + col
            r = mod9_color_count_multiplication(index) if mode == 'multiplication' else mod9_color_count_addition(index)
            data[(col, row)] = pattern_by_r[r]
    return data

def reflect(data, size, fx=False, fy=False):
    MAP_FX = {0:3, 3:0, 1:2, 2:1, 7:4, 4:7, 6:5, 5:6}
    MAP_FY = {0:7, 7:0, 1:6, 6:1, 2:5, 5:2, 3:4, 4:3}
    out = {}
    for (x, y), v in data.items():
        nx, ny = (size - 1 - x) if fx else x, (size - 1 - y) if fy else y
        nv = tuple((MAP_FX[s] if fx else s) for s in v)
        if fy: nv = tuple(MAP_FY[s] for s in nv)
        out[(nx, ny)] = nv
    return out

@app.route('/plot.png')
def plot_png():
    mode = request.args.get('mode', 'multiplication')
    fill_type = request.args.get('fill_type', 'solid')
    direction = request.args.get('dir', 'diagonal')
    seed = request.args.get('seed', random.getrandbits(64), type=int)
    c1 = "#" + request.args.get('c1', 'ffffff').replace('#','')
    c2 = "#" + request.args.get('c2', 'ffffff').replace('#','')
    bg = "#" + request.args.get('bg', 'ffffff').replace('#','')

    grid = 9
    base = create_pattern(grid, mode, seed)
    q1, q2 = base, reflect(base, grid, fx=True)
    q3, q4 = reflect(base, grid, fy=True), reflect(base, grid, fx=True, fy=True)
    
    full = {}
    for dx, dy, q in [(0,0,q1), (grid,0,q2), (0,grid,q3), (grid,grid,q4)]:
        for (x, y), v in q.items(): full[(x+dx, y+dy)] = v

    size = grid * 2
    fig, ax = plt.subplots(figsize=(8, 8))
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    cmap = LinearSegmentedColormap.from_list("custom", [c1, c2])

    for x in range(size):
        for y in range(size):
            cx, cy = x + 0.5, y + 0.5
            if fill_type == 'solid':
                face_color = c1
            else:
                if direction == 'horizontal': val = x / (size - 1)
                elif direction == 'vertical': val = (size - 1 - y) / (size - 1)
                elif direction == 'diagonal': val = (x + y) / (size * 2 - 2)
                elif direction == 'diagonal_up': val = (x + (size - 1 - y)) / (size * 2 - 2)
                elif direction == 'radial':
                    dist = ((x - 8.5)**2 + (y - 8.5)**2)**0.5
                    val = min(dist / 12, 1.0)
                else: val = 0.5
                face_color = cmap(val)

            for s in full.get((x, y), []):
                poly = get_poly_points(s, x, y, cx, cy)
                ax.add_patch(patches.Polygon(poly, facecolor=face_color, edgecolor='none', zorder=1))

            inner_kw = dict(color='black', lw=0.5, alpha=0.3, zorder=3)
            ax.plot([x, x+1], [y, y+1], **inner_kw)
            ax.plot([x, x+1], [y+1, y], **inner_kw)
            ax.plot([cx, cx], [y, y+1], **inner_kw)
            ax.plot([x, x+1], [cy, cy], **inner_kw)
            ax.add_patch(patches.Rectangle((x, y), 1, 1, fill=False, lw=0.8, edgecolor='black', alpha=0.5, zorder=4))

    ax.axvline(grid, lw=2, color='black', zorder=5)
    ax.axhline(grid, lw=2, color='black', zorder=5)
    ax.set_xlim(0, size); ax.set_ylim(0, size); ax.set_aspect('equal')
    ax.axis('off')

    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0, facecolor=bg)
    plt.close(fig); buf.seek(0)
    return send_file(buf, mimetype='image/png')

@app.route('/')
def index():
    return render_template('index.html')

if __name__ == '__main__':
    app.run(debug=True)